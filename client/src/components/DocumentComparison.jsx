import React, { useState } from "react";
import { api } from "../api.js";
import { comparisonHref } from "../comparison-route.js";
import { useApp } from "../context.js";
import { CitationDeadline, CitationDossier } from "./CitationActions.jsx";
import { Empty, ErrorBox, Field, useLoad } from "./ui.jsx";

const labels = {
  es: { title: "Comparar documentos", before: "Antes", after: "Después", swap: "Intercambiar versiones",
    loading: "Comparando documentos…", pick: "Selecciona dos documentos en el archivo.",
    same: "El texto archivado coincide.", incomplete: "La comparación tiene páginas con texto sin extraer.",
    unknown: "El texto disponible no permite determinar si las versiones coinciden.", page: "Página",
    count: "Cambios", first: "Primeros cambios", next: "Siguientes cambios", clipped: "Fragmento abreviado", backToDossier: "Volver al expediente",
    pages: "Elegir páginas", beforePages: "Páginas de antes", afterPages: "Páginas de después", apply: "Comparar estas páginas",
    pageHint: "Por ejemplo, 2–5, 9. Deja el campo vacío para comparar todas.", invalidPages: "Usa páginas positivas y hasta 200 por documento.",
    change: { insert: "Texto añadido", delete: "Texto eliminado", replace: "Texto modificado" } },
  en: { title: "Compare documents", before: "Before", after: "After", swap: "Swap versions",
    loading: "Comparing documents…", pick: "Select two documents in the archive.",
    same: "The archived text matches.", incomplete: "Some pages have no extracted text.",
    unknown: "The available text is insufficient to determine if the versions match.", page: "Page",
    count: "Changes", first: "First changes", next: "Next changes", clipped: "Shortened excerpt", backToDossier: "Back to dossier",
    pages: "Choose pages", beforePages: "Pages before", afterPages: "Pages after", apply: "Compare these pages",
    pageHint: "For example, 2–5, 9. Leave blank to compare every page.", invalidPages: "Enter positive page numbers and choose up to 200 per document.",
    change: { insert: "Added text", delete: "Removed text", replace: "Changed text" } },
};

export function comparisonLabel(lang) {
  return (labels[lang] || labels.es).title;
}

function documentHref(id, page) {
  return `#/documentos/${encodeURIComponent(id)}${page ? `?p=${page}` : ""}`;
}

function comparisonPages(value) {
  if (!value.trim()) return undefined;
  const pages = new Set();
  for (const part of value.split(",")) {
    const match = /^(\d+)(?:\s*[-–]\s*(\d+))?$/.exec(part.trim());
    if (!match) return null;
    const start = Number(match[1]);
    const end = Number(match[2] || match[1]);
    if (start < 1 || end < start || end > 2147483647 || end - start >= 200) return null;
    for (let page = start; page <= end; page += 1) pages.add(page);
    if (pages.size > 200) return null;
  }
  return [...pages];
}

