import React from "react";
import { api } from "../api.js";
import { comparisonHref } from "../comparison-route.js";
import { useApp } from "../context.js";
import { CitationDeadline, CitationDossier } from "./CitationActions.jsx";
import { Empty, ErrorBox, useLoad } from "./ui.jsx";

const labels = {
  es: { title: "Comparar documentos", before: "Antes", after: "Después", swap: "Intercambiar versiones",
    loading: "Comparando documentos…", pick: "Selecciona dos documentos en el archivo.",
    same: "El texto archivado coincide.", incomplete: "La comparación tiene páginas con texto sin extraer.",
    unknown: "El texto disponible no permite determinar si las versiones coinciden.", page: "Página",
    count: "Cambios", first: "Primeros cambios", next: "Siguientes cambios", clipped: "Fragmento abreviado", backToDossier: "Volver al expediente",
    change: { insert: "Texto añadido", delete: "Texto eliminado", replace: "Texto modificado" } },
  en: { title: "Compare documents", before: "Before", after: "After", swap: "Swap versions",
    loading: "Comparing documents…", pick: "Select two documents in the archive.",
    same: "The archived text matches.", incomplete: "Some pages have no extracted text.",
    unknown: "The available text is insufficient to determine if the versions match.", page: "Page",
    count: "Changes", first: "First changes", next: "Next changes", clipped: "Shortened excerpt", backToDossier: "Back to dossier",
    change: { insert: "Added text", delete: "Removed text", replace: "Changed text" } },
};

export function comparisonLabel(lang) {
  return (labels[lang] || labels.es).title;
}

function documentHref(id, page) {
  return `#/documentos/${encodeURIComponent(id)}${page ? `?p=${page}` : ""}`;
}

function Excerpt({ text, pages, excerpt_truncated: shortened, pages_truncated: pageListShortened, doc, label, copy, dossier }) {
  const citation = text && !shortened && !pageListShortened && pages.length === 1 ? {
    uri: `hoard://kafka/document/${doc.doc_id}`, revision: doc.revision,
    title: doc.title, locator: `page:${pages[0]}`, snippet: text,
  } : null;
  return (
    <div className="min-w-0 space-y-2 border-l-2 border-[var(--line)] pl-3">
      <h3>{label}</h3>
      {text ? <p className="m-0 whitespace-pre-wrap wrap-anywhere">{text}</p> : <span aria-hidden="true">—</span>}
      {shortened && <p className="help">{copy.clipped}</p>}
      {pages.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {pages.map((page) => <a key={page} href={documentHref(doc.doc_id, page)}>{copy.page} {page}</a>)}
          {pageListShortened && <a href={documentHref(doc.doc_id)}>…</a>}
        </div>
      )}
      {citation && (
        <div className="space-y-2">
          <CitationDeadline hit={citation} />
          <CitationDossier hit={citation} defaultDossier={dossier} />
        </div>
      )}
    </div>
  );
}

export default function DocumentComparison({ query }) {
  const { t, lang } = useApp();
  const copy = labels[lang] || labels.es;
  const before = query.get("antes") || "";
  const after = query.get("despues") || "";
  const offset = Math.max(0, Number.parseInt(query.get("desde"), 10) || 0);
  const back = query.get("vuelta") || "";
  const dossier = query.get("expediente") || "";
  const selected = before && after;
  const returnHref = dossier ? `#/documentos?entregas=${encodeURIComponent(dossier)}`
    : back ? `#/documentos?${new URLSearchParams(back)}` : "#/documentos";
  const { data, error, loading, reload } = useLoad(
    () => selected ? api.call("doc_compare", { before, after, offset }) : Promise.resolve(null),
    [before, after, offset],
  );
  return (
    <div className="space-y-4">
      <a className="btn btn-sm" href={returnHref}>{dossier ? copy.backToDossier : t("nav_documents")}</a>
      <header className="flex flex-wrap items-baseline justify-between gap-2">
        <h1>{copy.title}</h1>
        {selected && <a className="btn btn-sm" href={comparisonHref(after, before, { back, dossier })}>{copy.swap}</a>}
      </header>
      {!selected && <Empty>{copy.pick}</Empty>}
      {selected && loading && <p className="help" role="status">{copy.loading}</p>}
      {!loading && error && <div className="space-y-2"><ErrorBox error={error} /><button type="button" className="btn btn-sm" onClick={reload}>{t("retry")}</button></div>}
      {!loading && !error && data && (
        <section className="space-y-3">
          <div className="panel grid gap-2 sm:grid-cols-2">
            {[["before", copy.before], ["after", copy.after]].map(([side, label]) => (
              <div key={side} className="min-w-0">
                <p className="help">{label}</p>
                <a className="wrap-anywhere" href={documentHref(data[side].doc_id)}>{data[side].title}</a>
              </div>
            ))}
          </div>
          {data.same_text === true && <Empty>{copy.same}</Empty>}
          {data.same_text === null && <Empty>{copy.unknown}</Empty>}
          {data.same_text === false && <p className="help" role="status">{copy.count} · {data.total_changes}</p>}
          {data.same_text === false && !data.complete_text_available && <p className="help">{copy.incomplete}</p>}
          {data.changes.map((change) => (
            <article key={change.index} className="panel space-y-3">
              <h2>{copy.change[change.kind]}</h2>
              <div className="grid gap-3 sm:grid-cols-2">
                <Excerpt {...change.before} doc={data.before} label={copy.before} copy={copy} dossier={dossier} />
                <Excerpt {...change.after} doc={data.after} label={copy.after} copy={copy} dossier={dossier} />
              </div>
            </article>
          ))}
          <div className="flex flex-wrap gap-2">
            {offset > 0 && <a className="btn btn-sm" href={comparisonHref(before, after, { back, dossier })}>{copy.first}</a>}
            {data.next_offset !== null && <a className="btn btn-sm" href={comparisonHref(before, after, { offset: data.next_offset, back, dossier })}>{copy.next}</a>}
          </div>
        </section>
      )}
    </div>
  );
}
