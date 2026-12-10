import React, { useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { Busy, Field, useBusy, useLoad } from "./ui.jsx";

export default function SelectionDossier({ documents, onRemove }) {
  const { t, lang, changed } = useApp();
  const [target, setTarget] = useState("");
  const [question, setQuestion] = useState("");
  const [busy, run] = useBusy();
  const { data } = useLoad(() => api.call("kafka_dossier_status", { detail: "index" }), []);
  const existing = data?.dossiers || [];
  const destination = lang === "en" ? "Dossier destination" : "Expediente de destino";
  const addSources = lang === "en" ? "Add sources" : "Añadir fuentes";

  const submit = (event) => {
    event.preventDefault();
    run("create", async () => {
      const doc_ids = documents.map((doc) => doc.id);
      const result = target
        ? await api.call("kafka_dossier_add_sources", { dossier: target, doc_ids })
        : await api.call("kafka_dossier", { question: question.trim(), doc_ids, lang });
      changed();
      window.location.hash = `#/expedientes/${encodeURIComponent(result.id)}`;
    });
  };

  return (
    <form className="panel space-y-3" onSubmit={submit} aria-labelledby="selection-dossier-title">
      <h2 id="selection-dossier-title">{target ? addSources : t("dos_new")} <span className="help">{t("dos_sources_n", { n: documents.length })}</span></h2>
      <ul className="m-0 list-none space-y-1 p-0">
        {documents.map((doc) => (
          <li key={doc.id} className="flex items-center justify-between gap-2">
            <span className="min-w-0 wrap-anywhere">{doc.title}</span>
            <button type="button" className="btn btn-sm" aria-label={`${t("remove")} ${doc.title}`} onClick={() => onRemove(doc)}>{t("remove")}</button>
          </li>
        ))}
      </ul>
      {existing.length > 0 && <Field label={destination}>
        <select className="field" aria-label={destination} value={target} onChange={(event) => setTarget(event.target.value)}>
          <option value="">{t("dos_new")}</option>
          {existing.map((item) => <option key={item.id} value={item.id}>{item.question}</option>)}
        </select>
      </Field>}
      {!target && <Field label={t("dos_question")}>
        <input className="field" value={question} maxLength={400} onChange={(event) => setQuestion(event.target.value)} />
      </Field>}
      <Busy className="btn btn-primary" type="submit" busy={busy.create} disabled={!target && question.trim().length < 3}>
        {target ? addSources : t("dos_create")}
      </Busy>
    </form>
  );
}
