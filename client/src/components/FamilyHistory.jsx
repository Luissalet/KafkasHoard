import React, { useEffect, useRef } from "react";
import { api } from "../api.js";
import { comparisonHref } from "../comparison-route.js";
import { useApp } from "../context.js";
import { loadFamilyLinks } from "./FamilyLinks.jsx";
import { Empty, ErrorBox, useLoad } from "./ui.jsx";

export const historyLabels = {
  es: { title: "Entregas de la familia", source: "Abrir origen", previous: "Versión anterior", result: "Abrir resultado",
    dossier: "Abrir expediente", view: "Ver entregas del expediente", quote: "Abrir cita", loading: "Cargando entregas…",
    empty: "Todavía no hay entregas.", revision: "Revisión", due: "Vencimiento de esta revisión",
    study: "Pasaje enviado a un cuaderno", application: "Documento adjuntado a una candidatura", agreements: "Acuerdo y revisiones",
    package: "Paquete guardado en un proyecto", project: "Abrir proyecto", atlas: "Original archivado desde Atlas",
    memory: "Documento publicado en la memoria", sourceRevision: "Abrir revisión original", citedDeadline: "Plazo creado desde una cita",
    deadlineSources: "Citas y revisiones", filedCitation: "Cita guardada en el expediente", compare: "Comparar con la revisión anterior",
    previousUnavailable: "El expediente aún no tiene archivada la revisión anterior.", sharedOriginal: "Original enviado a un proyecto" },
  en: { title: "Family deliveries", source: "Open source", previous: "Previous revision", result: "Open result",
    dossier: "Open dossier", view: "View dossier deliveries", quote: "Open citation", loading: "Loading deliveries…",
    empty: "There are no deliveries yet.", revision: "Revision", due: "Due date in this revision",
    study: "Passage sent to a notebook", application: "Document attached to a job application", agreements: "Agreement and revisions",
    package: "Package saved to a project", project: "Open project", atlas: "Original filed from Atlas",
    memory: "Document published to memory", sourceRevision: "Open original revision", citedDeadline: "Deadline created from a citation",
    deadlineSources: "Citations and revisions", filedCitation: "Citation saved to the dossier", compare: "Compare with previous revision",
    previousUnavailable: "The previous revision is still pending in this dossier.", sharedOriginal: "Original sent to a project" },
};

function localHref(ref) {
  const found = /^hoard:\/\/kafka\/(document|dossier|deadline)\/([^/?#]+)$/.exec(ref.uri);
  if (!found) return null;
  const [, kind, id] = found;
  if (kind === "dossier") return `#/expedientes/${id}`;
  if (kind === "deadline") return `#/?deadline=${id}`;
  const page = /^page:(\d+)/.exec(ref.locator || "");
  return `#/documentos/${id}${page ? `?p=${page[1]}` : ""}`;
}

export function RefLink({ reference, children }) {
  if (!reference?.uri) return null;
  const local = localHref(reference);
  return <a href={local || reference.uri} data-hoard-uri={local ? undefined : reference.uri}
    data-hoard-locator={local ? undefined : reference.locator}>{children}</a>;
}

export function useReferenceLinks(root, content, lang) {
  useEffect(() => {
    const node = root.current;
    if (!node || !content) return undefined;
    let active = true;
    let handle;
    loadFamilyLinks().then((module) => {
      if (active && module) handle = module.enhance(node, { lang, describe: false });
    });
    return () => { active = false; handle?.disconnect(); };
  }, [root, content, lang]);
}

export default function FamilyHistory({ uri = "", dossier = "", showEmpty = false }) {
  const { t, lang, version } = useApp();
  const copy = historyLabels[lang] || historyLabels.es;
  const { data, error, reload } = useLoad(() => api.call("family_delivery_history", { uri, dossier }), [uri, dossier, version]);
  const root = useRef(null);
  const entries = data?.deliveries || [];
  const title = uri.startsWith("hoard://kafka/deadline/")
    ? (entries.some(({ operation }) => operation === "deadline_from_citation") ? copy.deadlineSources : copy.agreements)
    : copy.title;
  useReferenceLinks(root, data, lang);

  if (!entries.length && !showEmpty) return null;
  return (
    <section className="space-y-2" ref={root} aria-label={title}>
      {!showEmpty && <h2>{title}</h2>}
      {error && <><ErrorBox error={error} /><button type="button" className="btn btn-sm" onClick={reload}>{t("retry")}</button></>}
      {!data && !error && <p className="help" role="status">{copy.loading}</p>}
      {data && !entries.length && <Empty>{copy.empty}</Empty>}
      {entries.map(({ request, response, operation, comparison }) => {
        const { origin, payload } = request;
        const dossierId = payload.dossier?.uri.split("/").pop();
        const quotes = payload.agreement ? [payload.agreement] : (payload.citations || payload.passages || []);
        const sourceView = operation === "atlas_file_archive" && payload.source_revision
          ? `/api/family/archive-source?${new URLSearchParams({ uri: origin.uri, revision: payload.source_revision })}`
          : null;
        const headings = { study_import_passages: copy.study, application_attach_record: copy.application,
          dossier_package_upload: copy.package, atlas_file_archive: copy.atlas, memory_document_publish: copy.memory,
          deadline_from_citation: copy.citedDeadline, dossier_add_citation: copy.filedCitation, document_original_upload: copy.sharedOriginal };
        return (
          <article className="panel space-y-2" key={request.request_id}>
            <header className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <span className="font-semibold wrap-anywhere">{headings[operation] || `${copy.revision} ${origin.revision}`}</span>
              <RefLink reference={origin}>{copy.source}</RefLink>
              {sourceView && <a href={sourceView} target="_blank" rel="noopener">{copy.sourceRevision}</a>}
              <RefLink reference={response.result}>{copy.result}</RefLink>
              <RefLink reference={payload.previous}>{copy.previous}</RefLink>
              {comparison && <a href={comparisonHref(comparison.before, comparison.after, { dossier: dossierId })}>{copy.compare}</a>}
              <RefLink reference={payload.dossier}>{copy.dossier}</RefLink>
              <RefLink reference={payload.project}>{copy.project}</RefLink>
              {dossierId && !dossier && <a href={`#/documentos?entregas=${encodeURIComponent(dossierId)}`}>{copy.view}</a>}
            </header>
            {operation === "archive_revision" && payload.previous && !comparison && <p className="help">{copy.previousUnavailable}</p>}
            {payload.due && <p className="help">{copy.due} <time dateTime={payload.due}>{payload.due}</time></p>}
            {payload.source_revision && <p className="help wrap-anywhere">{copy.revision} {payload.source_revision}</p>}
            {operation === "dossier_add_citation" && payload.title && <p className="font-medium wrap-anywhere">{payload.title}</p>}
            {payload.purpose && <p className="wrap-anywhere">{payload.purpose}</p>}
            {quotes.map((quote, index) => (
              <blockquote className="m-0 wrap-anywhere" key={index}>
                {quote.excerpt && <p>{quote.excerpt}</p>}
                <RefLink reference={quote.source}>{copy.quote}{quote.source.locator ? ` · ${quote.source.locator}` : ""}</RefLink>
              </blockquote>
            ))}
          </article>
        );
      })}
    </section>
  );
}
