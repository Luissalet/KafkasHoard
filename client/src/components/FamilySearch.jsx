import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { deadlineProofHref } from "../deadline-proof-route.js";
import { useApp } from "../context.js";
import { dayLabel } from "../format.js";
import { CitationDeadline, CitationDossier } from "./CitationActions.jsx";
import { fileDetail, fileFromFamily } from "./FamilyFileIntake.jsx";
import { RefLink, useReferenceLinks } from "./FamilyHistory.jsx";
import SearchPresets from "./SearchPresets.jsx";
import { Busy, Empty, Field, useBusy, useLoad } from "./ui.jsx";

const labels = {
  es: { title: "Buscar en la familia", scope: "Ámbito", personal: "Personal", work: "Trabajo", all: "Todos los ámbitos",
    application: "Aplicación", anyApplication: "Todas las aplicaciones", kind: "Tipo de resultado", anyKind: "Todos los tipos",
    order: "Orden", relevance: "Relevancia", recent: "Fecha más reciente",
    loading: "Buscando en la memoria…", empty: "La memoria no ha encontrado resultados.", count: "resultados",
    failed: "No se pudo consultar la memoria.", file: "Archivar original", next: "Siguiente", previous: "Anterior", backToDossier: "Volver al expediente",
    backToDeadline: "Volver al plazo", proof: "Usar como justificante", proofFailed: "No se pudo guardar el justificante." },
  en: { title: "Search the family", scope: "Scope", personal: "Personal", work: "Work", all: "All scopes",
    application: "Application", anyApplication: "All applications", kind: "Result type", anyKind: "All types",
    order: "Order", relevance: "Relevance", recent: "Newest first",
    loading: "Searching memory…", empty: "Memory found no results.", count: "results",
    failed: "The memory search could not be completed.", file: "File original", next: "Next", previous: "Previous", backToDossier: "Back to dossier",
    backToDeadline: "Back to the deadline", proof: "Use as proof", proofFailed: "The proof document could not be saved." },
};

export function familySearchLabel(lang) {
  return (labels[lang] || labels.es).title;
}

export function familySearchHref(query = "", {
  sphere = "personal", offset = 0, back = "", dossier = "", deadline = "", occurrence = "",
  sourceApp = "", kind = "", order = "relevance",
} = {}) {
  const params = new URLSearchParams({ familia: "1" });
  if (query) params.set("q", query);
  if (sphere !== "personal") params.set("ambito", sphere);
  if (offset > 0) params.set("desde", String(offset));
  if (back) params.set("vuelta", back);
  if (dossier) params.set("para", dossier);
  if (deadline) params.set("justificar", deadline);
  if (occurrence) params.set("vencimiento", occurrence);
  if (sourceApp) params.set("app", sourceApp);
  if (kind) params.set("tipo", kind);
  if (order === "recent") params.set("orden", order);
  return `#/documentos?${params}`;
}

function Facet({ label, all, value, counts, onChange }) {
  const entries = Object.entries(counts || {});
  if (!value && !entries.length) return null;
  return <Field label={label}>
    <select className="field" aria-label={label} value={value} onChange={(event) => onChange(event.target.value)}>
      <option value="">{all}</option>
      {value && !Object.hasOwn(counts || {}, value) && <option value={value}>{value}</option>}
      {entries.sort(([first], [second]) => first.localeCompare(second)).map(([key, count]) => (
        <option key={key} value={key}>{key} ({count})</option>
      ))}
    </select>
  </Field>;
}

