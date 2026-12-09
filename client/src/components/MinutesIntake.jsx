import React, { useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import FamilyLinks from "./FamilyLinks.jsx";
import { Busy, ErrorBox, Field, useBusy } from "./ui.jsx";

const labels = {
  es: { title: "Plazos desde un acta", address: "Dirección o identificador del acta", submit: "Importar plazos",
    imported: "Plazos añadidos", skipped: "Acciones sin un plazo nuevo", failed: "No se pudo leer el acta." },
  en: { title: "Deadlines from meeting minutes", address: "Meeting minutes address or ID", submit: "Import deadlines",
    imported: "Deadlines added", skipped: "Actions without a new deadline", failed: "Could not read the meeting minutes." },
};

export default function MinutesIntake({ onImported }) {
  const { lang } = useApp();
  const copy = labels[lang] || labels.es;
  const [reference, setReference] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [busy, run] = useBusy();

  const submit = (event) => {
    event.preventDefault();
    const value = reference.trim();
    if (!value) return;
    run("import", async () => {
      setResult(null);
      setError(null);
      try {
        const address = value.match(/^hoard:\/\/funes\/minutes\/([^/?#]+)/i);
        const id = address ? decodeURIComponent(address[1]) : value;
        const response = await api.call("deadlines_from_minutes", { minutes_id: id });
        if (!response.ok) throw new Error(copy.failed);
        setResult(response);
        await onImported();
      } catch {
        setError(new Error(copy.failed));
      }
    });
  };

  return (
    <details className="panel panel-tight">
      <summary className="font-semibold">{copy.title}</summary>
      <form className="mt-3 space-y-3" onSubmit={submit}>
        <Field label={copy.address}>
          <input className="field" value={reference} onChange={(event) => setReference(event.target.value)} required />
        </Field>
        <Busy className="btn btn-primary" type="submit" busy={busy.import}>{copy.submit}</Busy>
      </form>
      <ErrorBox error={error} />
      {result && (
        <div className="mt-3 space-y-2" role="status">
          <p>{copy.imported} · {result.added.length}. {copy.skipped} · {result.skipped.length}.</p>
          {result.added.length > 0 && <ul className="list-disc pl-5">{result.added.map((deadline) => <li key={deadline.deadline_id}>{deadline.title}</li>)}</ul>}
          <FamilyLinks key={result.minutes.id} lang={lang}>{`hoard://funes/minutes/${encodeURIComponent(result.minutes.id)}`}</FamilyLinks>
        </div>
      )}
    </details>
  );
}
