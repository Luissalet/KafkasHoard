import React, { useEffect, useState } from "react";
import { api } from "../api.js";
import { comparisonHref } from "../comparison-route.js";
import { deadlineProofHref, dossierProofHref } from "../deadline-proof-route.js";
import { useApp } from "../context.js";
import { DocRow } from "../components/cards.jsx";
import UploadZone from "../components/Upload.jsx";
import TextIntake from "../components/TextIntake.jsx";
import SelectionDossier from "../components/SelectionDossier.jsx";
import SelectionFamilyActions from "../components/SelectionFamilyActions.jsx";
import FamilyHistory, { historyLabels } from "../components/FamilyHistory.jsx";
import FamilySend from "../components/FamilySend.jsx";
import FamilyFileIntake from "../components/FamilyFileIntake.jsx";
import FamilySearch, { familySearchHref, familySearchLabel } from "../components/FamilySearch.jsx";
import MemoryPublish from "../components/MemoryPublish.jsx";
import DossierWorkspace from "../components/DossierWorkspace.jsx";
import DocumentComparison, { comparisonLabel } from "../components/DocumentComparison.jsx";
import DocumentProofDeadlines from "../components/DocumentProofDeadlines.jsx";
import SearchPresets from "../components/SearchPresets.jsx";
import { Empty, ErrorBox, Field, Icon, ICONS, useLoad } from "../components/ui.jsx";
import { DOC_KINDS } from "../meta.js";
import Detalle from "./Detalle.jsx";

const selectionKey = "kafka-document-selection";

function storedSelection() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(selectionKey) || "[]");
    return Array.isArray(saved) ? saved : [];
  } catch {
    return [];
  }
}

function useDebounced(value, ms = 250) {
  const [v, setV] = useState(value);
  useEffect(() => { const id = setTimeout(() => setV(value), ms); return () => clearTimeout(id); }, [value, ms]);
  return v;
}

function documentSearchHref({ q, kind, year, state }) {
  const params = new URLSearchParams(Object.entries({ q, kind, year, state }).filter(([, value]) => value));
  return params.size ? `#/documentos?${params}` : "#/documentos";
}

