import React, { useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { Busy, Field, useBusy } from "./ui.jsx";

const labels = {
  es: { title: "Archivar desde Atlas", address: "Dirección del archivo", revision: "Revisión (opcional)", submit: "Archivar original" },
  en: { title: "File from Atlas", address: "File address", revision: "Revision (optional)", submit: "File original" },
};

export async function fileFromFamily(uri, revision) {
  return api.call("archive_family_file", { uri: uri.trim(), ...(revision?.trim() && { revision: revision.trim() }) });
}

export function fileDetail(receipt) {
  return `#/documentos/${receipt.result.uri.split("/").pop()}`;
}

export default function FamilyFileIntake() {
  const { lang, changed } = useApp();
  const copy = labels[lang] || labels.es;
  const [uri, setUri] = useState("");
  const [revision, setRevision] = useState("");
  const [busy, run] = useBusy();
  const submit = (event) => {
    event.preventDefault();
    if (!uri.trim()) return;
    run("file", async () => {
      const receipt = await fileFromFamily(uri, revision);
      changed();
      window.location.hash = fileDetail(receipt);
    });
  };
  return (
    <details className="panel panel-tight">
      <summary className="font-semibold">{copy.title}</summary>
      <form className="mt-3 space-y-3" onSubmit={submit}>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={copy.address}><input className="field" value={uri} onChange={(event) => setUri(event.target.value)} required /></Field>
          <Field label={copy.revision}><input className="field" value={revision} onChange={(event) => setRevision(event.target.value)} /></Field>
        </div>
        <Busy className="btn btn-primary" type="submit" busy={busy.file}>{copy.submit}</Busy>
      </form>
    </details>
  );
}
