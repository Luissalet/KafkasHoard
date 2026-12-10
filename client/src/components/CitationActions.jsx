import React, { useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { RefLink } from "./FamilyHistory.jsx";
import { Busy, Field, useBusy } from "./ui.jsx";

const labels = {
  es: { deadline: "Crear plazo", openDeadline: "Abrir plazo creado" },
  en: { deadline: "Create deadline", openDeadline: "Open new deadline" },
};

function citationFromHit(hit) {
  return {
    source: { uri: hit.uri, revision: hit.revision || "", locator: hit.locator || null },
    excerpt: hit.snippet || "",
  };
}

export function CitationDeadline({ hit }) {
  const { t, lang, changed } = useApp();
  const copy = labels[lang] || labels.es;
  const [title, setTitle] = useState(hit.title || "");
  const [due, setDue] = useState("");
  const [receipt, setReceipt] = useState(null);
  const [busy, run] = useBusy();
  return (
    <details className="space-y-2">
      <summary className="cursor-pointer font-medium">{copy.deadline}</summary>
      <form className="grid gap-2 sm:grid-cols-[minmax(0,1fr)_auto_auto] sm:items-end" onSubmit={(event) => {
        event.preventDefault();
        run("deadline", async () => {
          setReceipt(await api.call("deadline_from_citation", { title, due, citation: citationFromHit(hit) }));
          changed();
        });
      }}>
        <Field label={t("title")}><input className="field" value={title} onChange={(event) => setTitle(event.target.value)} required /></Field>
        <Field label={t("date")}><input className="field" type="date" value={due} onChange={(event) => setDue(event.target.value)} required /></Field>
        <Busy className="btn btn-sm" type="submit" busy={busy.deadline}>{t("save")}</Busy>
      </form>
      {receipt && <p role="status" className="help"><RefLink reference={receipt.result}>{copy.openDeadline}</RefLink></p>}
    </details>
  );
}