function FileProof({ hit, deadline, occurrence, copy }) {
  const { changed, notify } = useApp();
  const [busy, run] = useBusy();
  const local = /^hoard:\/\/kafka\/document\/([^/?#]+)$/.exec(hit.uri);
  if (!local && !hit.uri.startsWith("hoard://atlas/file/")) return null;
  const page = /^page:(\d+)/.exec(hit.locator || "");
  const attach = () => run("proof", async () => {
    const args = { deadline, occurrence, page: page ? Number(page[1]) : undefined };
    const result = local
      ? await api.call("deadline_add_proof", { ...args, doc: local[1] })
      : await api.call("deadline_archive_proof", { ...args, uri: hit.uri, revision: hit.revision });
    if (result.status === "failed") {
      notify(copy.proofFailed, "error");
      return;
    }
    changed();
    window.location.hash = deadlineProofHref(deadline);
  });
  return <Busy className="btn btn-sm" busy={busy.proof} onClick={attach}>{copy.proof}</Busy>;
}

function FileResult({ hit, children }) {
  const { changed } = useApp();
  const [busy, run] = useBusy();
  return <Busy className="btn btn-sm" busy={busy.file} onClick={() => run("file", async () => {
    const receipt = await fileFromFamily(hit.uri, hit.revision);
    changed();
    window.location.hash = fileDetail(receipt);
  })}>{children}</Busy>;
}

export default function FamilySearch({ query }) {
  const { t, lang } = useApp();
  const copy = labels[lang] || labels.es;
  const active = query.get("q") || "";
  const sphere = query.get("ambito") || "personal";
  const offset = Math.max(0, Number.parseInt(query.get("desde"), 10) || 0);
  const back = query.get("vuelta") || "";
  const dossier = query.get("para") || "";
  const deadline = query.get("justificar") || "";
  const occurrence = query.get("vencimiento") || "";
  const sourceApp = query.get("app") || "";
  const kind = query.get("tipo") || "";
  const order = query.get("orden") === "recent" ? "recent" : "relevance";
  const search = { sphere, sourceApp, kind, order };
  const navigation = { back, dossier, deadline, occurrence };
  const backHref = deadline ? deadlineProofHref(deadline)
    : dossier ? `#/documentos?entregas=${encodeURIComponent(dossier)}`
    : `#/documentos${back ? `?${new URLSearchParams(back)}` : ""}`;
  const returnLabel = deadline ? copy.backToDeadline : dossier ? copy.backToDossier : t("nav_documents");
  const [text, setText] = useState(active);
  const [draftSphere, setDraftSphere] = useState(sphere);
  const [busy, run] = useBusy();
  const root = useRef(null);
  useEffect(() => { setText(active); setDraftSphere(sphere); }, [active, sphere]);
  const { data, error, loading, reload } = useLoad(
    () => active ? api.call("family_search", { query: active, sphere, offset, source_app: sourceApp, kind, order }) : Promise.resolve(null),
    [active, sphere, offset, sourceApp, kind, order],
  );
  useReferenceLinks(root, data, lang);

  const submit = (event) => {
    event.preventDefault();
    const value = text.trim();
    const next = familySearchHref(value, { ...search, ...navigation, sphere: draftSphere });
    if (window.location.hash === next && value) run("search", reload);
    else window.location.hash = next;
  };
  const refine = (filter) => {
    window.location.hash = familySearchHref(active, { ...search, ...navigation, ...filter });
  };
  const hits = data?.hits || [];
  return (
    <div className="space-y-4" ref={root}>
      <a className="btn btn-sm" href={backHref}>{returnLabel}</a>
      <h1>{copy.title}</h1>
      <form className="grid gap-3 sm:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_auto] sm:items-end" onSubmit={submit}>
        <Field label={t("search")}><input type="search" className="field" value={text} onChange={(event) => setText(event.target.value)} /></Field>
        <Field label={copy.scope}>
          <select className="field" aria-label={copy.scope} value={draftSphere} onChange={(event) => setDraftSphere(event.target.value)}>
            <option value="personal">{copy.personal}</option>
            <option value="work">{copy.work}</option>
            <option value="all">{copy.all}</option>
          </select>
        </Field>
        <button type="submit" className="btn btn-primary">{t("search")}</button>
      </form>
      <SearchPresets area="family" parameters={{ q: active, ...search }} canSave={Boolean(active)}
        href={({ q, ...filters }) => familySearchHref(q, { ...filters, ...navigation })}
        shareHref={({ q, ...filters }) => familySearchHref(q, filters)} />
      {active && (loading || busy.search) && <p className="help" role="status">{copy.loading}</p>}
      {active && !loading && !busy.search && error && (
        <div className="space-y-2">
          <p className="banner banner-danger" role="alert">{copy.failed}</p>
          <button type="button" className="btn btn-sm" onClick={() => run("search", reload)}>{t("retry")}</button>
        </div>
      )}
      {!loading && !busy.search && !error && data && (
        <section className="space-y-2" aria-label={copy.count}>
          <div className="grid gap-3 sm:grid-cols-3">
            <Facet label={copy.application} all={copy.anyApplication} value={sourceApp} counts={data.facets?.origin_app}
              onChange={(sourceApp) => refine({ sourceApp })} />
            <Facet label={copy.kind} all={copy.anyKind} value={kind} counts={data.facets?.kind}
              onChange={(kind) => refine({ kind })} />
            <Field label={copy.order}>
              <select className="field" aria-label={copy.order} value={order} onChange={(event) => refine({ order: event.target.value })}>
                <option value="relevance">{copy.relevance}</option>
                <option value="recent">{copy.recent}</option>
              </select>
            </Field>
          </div>
          {!hits.length && <Empty>{copy.empty}</Empty>}
          {hits.length > 0 && <p className="help" role="status">{data.total} {copy.count}</p>}
          {hits.map((hit) => (
            <article key={`${hit.uri}-${hit.locator || ""}`} className="panel panel-tight space-y-2">
              <div className="flex flex-wrap items-baseline gap-2">
                <h2 className="min-w-0 flex-1 wrap-anywhere"><RefLink reference={hit}>{hit.title || hit.uri}</RefLink></h2>
                <span className="chip">{hit.by_app || hit.uri.split("/")[2]}</span>
                {hit.valid_from && <time className="help" dateTime={hit.valid_from}>{dayLabel(hit.valid_from, lang, { weekday: false, year: true })}</time>}
                {hit.locator && <span className="help wrap-anywhere">{hit.locator}</span>}
              </div>
              {hit.snippet && hit.snippet !== hit.title && <p className="help wrap-anywhere">{hit.snippet}</p>}
              {hit.uri.startsWith("hoard://atlas/file/") && <FileResult hit={hit}>{copy.file}</FileResult>}
              {deadline && <FileProof hit={hit} deadline={deadline} occurrence={occurrence} copy={copy} />}
              <CitationDeadline hit={hit} dossier={dossier || undefined} />
              <CitationDossier hit={hit} defaultDossier={dossier} />
            </article>
          ))}
          <div className="flex flex-wrap gap-2">
            {data.previous_offset !== null && <a className="btn btn-sm" href={familySearchHref(active, { ...search, ...navigation, offset: data.previous_offset })}>{copy.previous}</a>}
            {data.next_offset !== null && <a className="btn btn-sm" href={familySearchHref(active, { ...search, ...navigation, offset: data.next_offset })}>{copy.next}</a>}
          </div>
        </section>
      )}
    </div>
  );
}
