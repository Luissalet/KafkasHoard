import React, { useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { Busy, ErrorBox, Field } from "./ui.jsx";

export default function TextIntake() {
  const { t, changed } = useApp();
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  const save = async (event) => {
    event.preventDefault();
    if (saving || !text.trim()) return;
    setSaving(true);
    setError(null);
    try {
      const result = await api.call("doc_add_text", { title, text });
      const id = result.duplicate_of || result.documents[0].id;
      changed();
      window.location.hash = `#/documentos/${encodeURIComponent(id)}`;
    } catch (failure) {
      setError(failure);
    } finally {
      setSaving(false);
    }
  };

  return (
    <details className="panel panel-tight">
      <summary className="font-semibold">{t("src_paste")}</summary>
      <form className="mt-3 space-y-3" onSubmit={save}>
        <Field label={t("title")}><input className="field" value={title} onChange={(event) => setTitle(event.target.value)} /></Field>
        <Field label={t("src_paste")}><textarea className="field" rows={5} value={text} onChange={(event) => setText(event.target.value)} required /></Field>
        <ErrorBox error={error} />
        <Busy className="btn btn-primary" type="submit" busy={saving}>{t("save")}</Busy>
      </form>
    </details>
  );
}
