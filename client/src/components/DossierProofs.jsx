import React, { useEffect, useRef } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { deadlineProofHref } from "../deadline-proof-route.js";
import { dayLabel } from "../format.js";
import { SendOriginals } from "./SelectionFamilyActions.jsx";
import { Empty, ErrorBox, useLoad } from "./ui.jsx";

const labels = {
  es: { title: "Justificantes del expediente", loading: "Cargando justificantes…", page: "Página",
    empty: "El expediente todavía no tiene justificantes.", send: "Enviar justificantes a un proyecto" },
  en: { title: "Dossier proof documents", loading: "Loading proof documents…", page: "Page",
    empty: "The dossier has no proof documents yet.", send: "Send proof documents to a project" },
};

function documentHref(document, dossier) {
  const query = new URLSearchParams({ expedienteJustificante: dossier });
  const page = /^page:(\d+)$/.exec(document.locator || "");
  if (page) query.set("p", page[1]);
  return `#/documentos/${encodeURIComponent(document.uri.split("/").pop())}?${query}`;
}

export default function DossierProofs({ dossier, focus }) {
  const { t, lang, version } = useApp();
  const copy = labels[lang] || labels.es;
  const root = useRef(null);
  const { data, error, loading, reload } = useLoad(() => api.call("kafka_dossier_proofs", { dossier }), [dossier, version]);
  useEffect(() => {
    if (focus) root.current?.focus();
  }, [focus]);
  const documents = [...new Map((data?.proofs || []).map(({ document }) => [
    document.uri, { id: document.uri.split("/").pop(), title: document.title },
  ])).values()];
  return (
    <section className="space-y-2" aria-label={copy.title} ref={root} tabIndex={-1}>
      <h2>{copy.title}</h2>
      {loading && <p className="help" role="status">{copy.loading}</p>}
      {error && <div className="space-y-2"><ErrorBox error={error} /><button className="btn btn-sm" type="button" onClick={reload}>{t("retry")}</button></div>}
      {!loading && !error && data && (data.proofs.length === 0 ? <Empty>{copy.empty}</Empty> : (
        <ul className="m-0 list-none space-y-2 p-0">
          {data.proofs.map(({ deadline, document, occurrence }) => (
            <li className="panel panel-tight space-y-1" key={JSON.stringify([deadline.uri, document.uri, document.locator, occurrence])}>
              <a className="font-semibold wrap-anywhere" href={documentHref(document, dossier)}>{document.title}</a>
              <div className="help flex flex-wrap items-baseline gap-2">
                <a className="wrap-anywhere" href={deadlineProofHref(deadline.uri.split("/").pop(), dossier)}>{deadline.title}</a>
                <time dateTime={occurrence}>{dayLabel(occurrence, lang, { year: true })}</time>
                {document.locator && <span>{copy.page} {document.locator.split(":")[1]}</span>}
              </div>
            </li>
          ))}
        </ul>
      ))}
      {!error && documents.length > 0 && (
        <SendOriginals key={documents.map(({ id }) => id).join(",")} documents={documents} heading={copy.send} />
      )}
    </section>
  );
}
