import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { dayLabel } from "../format.js";
import { familySearchHref, familySearchLabel } from "./FamilySearch.jsx";
import { Busy, Empty, ErrorBox, Field, useBusy, useLoad } from "./ui.jsx";

const labels = {
  es: { title: "Justificantes", add: "Añadir justificante", search: "Buscar documentos por título", choose: "Documento justificante",
    option: "Elige un documento", page: "Página del justificante", occurrence: "Vencimiento del justificante",
    loading: "Cargando justificantes…", searching: "Cargando documentos…", noDocs: "No hay documentos para esta búsqueda.",
    empty: "Este plazo aún no tiene justificantes.", saved: "Justificante guardado", pageLabel: "Página",
    complete: "Guardar y completar", completed: "Vencimiento completado con su justificante" },
  en: { title: "Proof documents", add: "Add proof document", search: "Find documents by title", choose: "Proof document",
    option: "Choose a document", page: "Page of the proof", occurrence: "Due date for the proof",
    loading: "Loading proof documents…", searching: "Loading documents…", noDocs: "No documents match this search.",
    empty: "This deadline has no proof documents yet.", saved: "Proof document saved", pageLabel: "Page",
    complete: "Save and complete", completed: "Occurrence completed with its proof document" },
};

function ProofPicker({ deadline, copy }) {
  const { t, changed, notify } = useApp();
  const [opened, setOpened] = useState(false);
  const [term, setTerm] = useState("");
  const [query, setQuery] = useState("");
  const [doc, setDoc] = useState("");
  const [page, setPage] = useState("");
  const [occurrence, setOccurrence] = useState(deadline.date);
  const [busy, run] = useBusy();
  const { data, error, reload } = useLoad(
    () => opened ? api.call("docs_list", { text: query, include_archived: true, limit: 30 }) : Promise.resolve(null),
    [opened, query],
  );
  const documents = data?.documents || [];
  return (
    <details className="panel panel-tight space-y-3" onToggle={(event) => {
      if (event.currentTarget.open) setOpened(true);
    }}>
      <summary className="cursor-pointer font-semibold">{copy.add}</summary>
      <form className="flex flex-wrap items-end gap-2" onSubmit={(event) => {
        event.preventDefault();
        const value = term.trim();
        setDoc("");
        if (value === query) reload();
        else setQuery(value);
      }}>
        <Field label={copy.search} className="min-w-0 flex-1">
          <input type="search" className="field" value={term} onChange={(event) => setTerm(event.target.value)} />
        </Field>
        <button type="submit" className="btn btn-sm">{t("search")}</button>
      </form>
      {opened && !data && !error && <p className="help" role="status">{copy.searching}</p>}
      {error && <div className="space-y-2"><ErrorBox error={error} /><button type="button" className="btn btn-sm" onClick={reload}>{t("retry")}</button></div>}
      {!error && data && !documents.length && <Empty>{copy.noDocs}</Empty>}
      {!error && documents.length > 0 && (
        <form className="space-y-2" onSubmit={(event) => {
          event.preventDefault();
          const details = event.currentTarget.closest("details");
          const complete = event.nativeEvent.submitter?.value === "complete";
          run("save", async () => {
            const result = await api.call(complete ? "deadline_complete_with_proof" : "deadline_add_proof", {
              deadline: deadline.id, doc, page: page ? Number(page) : undefined, occurrence,
            });
            if (details) details.open = false;
            setDoc("");
            setPage("");
            notify(result.completed ? copy.completed : copy.saved);
            changed();
          });
        }}>
          <Field label={copy.choose}>
            <select className="field max-w-full" value={doc} onChange={(event) => setDoc(event.target.value)} required>
              <option value="">{copy.option}</option>
              {documents.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}
            </select>
          </Field>
          <div className="grid gap-2 sm:grid-cols-2">
            <Field label={copy.page}><input className="field" type="number" min="1" value={page} onChange={(event) => setPage(event.target.value)} /></Field>
            <Field label={copy.occurrence}><input className="field" type="date" value={occurrence} onChange={(event) => setOccurrence(event.target.value)} required /></Field>
          </div>
          <div className="flex flex-wrap gap-2">
            <Busy className="btn btn-sm" type="submit" busy={busy.save}>{t("save")}</Busy>
            {deadline.state === "open" && occurrence === deadline.date && (
              <Busy className="btn btn-sm" type="submit" value="complete" busy={busy.save}>{copy.complete}</Busy>
            )}
          </div>
        </form>
      )}
    </details>
  );
}

export default function DeadlineProofs({ deadline, focus }) {
  const { t, lang, version } = useApp();
  const copy = labels[lang] || labels.es;
  const { data, loading, error, reload } = useLoad(
    () => api.call("deadline_list_proofs", { deadline: deadline.id }), [deadline.id, version],
  );
  const root = useRef(null);
  useEffect(() => {
    if (focus) root.current?.focus();
  }, [focus]);
  return (
    <section className="space-y-2" aria-label={copy.title} ref={root} tabIndex={-1}>
      <header className="flex flex-wrap items-baseline gap-2">
        <h2>{copy.title}</h2>
        <a className="btn btn-sm" href={familySearchHref("", { deadline: deadline.id, occurrence: deadline.date })}>{familySearchLabel(lang)}</a>
      </header>
      <ProofPicker key={`${deadline.id}:${deadline.date}`} deadline={deadline} copy={copy} />
      {loading && <p role="status" className="help">{copy.loading}</p>}
      {error && <div className="space-y-2"><ErrorBox error={error} /><button type="button" className="btn btn-sm" onClick={reload}>{t("retry")}</button></div>}
      {!loading && !error && data && (data.proofs.length === 0 ? <Empty>{copy.empty}</Empty> : (
        <ul className="m-0 list-none space-y-2 p-0">
          {data.proofs.map(({ document, occurrence, title }) => {
            const page = document.locator?.split(":")[1];
            const id = document.uri.split("/").pop();
            const query = new URLSearchParams({ plazo: deadline.id });
            if (page) query.set("p", page);
            return (
              <li key={JSON.stringify([document.uri, document.locator, occurrence])} className="panel panel-tight flex flex-wrap items-baseline gap-2">
                <a className="min-w-0 flex-1 wrap-anywhere" href={`#/documentos/${encodeURIComponent(id)}?${query}`}>{title}</a>
                {page && <span className="help">{copy.pageLabel} {page}</span>}
                <time className="help" dateTime={occurrence}>{dayLabel(occurrence, lang, { year: true })}</time>
              </li>
            );
          })}
        </ul>
      ))}
    </section>
  );
}
