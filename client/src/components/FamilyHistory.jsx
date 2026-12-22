import React, { useEffect, useRef } from "react";
import { api } from "../api.js";
import { comparisonHref } from "../comparison-route.js";
import { useApp } from "../context.js";
import { loadFamilyLinks } from "./FamilyLinks.jsx";
import { Empty, ErrorBox, Field, useLoad } from "./ui.jsx";

export const historyLabels = {
  es: { title: "Entregas de la familia", source: "Abrir origen", previous: "Versión anterior", result: "Abrir resultado",
    dossier: "Abrir expediente", view: "Ver entregas del expediente", quote: "Abrir cita", loading: "Cargando entregas…",
    empty: "Todavía no hay entregas.", revision: "Revisión", due: "Vencimiento de esta revisión",
    study: "Pasaje enviado a un cuaderno", application: "Documento adjuntado a una candidatura", agreements: "Acuerdo y revisiones",
    package: "Paquete guardado en un proyecto", project: "Abrir proyecto", atlas: "Original archivado desde Atlas",
    memory: "Documento publicado en la memoria", sourceRevision: "Abrir revisión original", citedDeadline: "Plazo creado desde una cita", commitment: "Acuerdo de una reunión", commitmentStates: { planned: "Previsto", done: "Hecho", cancelled: "Cancelado" },
    deadlineSources: "Citas y revisiones", filedCitation: "Cita guardada en el expediente", compare: "Comparar con la revisión anterior",
    previousUnavailable: "El expediente aún no tiene archivada la revisión anterior.", sharedOriginal: "Original enviado a un proyecto",
    history: "Historial de entregas", operation: "Tipo de entrega", every: "Todas las operaciones", nextPage: "Entregas anteriores",
    previousPage: "Entregas más recientes", receivedRevision: "Revisión recibida", receivedAgreement: "Acuerdo recibido",
    noMatches: "No hay entregas con este filtro.", receiptTitle: "Entrega de la familia",
    receiptMissing: "La entrega no está en el historial.", openReceipt: "Ver entrega", copyReceipt: "Copiar enlace de la entrega",
    backToHistory: "Volver al historial", dossierDeadline: "Plazo creado en el expediente" },
  en: { title: "Family deliveries", source: "Open source", previous: "Previous revision", result: "Open result",
    dossier: "Open dossier", view: "View dossier deliveries", quote: "Open citation", loading: "Loading deliveries…",
    empty: "There are no deliveries yet.", revision: "Revision", due: "Due date in this revision",
    study: "Passage sent to a notebook", application: "Document attached to a job application", agreements: "Agreement and revisions",
    package: "Package saved to a project", project: "Open project", atlas: "Original filed from Atlas",
    memory: "Document published to memory", sourceRevision: "Open original revision", citedDeadline: "Deadline created from a citation", commitment: "Meeting agreement", commitmentStates: { planned: "Planned", done: "Done", cancelled: "Cancelled" },
    deadlineSources: "Citations and revisions", filedCitation: "Citation saved to the dossier", compare: "Compare with previous revision",
    previousUnavailable: "The previous revision is still pending in this dossier.", sharedOriginal: "Original sent to a project",
    history: "Delivery history", operation: "Delivery type", every: "All operations", nextPage: "Older deliveries",
    previousPage: "Newer deliveries", receivedRevision: "Received revision", receivedAgreement: "Received agreement",
    noMatches: "No deliveries match this filter.", receiptTitle: "Family delivery",
    receiptMissing: "The delivery is no longer in the history.", openReceipt: "View delivery", copyReceipt: "Copy delivery link",
    backToHistory: "Back to history", dossierDeadline: "Deadline created in the dossier" },
};

export function deliveryHistoryHref({ dossier = "", operation = "", offset = 0, receipt = "" } = {}) {
  const query = new URLSearchParams({ entregas: dossier || "1" });
  if (operation) query.set("tipoEntrega", operation);
  if (offset > 0) query.set("desdeEntrega", String(offset));
  if (receipt) query.set("entrega", receipt);
  return `#/documentos?${query}`;
}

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