function List({ query }) {
  const { t, lang, version, confirm, notify, changed, toastError } = useApp();
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [selected, setSelected] = useState(storedSelection);
  useEffect(() => {
    try {
      if (selected.length) sessionStorage.setItem(selectionKey, JSON.stringify(selected));
      else sessionStorage.removeItem(selectionKey);
    } catch {
      // The list still works when storage is disabled.
    }
  }, [selected]);
  const toggle = (doc) => setSelected((previous) => previous.some((item) => item.id === doc.id)
    ? previous.filter((item) => item.id !== doc.id)
    : [...previous, { id: doc.id, title: doc.title }]);
  // Delete on a row removes that paper; on a ticked row, all the ticked ones. Always asks first.
  const removeKey = async (event, doc, checked) => {
    if (event.key !== "Delete" || event.ctrlKey || event.metaKey || event.altKey) return;
    event.preventDefault();
    removeDocs(checked && selected.length > 1 ? selected : [doc]);
  };
  const removeDocs = async (docs) => {
    const ok = await confirm({ title: t("delete_doc"), message: docs.length === 1 ? t("delete_doc_msg", { title: docs[0].title }) : t("delete_docs_msg", { n: docs.length }) });
    if (!ok) return;
    try {
      for (const item of docs) await api.call("doc_delete", { doc: item.id, confirm: true });
      setSelected((previous) => previous.filter((item) => !docs.some((gone) => gone.id === item.id)));
      notify(t("deleted"));
    } catch (error) { toastError(error); }
    changed();
  };
  const archiveDocs = async (docs) => {
    try {
      for (const item of docs) await api.call("doc_update", { doc: item.id, state: "archived" });
      setSelected([]);
      notify(t("saved"));
    } catch (error) { toastError(error); }
    changed();
  };
  const row = (doc, snippet, key = doc.id) => {
    const checked = selected.some((item) => item.id === doc.id);
    return (
      <div key={key} className="grid grid-cols-[auto_minmax(0,1fr)] items-stretch" onKeyDown={(event) => removeKey(event, doc, checked)}>
        <label className="flex min-w-11 cursor-pointer items-center justify-center">
          <input type="checkbox" aria-label={`${t("dos_pick")} · ${doc.title}`} checked={checked}
            disabled={!checked && selected.length >= 12} onChange={() => toggle(doc)} />
        </label>
        <DocRow d={doc} snippet={snippet} />
      </div>
    );
  };
  const filterKey = query?.toString() || "";
  const initial = new URLSearchParams(filterKey);
  const [q, setQ] = useState(() => initial.get("q") || "");
  const [kind, setKind] = useState(() => initial.get("kind") || "");
  const [year, setYear] = useState(() => initial.get("year") || "");
  const [state, setState] = useState(() => initial.get("state") || "");
  const [offset, setOffset] = useState(() => Math.max(0, Number.parseInt(initial.get("desdeDocs"), 10) || 0));
  useEffect(() => {
    const next = new URLSearchParams(filterKey);
    setQ(next.get("q") || ""); setKind(next.get("kind") || "");
    setYear(next.get("year") || ""); setState(next.get("state") || "");
    setOffset(Math.max(0, Number.parseInt(next.get("desdeDocs"), 10) || 0));
  }, [filterKey]);
  const updateFilter = (key, setValue) => (event) => {
    const value = event.target.value;
    setValue(value);
    const current = new URL(window.location.href);
    const params = new URLSearchParams(current.hash.split("?")[1]);
    params.delete("desdeDocs");
    setOffset(0);
    if (value) params.set(key, value);
    else params.delete(key);
    current.hash = params.size ? `#/documentos?${params}` : "#/documentos";
    window.history.replaceState(window.history.state, "", current);
  };
  const dq = useDebounced(q.trim());
  const searching = dq.length >= 2;
  const { data, error, loading, reload } = useLoad(async () => {
    if (searching) return { mode: "search", ...(await api.call("doc_search", { query: dq, kind, year, state, limit: 40 })) };
    return { mode: "list", ...(await api.call("docs_list", { kind, year, state, offset, limit: 40 })) };
  }, [dq, kind, year, state, offset, version]);
  const pending = loading || (dq !== q.trim() && (searching || q.trim().length >= 2));
  const filterCount = [kind, year, state].filter(Boolean).length;
  const thisYear = new Date().getFullYear();
  const years = Array.from({ length: 8 }, (_, i) => String(thisYear - i));
  const pageHref = (start) => {
    const params = new URLSearchParams(window.location.hash.split("?")[1]);
    if (start) params.set("desdeDocs", String(start));
    else params.delete("desdeDocs");
    return params.size ? `#/documentos?${params}` : "#/documentos";
  };

  return (
    <div className="space-y-4">
      <header>
        <h1>{t("nav_documents")}</h1>
        <p className="help">{t("documents_intro")}</p>
        <div className="mt-2 flex flex-wrap gap-2">
          <a className="btn btn-sm" href="#/documentos?entregas=1">{(historyLabels[lang] || historyLabels.es).title}</a>
          <a className="btn btn-sm" href={familySearchHref(q, { back: window.location.hash.split("?")[1] })}>{familySearchLabel(lang)}</a>
        </div>
      </header>
      <Field label={t("search")}>
        <input className="field" type="search" data-dock-filter="q" value={q} onChange={updateFilter("q", setQ)} placeholder={t("search_ph")} />
      </Field>
      <button className="btn min-h-11 sm:hidden" type="button" aria-expanded={filtersOpen} aria-controls="document-filters" onClick={() => setFiltersOpen(!filtersOpen)}>
        {lang === "en" ? "Filters" : "Filtros"}{filterCount > 0 ? ` (${filterCount})` : ""}
      </button>
      <div id="document-filters" className={`${filtersOpen ? "grid" : "hidden"} gap-3 sm:grid sm:grid-cols-3`}>
        <Field label={t("kind")}>
          <select className="field" data-dock-filter="kind" value={kind} onChange={updateFilter("kind", setKind)}>
            <option value="">{t("all")}</option>
            {DOC_KINDS.map((k) => <option key={k} value={k}>{t(`kind_${k}`)}</option>)}
          </select>
        </Field>
        <Field label={t("year")}>
          <select className="field" data-dock-filter="year" value={year} onChange={updateFilter("year", setYear)}>
            <option value="">{t("all")}</option>
            {years.map((y) => <option key={y} value={y}>{y}</option>)}
          </select>
        </Field>
        <Field label={t("state")}>
          <select className="field" data-dock-filter="state" value={state} onChange={updateFilter("state", setState)}>
            <option value="">{t("state_active")}</option>
            <option value="review">{t("needs_review")}</option>
            <option value="ok">{t("state_ok")}</option>
            <option value="archived">{t("archived")}</option>
          </select>
        </Field>
      </div>
      <SearchPresets area="documents" parameters={{ q: q.trim(), kind, year, state }} href={documentSearchHref} />
      <details>
        <summary className="btn btn-sm inline-flex min-h-11 cursor-pointer">
          <Icon d={ICONS.plus} size={14} />{lang === "en" ? "Add document" : "Añadir documento"}
        </summary>
        <div className="mt-2 space-y-2">
          <UploadZone compact />
          <TextIntake />
          <FamilyFileIntake />
        </div>
      </details>
      {selected.length > 0 && (
        <div className="space-y-2">
          <div className="flex flex-wrap gap-2">
            {selected.length === 2 && (
              <a className="btn btn-sm" href={comparisonHref(selected[0].id, selected[1].id, { back: window.location.hash.split("?")[1] })}>
                {comparisonLabel(lang)}
              </a>
            )}
            <button type="button" className="btn btn-sm" onClick={() => setSelected([])}>
              {lang === "en" ? "Clear selection" : "Vaciar selección"}
            </button>
            <button type="button" className="btn btn-sm" onClick={() => archiveDocs(selected)}>{t("archive")}</button>
            <button type="button" className="btn btn-sm btn-danger" onClick={() => removeDocs(selected)}>{t("delete")}</button>
          </div>
          <SelectionFamilyActions key={selected.map(({ id }) => id).join(",")} documents={selected} />
          <SelectionDossier documents={selected} onRemove={toggle} />
        </div>
      )}
      {pending && <p className="help" role="status">{lang === "en" ? "Loading documents…" : "Cargando documentos…"}</p>}
      {!pending && error && (
        <div className="space-y-2">
          <ErrorBox error={error} />
          <button type="button" className="btn btn-sm" onClick={() => reload()}>{t("retry")}</button>
        </div>
      )}
      {!pending && !error && data?.mode === "search" && (
        data.results.length === 0 ? <Empty>{t("no_matches", { q: dq })}</Empty> : (
          <div className="space-y-2">
            <p className="help">{t("matches_n", { n: data.count })}</p>
            {data.results.map((r, i) => row({ id: r.doc_id, title: r.title, issuer: r.issuer, kind: r.kind,
              kind_label: t(`kind_${r.kind}`), issue_date: r.issue_date, pages: 0 },
              { snippet: r.snippet, page: r.page, query: dq }, `${r.doc_id}-${r.page}-${i}`))}
          </div>
        )
      )}
      {!pending && !error && data?.mode === "list" && (
        <div className="space-y-2">
          {data.documents.length === 0 ? <Empty>{t("no_documents")}</Empty> : <>
            <p className="help">{lang === "en" ? "Documents" : "Documentos"} {offset + 1}–{offset + data.count}</p>
            {data.documents.map((doc) => row(doc))}
          </>}
          <div className="flex flex-wrap gap-2">
            {data.previous_offset != null && <a className="btn btn-sm" href={pageHref(data.previous_offset)}>{lang === "en" ? "Previous documents" : "Documentos anteriores"}</a>}
            {data.next_offset != null && <a className="btn btn-sm" href={pageHref(data.next_offset)}>{lang === "en" ? "Next documents" : "Siguientes documentos"}</a>}
          </div>
        </div>
      )}
    </div>
  );
}

