import React, { useRef, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { RefLink, useReferenceLinks } from "./FamilyHistory.jsx";
import ProjectPicker from "./ProjectPicker.jsx";
import { Busy, useBusy } from "./ui.jsx";

const labels = {
  es: { originals: "Enviar originales a un proyecto", send: "Enviar originales",
    sent: "Archivo guardado", open: "Abrir archivo", no_original: "El documento no tiene un original disponible.",
    missing: "El documento ya no está en el archivo.", failed: "Envío pendiente. Puedes reintentarlo.",
    memory: "Publicar selección en la memoria", publish: "Publicar selección", indexed: "Documento publicado",
    find: "Buscar en la memoria", memoryFailed: "Publicación pendiente. Puedes reintentarla." },
  en: { originals: "Send originals to a project", send: "Send originals",
    sent: "File saved", open: "Open file", no_original: "The document has no available original.",
    missing: "The document is no longer in the archive.", failed: "Upload incomplete. You can retry it.",
    memory: "Publish selection to memory", publish: "Publish selection", indexed: "Document published",
    find: "Find in memory", memoryFailed: "Publication incomplete. You can retry it." },
};

function BatchResults({ items, documents, summarize }) {
  const { lang } = useApp();
  const root = useRef(null);
  useReferenceLinks(root, items, lang);
  if (!items.length) return null;
  return (
    <ul className="m-0 list-none space-y-2 p-0" ref={root} aria-live="polite">
      {items.map((item) => (
        <li key={item.doc_id} className="min-w-0 wrap-anywhere">
          <strong>{documents.find(({ id }) => id === item.doc_id)?.title || item.doc_id}</strong>
          <p className="h-sub">{summarize(item)}</p>
        </li>
      ))}
    </ul>
  );
}

function useSelectionAction(documents, tool) {
  const { changed } = useApp();
  const [items, setItems] = useState([]);
  const [busy, run] = useBusy();
  const retry = items.filter(({ status }) => status === "failed").map(({ doc_id }) => doc_id);
  const start = (args = {}) => run("batch", async () => {
    const { items: returned } = await api.call(tool, { doc_ids: retry.length ? retry : documents.map(({ id }) => id), ...args });
    setItems((previous) => {
      const byId = new Map([...previous, ...returned].map((item) => [item.doc_id, item]));
      return documents.map(({ id }) => byId.get(id)).filter(Boolean);
    });
    if (returned.some(({ status }) => status === "done")) changed();
  });
  return { items, reset: () => setItems([]), busy: busy.batch, retrying: retry.length > 0, start };
}

export function SendOriginals({ documents, heading, plain }) {
  const { t, lang } = useApp();
  const copy = labels[lang] || labels.es;
  const [project, setProject] = useState("");
  const [opened, setOpened] = useState(!!plain);
  const { items, reset, busy, retrying, start } = useSelectionAction(documents, "document_send_originals");
  const send = (event) => {
    event.preventDefault();
    start({ project: { uri: project.trim(), revision: "current" } });
  };
  const body = (
    <>
      <form onSubmit={send}>
        <ProjectPicker opened={opened} value={project} onChange={(value) => { setProject(value); reset(); }} disabled={busy} />
        <div className="h-pie"><Busy className={plain ? "h-btn h-btn-1" : "h-btn"} type="submit" busy={busy}>{retrying ? t("retry") : copy.send}</Busy></div>
      </form>
      <BatchResults items={items} documents={documents} summarize={(item) =>
        item.status === "done" ? <>{copy.sent}, <RefLink reference={item.result}>{copy.open}</RefLink></> : copy[item.status]} />
    </>
  );
  if (plain) return body;
  return (
    <details className="k-bloque k-junto" onToggle={(event) => { if (event.currentTarget.open) setOpened(true); }}>
      <summary className="font-semibold">{heading || copy.originals}</summary>
      {body}
    </details>
  );
}