export default function FamilyHistory({ uri = "", dossier = "", showEmpty = false, browse, query }) {
  const { t, lang, version, notify } = useApp();
  const copy = historyLabels[lang] || historyLabels.es;
  const filter = browse ? query?.get("tipoEntrega") || "" : "";
  const offset = browse ? Math.max(0, Number.parseInt(query?.get("desdeEntrega"), 10) || 0) : 0;
  const receipt = browse ? query?.get("entrega") || "" : "";
  const { data, error, loading, reload } = useLoad(
    () => api.call("family_delivery_history", receipt ? { request_id: receipt }
      : { uri, dossier, operation: filter, offset, limit: browse ? 12 : undefined }),
    [uri, dossier, filter, offset, receipt, browse, version],
  );
  const root = useRef(null);
  const receiptNode = useRef(null);
  const entries = !loading && !error ? data?.deliveries || [] : [];
  const title = uri.startsWith("hoard://kafka/deadline/")
    ? (entries.some(({ operation }) => operation === "deadline_from_citation") ? copy.deadlineSources : copy.agreements)
    : copy.title;
  useReferenceLinks(root, data, lang);
  useEffect(() => {
    if (receipt) receiptNode.current?.focus();
  }, [receipt, data]);
  const copyLink = async (href) => {
    try {
      await navigator.clipboard.writeText(new URL(href, window.location.href).href);
      notify(t("copied"));
    } catch {
      notify(t("copy_failed"), "error");
    }
  };

  if (!entries.length && !showEmpty) return null;
  const headings = { study_import_passages: copy.study, application_attach_record: copy.application,
    dossier_package_upload: copy.package, atlas_file_archive: copy.atlas, memory_document_publish: copy.memory,
    deadline_from_citation: copy.citedDeadline, dossier_add_citation: copy.filedCitation, document_original_upload: copy.sharedOriginal,
    dossier_add_deadline: copy.dossierDeadline, agenda_put_milestone: copy.commitment };
  const operations = { archive_revision: copy.receivedRevision, deadline_from_agreement: copy.receivedAgreement, ...headings };
  return (
    <section className="space-y-2" ref={root} aria-label={receipt ? copy.receiptTitle : browse ? copy.history : title}>
      {!showEmpty && <h2>{title}</h2>}
      {receipt && <>
        <a className="btn btn-sm" href={deliveryHistoryHref({ dossier, operation: filter, offset })}>{copy.backToHistory}</a>
        <h1>{copy.receiptTitle}</h1>
      </>}
      {browse && !receipt && <>
        <h2>{copy.history}</h2>
        <Field label={copy.operation}>
          <select className="field max-w-full sm:max-w-sm" value={filter}
            onChange={(event) => { window.location.hash = deliveryHistoryHref({ dossier, operation: event.target.value }); }}>
            <option value="">{copy.every}</option>
            {Object.entries(operations).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
          </select>
        </Field>
      </>}
      {error && <><ErrorBox error={error} /><button type="button" className="btn btn-sm" onClick={reload}>{t("retry")}</button></>}
      {loading && <p className="help" role="status">{copy.loading}</p>}
      {!loading && !error && data && !entries.length && <Empty>{receipt ? copy.receiptMissing : filter ? copy.noMatches : copy.empty}</Empty>}
      {entries.map(({ request, response, operation, comparison }) => {
        const { origin, payload } = request;
        const dossierId = payload.dossier?.uri.split("/").pop();
        const href = deliveryHistoryHref({ dossier: browse ? dossier : dossierId, operation: filter, offset, receipt: request.request_id });
        const agreed = operation === "agenda_put_milestone";
        const quotes = payload.agreement ? [payload.agreement] : agreed ? [{ source: origin, excerpt: payload.quote }] : (payload.citations || payload.passages || []);
        const sourceView = operation === "atlas_file_archive" && payload.source_revision
          ? `/api/family/archive-source?${new URLSearchParams({ uri: origin.uri, revision: payload.source_revision })}`
          : null;
        return (
          <article className="panel space-y-2" key={request.request_id} ref={receipt ? receiptNode : undefined} tabIndex={receipt ? -1 : undefined}>
            <header className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <span className="font-semibold wrap-anywhere">{headings[operation] || `${copy.revision} ${origin.revision}`}</span>
              <RefLink reference={origin}>{copy.source}</RefLink>
              {sourceView && <a href={sourceView} target="_blank" rel="noopener">{copy.sourceRevision}</a>}
              <RefLink reference={response.result}>{copy.result}</RefLink>
              <RefLink reference={payload.previous}>{copy.previous}</RefLink>
              {comparison && <a href={comparisonHref(comparison.before, comparison.after, { dossier: dossierId })}>{copy.compare}</a>}
              {payload.dossier?.uri !== origin.uri && <RefLink reference={payload.dossier}>{copy.dossier}</RefLink>}
              <RefLink reference={payload.project}>{copy.project}</RefLink>
              {dossierId && !dossier && <a href={`#/documentos?entregas=${encodeURIComponent(dossierId)}`}>{copy.view}</a>}
              {!receipt && <a href={href}>{copy.openReceipt}</a>}
              <button type="button" className="btn btn-sm" onClick={() => copyLink(href)}>{copy.copyReceipt}</button>
            </header>
            {operation === "archive_revision" && payload.previous && !comparison && <p className="help">{copy.previousUnavailable}</p>}
            {agreed && <p className="wrap-anywhere">{payload.caption} · <time dateTime={payload.start}>{payload.start.slice(0, 10)}</time> · {copy.commitmentStates[payload.state] || payload.state}</p>}
            {payload.due && <p className="help">{copy.due} <time dateTime={payload.due}>{payload.due}</time></p>}
            {payload.source_revision && <p className="help wrap-anywhere">{copy.revision} {payload.source_revision}</p>}
            {["dossier_add_citation", "dossier_add_deadline"].includes(operation) && payload.title && <p className="font-medium wrap-anywhere">{payload.title}</p>}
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
      {browse && !receipt && data && !loading && !error && (
        <div className="flex flex-wrap gap-2">
          {data.previous_offset !== null && <a className="btn btn-sm" href={deliveryHistoryHref({ dossier, operation: filter, offset: data.previous_offset })}>{copy.previousPage}</a>}
          {data.next_offset !== null && <a className="btn btn-sm" href={deliveryHistoryHref({ dossier, operation: filter, offset: data.next_offset })}>{copy.nextPage}</a>}
        </div>
      )}
    </section>
  );
}