export default function Documentos({ param, query }) {
  const { lang } = useApp();
  const deadline = query?.get("plazo");
  const proofDossier = query?.get("expedienteJustificante");
  if (param) return (
    <div className="space-y-4">
      {proofDossier && <a className="btn btn-sm" href={dossierProofHref(proofDossier)}>
        {lang === "en" ? "Back to dossier proof documents" : "Volver a los justificantes del expediente"}
      </a>}
      {deadline && <a className="btn btn-sm" href={deadlineProofHref(deadline)}>
        {lang === "en" ? "Back to the deadline" : "Volver al plazo"}
      </a>}
      <DocumentProofDeadlines key={`proof:${param}`} doc={param} />
      <MemoryPublish key={`memory:${param}`} doc={param} />
      <FamilySend key={`send:${param}`} doc={param} initialPage={query?.get("p")} />
      <Detalle id={param} query={query} />
      <FamilyHistory key={`history:${param}`} uri={`hoard://kafka/document/${param}`} />
    </div>
  );
  const deliveryDossier = query?.get("entregas");
  if (deliveryDossier && query.get("entrega")) {
    return <FamilyHistory dossier={deliveryDossier === "1" ? "" : deliveryDossier} query={query} browse showEmpty />;
  }
  if (deliveryDossier) return <DossierWorkspace dossier={deliveryDossier === "1" ? "" : deliveryDossier} query={query} />;
  if (query?.has("comparar")) return <DocumentComparison query={query} />;
  if (query?.has("familia")) return <FamilySearch query={query} />;
  return <List query={query} />;
}