function PageSelection({ initialBefore, initialAfter, copy, invalid, onApply }) {
  const [before, setBefore] = useState(initialBefore);
  const [after, setAfter] = useState(initialAfter);
  return (
    <details className="k-bloque k-junto" open={invalid || undefined}>
      <summary className="cursor-pointer font-semibold">{copy.pages}</summary>
      <form className="mt-2 space-y-2" onSubmit={(event) => {
        event.preventDefault();
        onApply(before.trim(), after.trim());
      }}>
        <p className="h-sub">{copy.pageHint}</p>
        <div className="k-campos">
          <Field label={copy.beforePages}><input className="h-campo" value={before} onChange={(event) => setBefore(event.target.value)} /></Field>
          <Field label={copy.afterPages}><input className="h-campo" value={after} onChange={(event) => setAfter(event.target.value)} /></Field>
        </div>
        <button type="submit" className="h-btn">{copy.apply}</button>
      </form>
    </details>
  );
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
      {shortened && <p className="h-sub">{copy.clipped}</p>}
      {pages.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {pages.map((page) => <a key={page} href={documentHref(doc.doc_id, page)}>{copy.page} {page}</a>)}
          {pageListShortened && <a href={documentHref(doc.doc_id)}>…</a>}
        </div>
      )}
      {citation && (
        <div className="space-y-2">
          <CitationDeadline hit={citation} dossier={dossier || undefined} />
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
  const beforePages = query.get("paginasAntes") || "";
  const afterPages = query.get("paginasDespues") || "";
  const firstPages = comparisonPages(beforePages);
  const secondPages = comparisonPages(afterPages);
  const invalid = firstPages === null || secondPages === null;
  const selected = before && after;
  const options = { back, dossier, beforePages, afterPages };
  const returnHref = dossier ? `#/documentos?entregas=${encodeURIComponent(dossier)}`
    : back ? `#/documentos?${new URLSearchParams(back)}` : "#/documentos";
  const { data, error, loading, reload } = useLoad(
    () => selected && !invalid ? api.call("doc_compare", { before, after, offset, before_pages: firstPages, after_pages: secondPages }) : Promise.resolve(null),
    [before, after, offset, beforePages, afterPages],
  );
  return (
    <div className="space-y-4">
      <a className="h-btn" href={returnHref}>{dossier ? copy.backToDossier : t("nav_documents")}</a>
      <header className="flex flex-wrap items-baseline justify-between gap-2">
        <h1>{copy.title}</h1>
        {selected && <a className="h-btn" href={comparisonHref(after, before, { ...options, beforePages: afterPages, afterPages: beforePages })}>{copy.swap}</a>}
      </header>
      {!selected && <Empty>{copy.pick}</Empty>}
      {selected && <PageSelection key={JSON.stringify([before, after, beforePages, afterPages])}
        copy={copy} initialBefore={beforePages} initialAfter={afterPages} invalid={invalid}
        onApply={(left, right) => { window.location.hash = comparisonHref(before, after, { ...options, beforePages: left, afterPages: right }); }} />}
      {invalid && <p className="h-aviso k-aviso-x" role="alert">{copy.invalidPages}</p>}
      {selected && !invalid && loading && <p className="h-sub" role="status">{copy.loading}</p>}
      {!invalid && !loading && error && <div className="space-y-2"><ErrorBox error={error} /><button type="button" className="h-btn" onClick={reload}>{t("retry")}</button></div>}
      {!invalid && !loading && !error && data && (
        <section className="space-y-3">
          <div className="k-bloque grid gap-2 sm:grid-cols-2">
            {[["before", copy.before], ["after", copy.after]].map(([side, label]) => (
              <div key={side} className="min-w-0">
                <p className="h-sub">{label}</p>
                <a className="wrap-anywhere" href={documentHref(data[side].doc_id)}>{data[side].title}</a>
              </div>
            ))}
          </div>
          {data.same_text === true && <Empty>{copy.same}</Empty>}
          {data.same_text === null && <Empty>{copy.unknown}</Empty>}
          {data.same_text === false && <p className="h-sub" role="status">{copy.count}, {data.total_changes}</p>}
          {data.same_text === false && !data.complete_text_available && <p className="h-sub">{copy.incomplete}</p>}
          {data.changes.map((change) => (
            <article key={change.index} className="k-bloque space-y-3">
              <h2>{copy.change[change.kind]}</h2>
              <div className="k-campos">
                <Excerpt {...change.before} doc={data.before} label={copy.before} copy={copy} dossier={dossier} />
                <Excerpt {...change.after} doc={data.after} label={copy.after} copy={copy} dossier={dossier} />
              </div>
            </article>
          ))}
          <div className="flex flex-wrap gap-2">
            {offset > 0 && <a className="h-btn" href={comparisonHref(before, after, options)}>{copy.first}</a>}
            {data.next_offset !== null && <a className="h-btn" href={comparisonHref(before, after, { ...options, offset: data.next_offset })}>{copy.next}</a>}
          </div>
        </section>
      )}
    </div>
  );
}
