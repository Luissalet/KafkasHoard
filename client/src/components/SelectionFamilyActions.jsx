import React, { useRef, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { RefLink, useReferenceLinks } from "./FamilyHistory.jsx";
import { Busy, Field, useBusy } from "./ui.jsx";

const labels = {
  es: { originals: "Enviar originales a un proyecto", project: "Dirección del proyecto", send: "Enviar originales",
    sent: "Archivo guardado", open: "Abrir archivo", no_original: "El documento no tiene un original disponible.",
    missing: "El documento ya no está en el archivo.", failed: "Envío pendiente. Puedes reintentarlo." },
  en: { originals: "Send originals to a project", project: "Project address", send: "Send originals",
    sent: "File saved", open: "Open file", no_original: "The document has no available original.",
    missing: "The document is no longer in the archive.", failed: "Upload incomplete. You can retry it." },
};

function OriginalResults({ items, documents, copy, lang }) {
  const root = useRef(null);
  useReferenceLinks(root, items, lang);
  if (!items.length) return null;
  return (
    <ul className="m-0 list-none space-y-2 p-0" ref={root} aria-live="polite">
      {items.map((item) => (
        <li key={item.doc_id} className="min-w-0 wrap-anywhere">
          <strong>{documents.find(({ id }) => id === item.doc_id)?.title || item.doc_id}</strong>
          <p className="help">{item.status === "done" ? <>{copy.sent} · <RefLink reference={item.result}>{copy.open}</RefLink></> : copy[item.status]}</p>
        </li>
      ))}
    </ul>
  );
}

export default function SelectionFamilyActions({ documents }) {
  const { t, lang, changed } = useApp();
  const copy = labels[lang] || labels.es;
  const [project, setProject] = useState("");
  const [items, setItems] = useState([]);
  const [busy, run] = useBusy();
  const retry = items.filter(({ status }) => status === "failed").map(({ doc_id }) => doc_id);
  const send = (event) => {
    event.preventDefault();
    run("send", async () => {
      const { items: returned } = await api.call("document_send_originals", {
        doc_ids: retry.length ? retry : documents.map(({ id }) => id),
        project: { uri: project.trim(), revision: "current" },
      });
      setItems((previous) => {
        const byId = new Map([...previous, ...returned].map((item) => [item.doc_id, item]));
        return documents.map(({ id }) => byId.get(id)).filter(Boolean);
      });
      if (returned.some(({ status }) => status === "done")) changed();
    });
  };
  return (
    <details className="panel panel-tight space-y-2">
      <summary className="cursor-pointer font-semibold">{copy.originals}</summary>
      <form className="space-y-2" onSubmit={send}>
        <Field label={copy.project}>
          <input className="field" value={project} onChange={(event) => { setProject(event.target.value); setItems([]); }} required />
        </Field>
        <Busy className="btn btn-sm" type="submit" busy={busy.send}>{retry.length ? t("retry") : copy.send}</Busy>
      </form>
      <OriginalResults items={items} documents={documents} copy={copy} lang={lang} />
    </details>
  );
}
