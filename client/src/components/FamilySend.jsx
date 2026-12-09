import React, { useRef, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { RefLink, useReferenceLinks } from "./FamilyHistory.jsx";
import { Busy, ErrorBox, Field, useBusy, useLoad } from "./ui.jsx";

const labels = {
  es: { title: "Enviar pasaje a un cuaderno", target: "Dirección del cuaderno", project: "Dirección del proyecto",
    sphere: "Ámbito", personal: "Personal", work: "Trabajo", page: "Página", excerpt: "Pasaje citado", send: "Enviar",
    failed: "No se pudo completar el envío.", pending: "El destino sigue procesando el envío.", sent: "Pasaje enviado",
    open: "Abrir cuaderno", noText: "Este documento no tiene texto extraído.", loading: "Cargando páginas…" },
  en: { title: "Send passage to a notebook", target: "Notebook address", project: "Project address",
    sphere: "Scope", personal: "Personal", work: "Work", page: "Page", excerpt: "Cited passage", send: "Send",
    failed: "The delivery could not be completed.", pending: "The destination is still processing the delivery.", sent: "Passage sent",
    open: "Open notebook", noText: "This document has no extracted text.", loading: "Loading pages…" },
};

function SendPassage({ doc, initialPage, copy }) {
  const { lang, changed } = useApp();
  const [target, setTarget] = useState("");
  const [project, setProject] = useState("");
  const [sphere, setSphere] = useState("personal");
  const [page, setPage] = useState(Number(initialPage));
  const [excerpt, setExcerpt] = useState(null);
  const [result, setResult] = useState(null);
  const [busy, run] = useBusy();
  const { data, error } = useLoad(() => api.document(doc), [doc]);
  const resultNode = useRef(null);
  useReferenceLinks(resultNode, result, lang);

  const pages = data?.pages?.filter((item) => item.text.trim()) || [];
  const chosen = pages.find((item) => item.page === page) || pages[0];
  const text = excerpt ?? chosen?.text ?? "";
  const submit = (event) => {
    event.preventDefault();
    if (!chosen || !text.trim()) return;
    run("send", async () => {
      setResult(null);
      const response = await api.call("document_send_study_passages", {
        doc, notebook: { uri: target.trim(), revision: "current" }, project: { uri: project.trim(), revision: "current" },
        scope: { sphere }, passages: [{ page: chosen.page, excerpt: text.trim() }],
      });
      setResult(response);
      if (response.status === "done") changed();
    });
  };

  if (error) return <ErrorBox error={error} />;
  if (!data) return <p role="status" className="help">{copy.loading}</p>;
  if (!pages.length) return <p className="help">{copy.noText}</p>;
  return (
    <form className="mt-3 space-y-3" onSubmit={submit}>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label={copy.target}><input className="field" required value={target} onChange={(event) => setTarget(event.target.value)} /></Field>
        <Field label={copy.project}><input className="field" required value={project} onChange={(event) => setProject(event.target.value)} /></Field>
        <Field label={copy.sphere}>
          <select className="field" value={sphere} onChange={(event) => setSphere(event.target.value)}>
            <option value="personal">{copy.personal}</option>
            <option value="work">{copy.work}</option>
          </select>
        </Field>
        <Field label={copy.page}>
          <select className="field" value={chosen.page} onChange={(event) => { setPage(Number(event.target.value)); setExcerpt(null); }}>
            {pages.map((item) => <option key={item.page} value={item.page}>{item.page}</option>)}
          </select>
        </Field>
      </div>
      <Field label={copy.excerpt}>
        <textarea className="field" required rows={4} value={text} onChange={(event) => setExcerpt(event.target.value)} />
      </Field>
      <Busy className="btn btn-primary" type="submit" busy={busy.send}>{copy.send}</Busy>
      {result && (
        <div ref={resultNode} role="status" className="flex flex-wrap gap-2">
          {result.status === "done" ? <><span>{copy.sent}</span><RefLink reference={result.result}>{copy.open}</RefLink></>
            : <span>{result.status === "pending" ? copy.pending : copy.failed}</span>}
        </div>
      )}
    </form>
  );
}

export default function FamilySend({ doc, initialPage }) {
  const { lang } = useApp();
  const copy = labels[lang] || labels.es;
  const [open, setOpen] = useState(false);
  return (
    <details className="panel panel-tight" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="font-semibold">{copy.title}</summary>
      {open && <SendPassage doc={doc} initialPage={initialPage} copy={copy} />}
    </details>
  );
}
