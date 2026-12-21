import React, { useRef, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { RefLink, useReferenceLinks } from "./FamilyHistory.jsx";
import ProjectPicker from "./ProjectPicker.jsx";
import { Busy, ErrorBox, Field, useBusy, useLoad } from "./ui.jsx";

const labels = {
  es: { title: "Enviar a otra aplicación", study: "A un cuaderno", target: "Dirección del cuaderno",
    application: "A una candidatura", applicationTarget: "Dirección de la candidatura", purpose: "Uso del documento",
    attached: "Documento adjuntado", openApplication: "Abrir candidatura",
    add: "Añadir pasaje", selected: "Pasajes seleccionados", sentPassages: "Pasajes enviados",
    sphere: "Ámbito", personal: "Personal", work: "Trabajo", page: "Página", excerpt: "Pasaje citado", send: "Enviar",
    failed: "No se pudo completar el envío.", pending: "El destino sigue procesando el envío.",
    open: "Abrir cuaderno", noText: "Este documento no tiene texto extraído.", loading: "Cargando páginas…" },
  en: { title: "Send to another app", study: "To a notebook", target: "Notebook address",
    application: "To an application", applicationTarget: "Job application address", purpose: "Purpose of the document",
    attached: "Document attached", openApplication: "Open job application",
    add: "Add passage", selected: "Selected passages", sentPassages: "Passages sent",
    sphere: "Scope", personal: "Personal", work: "Work", page: "Page", excerpt: "Cited passage", send: "Send",
    failed: "The delivery could not be completed.", pending: "The destination is still processing the delivery.",
    open: "Open notebook", noText: "This document has no extracted text.", loading: "Loading pages…" },
};

function SendDocument({ doc, initialPage, copy, study, project, setProject }) {
  const { t, lang, changed } = useApp();
  const [target, setTarget] = useState("");
  const [sphere, setSphere] = useState("personal");
  const [page, setPage] = useState(Number(initialPage));
  const [excerpt, setExcerpt] = useState(null);
  const [purpose, setPurpose] = useState("");
  const [picked, setPicked] = useState([]);
  const [result, setResult] = useState(null);
  const [busy, run] = useBusy();
  const { data, error } = useLoad(() => study ? api.document(doc) : Promise.resolve(null), [doc, study]);
  const resultNode = useRef(null);
  useReferenceLinks(resultNode, result, lang);

  const pages = data?.pages?.filter((item) => item.text.trim()) || [];
  const chosen = pages.find((item) => item.page === page) || pages[0];
  const text = excerpt ?? chosen?.text ?? "";
  const current = chosen && text.trim() ? { page: chosen.page, excerpt: text.trim() } : null;
  const passages = picked.length ? picked : (current ? [current] : []);
  const addPassage = () => {
    if (current && !picked.some((item) => item.page === current.page && item.excerpt === current.excerpt)) {
      setPicked([...picked, current]);
    }
  };
  const submit = (event) => {
    event.preventDefault();
    if (study && !passages.length) return;
    run("send", async () => {
      setResult(null);
      const targetRef = { uri: target.trim(), revision: "current" };
      const context = { doc, project: { uri: project.trim(), revision: "current" }, scope: { sphere } };
      const response = study
        ? await api.call("document_send_study_passages", { ...context, notebook: targetRef, passages })
        : await api.call("document_attach_to_application", { ...context, application: targetRef, purpose: purpose.trim() });
      setResult(response);
      if (response.status === "done") changed();
    });
  };

  if (error) return <ErrorBox error={error} />;
  if (study && !data) return <p role="status" className="h-sub">{copy.loading}</p>;
  if (study && !pages.length) return <p className="h-sub">{copy.noText}</p>;
  return (
    <form className="mt-3 space-y-3" onSubmit={submit}>
      <div className="k-campos">
        <Field label={study ? copy.target : copy.applicationTarget}>
          <input className="h-campo" required value={target} onChange={(event) => setTarget(event.target.value)} />
        </Field>
        <ProjectPicker opened value={project} onChange={setProject} disabled={busy.send} />
        <Field label={copy.sphere}>
          <select className="h-sel" value={sphere} onChange={(event) => setSphere(event.target.value)}>
            <option value="personal">{copy.personal}</option>
            <option value="work">{copy.work}</option>
          </select>
        </Field>
        {study && <Field label={copy.page}>
          <select className="h-sel" value={chosen.page} onChange={(event) => { setPage(Number(event.target.value)); setExcerpt(null); }}>
            {pages.map((item) => <option key={item.page} value={item.page}>{item.page}</option>)}
          </select>
        </Field>}
      </div>
      {study
        ? <Field label={copy.excerpt}><textarea className="h-campo" required={!picked.length} rows={4} value={text} onChange={(event) => setExcerpt(event.target.value)} /></Field>
        : <Field label={copy.purpose}><input className="h-campo" required value={purpose} onChange={(event) => setPurpose(event.target.value)} /></Field>}
      {study && <button className="h-btn" type="button" onClick={addPassage}>{copy.add}</button>}
      {study && picked.length > 0 && (
        <ol className="space-y-2 pl-5" aria-label={copy.selected}>
          {picked.map((item, index) => (
            <li key={index}>
              <div className="flex items-start gap-2">
                <span className="min-w-0 flex-1 wrap-anywhere">
                  <span className="h-sub">{copy.page} {item.page}</span>, {item.excerpt.slice(0, 100)}{item.excerpt.length > 100 && "…"}
                </span>
                <button className="h-btn" type="button" onClick={() => setPicked(picked.filter((_, position) => position !== index))}>
                  {t("remove")}
                </button>
              </div>
            </li>
          ))}
        </ol>
      )}
      <Busy className="h-btn h-btn-1" type="submit" busy={busy.send}>{copy.send}{study && picked.length > 0 ? ` (${picked.length})` : ""}</Busy>
      {result && (
        <div ref={resultNode} role="status" className="flex flex-wrap gap-2">
          {result.status === "done" ? <>
            <span>{study ? copy.sentPassages : copy.attached}</span>
            <RefLink reference={result.result}>{study ? copy.open : copy.openApplication}</RefLink>
          </>
            : <span>{result.status === "pending" ? copy.pending : copy.failed}</span>}
        </div>
      )}
    </form>
  );
}

export default function FamilySend({ doc, initialPage, plain }) {
  const { lang } = useApp();
  const copy = labels[lang] || labels.es;
  const [opened, setOpened] = useState(!!plain);
  const [study, setStudy] = useState(true);
  const [project, setProject] = useState("");
  const body = opened && <>
    <div className="h-seg" role="group" aria-label={copy.title}>
      <button type="button" aria-pressed={study} onClick={() => setStudy(true)}>{copy.study}</button>
      <button type="button" aria-pressed={!study} onClick={() => setStudy(false)}>{copy.application}</button>
    </div>
    <SendDocument key={String(study)} doc={doc} initialPage={initialPage} copy={copy} study={study} project={project} setProject={setProject} />
  </>;
  if (plain) return body;
  return (
    <details className="k-parte" onToggle={(event) => { if (event.currentTarget.open) setOpened(true); }}>
      <summary className="mb-2">{copy.title}</summary>
      {body}
    </details>
  );
}
