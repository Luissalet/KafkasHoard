import React, { useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { RefLink } from "./FamilyHistory.jsx";
import { Busy, ErrorBox, Field, useBusy, useLoad } from "./ui.jsx";

const labels = {
  es: { deadline: "Crear plazo", openDeadline: "Abrir plazo creado", dossier: "Guardar cita en un expediente",
    destination: "Expediente de destino", choose: "Elige un expediente", openDossier: "Ver cita guardada", saveHere: "Guardar cita en este expediente",
    loading: "Cargando expedientes…", empty: "Todavía no hay expedientes.", prepare: "Preparar expediente" },
  en: { deadline: "Create deadline", openDeadline: "Open new deadline", dossier: "Save citation to a dossier",
    destination: "Dossier destination", choose: "Choose a dossier", openDossier: "View saved citation", saveHere: "Save citation to this dossier",
    loading: "Loading dossiers…", empty: "There are no dossiers yet.", prepare: "Prepare dossier" },
};

function citationFromHit(hit) {
  return {
    source: { uri: hit.uri, revision: hit.revision || "", locator: hit.locator || null },
    excerpt: hit.snippet || "",
  };
}

export function CitationDeadline({ hit, dossier }) {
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
          setReceipt(await api.call("deadline_from_citation", { title, due, citation: citationFromHit(hit), dossier }));
          changed();
        });
      }}>
        <Field label={t("title")}><input className="field" value={title} onChange={(event) => setTitle(event.target.value)} required /></Field>
        <Field label={t("date")}><input className="field" type="date" value={due} onChange={(event) => setDue(event.target.value)} required /></Field>
        <Busy className="btn btn-sm" type="submit" busy={busy.deadline}>{t("save")}</Busy>
      </form>
      {receipt && <p role="status" className="help">{dossier
        ? <a href={`#/?${new URLSearchParams({ deadline: receipt.details.deadline, expediente: dossier })}`}>{copy.openDeadline}</a>
        : <RefLink reference={receipt.result}>{copy.openDeadline}</RefLink>}</p>}
    </details>
  );
}

export function CitationDossier({ hit, defaultDossier }) {
  const { t, lang, changed } = useApp();
  const copy = labels[lang] || labels.es;
  const [opened, setOpened] = useState(false);
  const [dossier, setDossier] = useState("");
  const [receipt, setReceipt] = useState(null);
  const [busy, run] = useBusy();
  const { data, error, reload } = useLoad(
    () => opened ? api.call("kafka_dossier_status", { detail: "index" }) : Promise.resolve(null),
    [opened],
  );
  const dossiers = data?.dossiers || [];
  const save = (target) => run("dossier", async () => {
    setReceipt(await api.call("kafka_dossier_add_citation", { dossier: target, title: hit.title || "", citation: citationFromHit(hit) }));
    changed();
  });
  const savedLink = receipt && (
    <p role="status" className="help"><a href={`#/documentos?entregas=${encodeURIComponent(receipt.details.dossier)}`}>{copy.openDossier}</a></p>
  );
  if (defaultDossier) return (
    <div className="flex flex-wrap items-center gap-2">
      <Busy className="btn btn-sm" busy={busy.dossier} onClick={() => save(defaultDossier)}>{copy.saveHere}</Busy>
      {savedLink}
    </div>
  );
  return (
    <details className="space-y-2" onToggle={(event) => {
      if (event.currentTarget.open) setOpened(true);
    }}>
      <summary className="cursor-pointer font-medium">{copy.dossier}</summary>
      {!data && !error && <p className="help" role="status">{copy.loading}</p>}
      {error && <><ErrorBox error={error} /><button type="button" className="btn btn-sm" onClick={reload}>{t("retry")}</button></>}
      {!error && data && !dossiers.length && (
        <p className="help">{copy.empty} <a href="#/documentos?entregas=1">{copy.prepare}</a></p>
      )}
      {!error && dossiers.length > 0 && (
        <form className="flex flex-wrap items-end gap-2" onSubmit={(event) => {
          event.preventDefault();
          save(dossier);
        }}>
          <Field label={copy.destination} className="min-w-0 flex-1">
            <select className="field max-w-full" value={dossier} onChange={(event) => setDossier(event.target.value)} required>
              <option value="">{copy.choose}</option>
              {dossiers.map((item) => <option key={item.id} value={item.id}>{item.question}</option>)}
            </select>
          </Field>
          <Busy className="btn btn-sm" type="submit" busy={busy.dossier}>{t("save")}</Busy>
        </form>
      )}
      {savedLink}
    </details>
  );
}
