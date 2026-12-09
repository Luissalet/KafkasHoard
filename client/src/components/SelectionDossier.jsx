import React, { useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { Busy, Field, useBusy } from "./ui.jsx";

export default function SelectionDossier({ documents, onRemove }) {
  const { t, lang, changed } = useApp();
  const [question, setQuestion] = useState("");
  const [busy, run] = useBusy();

  const submit = (event) => {
    event.preventDefault();
    run("create", async () => {
      const result = await api.call("kafka_dossier", { question: question.trim(), doc_ids: documents.map((doc) => doc.id), lang });
      changed();
      window.location.hash = `#/expedientes/${encodeURIComponent(result.id)}`;
    });
  };

  return (
    <form className="panel space-y-3" onSubmit={submit} aria-labelledby="selection-dossier-title">
      <h2 id="selection-dossier-title">{t("dos_new")} <span className="help">{t("dos_sources_n", { n: documents.length })}</span></h2>
      <ul className="m-0 list-none space-y-1 p-0">
        {documents.map((doc) => (
          <li key={doc.id} className="flex items-center justify-between gap-2">
            <span className="min-w-0 wrap-anywhere">{doc.title}</span>
            <button type="button" className="btn btn-sm" aria-label={`${t("remove")} ${doc.title}`} onClick={() => onRemove(doc)}>{t("remove")}</button>
          </li>
        ))}
      </ul>
      <Field label={t("dos_question")}>
        <input className="field" value={question} maxLength={400} onChange={(event) => setQuestion(event.target.value)} />
      </Field>
      <Busy className="btn btn-primary" type="submit" busy={busy.create} disabled={question.trim().length < 3}>{t("dos_create")}</Busy>
    </form>
  );
}
