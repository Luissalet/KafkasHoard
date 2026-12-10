import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { dayLabel } from "../format.js";
import { Busy, DaysChip, Empty, ErrorBox, Field, useBusy, useLoad } from "./ui.jsx";

const labels = {
  es: { title: "Plazos del expediente", closed: "Incluir cerrados", loading: "Cargando plazos…",
    empty: "El expediente no tiene plazos abiertos.", emptyAll: "El expediente todavía no tiene plazos.",
    add: "Crear plazo en el expediente", calendar: "Descargar calendario" },
  en: { title: "Dossier deadlines", closed: "Include closed deadlines", loading: "Loading deadlines…",
    empty: "The dossier has no open deadlines.", emptyAll: "The dossier has no deadlines yet.",
    add: "Create a dossier deadline", calendar: "Download calendar" },
};

function sourceHref(document, page) {
  return `#/documentos/${encodeURIComponent(document.id)}${page ? `?p=${page}` : ""}`;
}

function AddDossierDeadline({ dossier, label }) {
  const { t, notify, changed } = useApp();
  const [title, setTitle] = useState("");
  const [due, setDue] = useState("");
  const [busy, run] = useBusy();
  return (
    <details className="panel panel-tight">
      <summary className="cursor-pointer font-semibold">{label}</summary>
      <form className="mt-2 grid gap-2 sm:grid-cols-[minmax(0,1fr)_auto_auto] sm:items-end" onSubmit={(event) => {
        event.preventDefault();
        const details = event.currentTarget.closest("details");
        run("add", async () => {
          await api.call("kafka_dossier_add_deadline", { dossier, title, due });
          setTitle("");
          setDue("");
          if (details) details.open = false;
          notify(t("deadline_added"));
          changed();
        });
      }}>
        <Field label={t("title")}><input className="field" value={title} onChange={(event) => setTitle(event.target.value)} required /></Field>
        <Field label={t("date")}><input className="field" type="date" value={due} onChange={(event) => setDue(event.target.value)} required /></Field>
        <Busy className="btn btn-sm" type="submit" busy={busy.add}>{t("save")}</Busy>
      </form>
    </details>
  );
}

export default function DossierDeadlines({ dossier, focus }) {
  const { t, lang, version } = useApp();
  const copy = labels[lang] || labels.es;
  const [includeClosed, setIncludeClosed] = useState(false);
  const root = useRef(null);
  const { data, error, loading, reload } = useLoad(
    () => api.call("kafka_dossier_deadlines", { dossier, include_closed: includeClosed }),
    [dossier, includeClosed, version],
  );
  useEffect(() => {
    if (focus) root.current?.focus();
  }, [focus]);
  return (
    <section className="space-y-2" aria-label={copy.title} ref={root} tabIndex={-1}>
      <header className="flex flex-wrap items-baseline justify-between gap-2">
        <h2>{copy.title}</h2>
        <label className="flex min-h-11 items-center gap-2">
          <input type="checkbox" checked={includeClosed} onChange={(event) => setIncludeClosed(event.target.checked)} />
          {copy.closed}
        </label>
      </header>
      <AddDossierDeadline dossier={dossier} label={copy.add} />
      {!loading && !error && data?.deadlines.some(({ state }) => state === "open") && (
        <a className="btn btn-sm" href={`/api/dossiers/${encodeURIComponent(dossier)}/calendar.ics`}>{copy.calendar}</a>
      )}
      {loading && <p className="help" role="status">{copy.loading}</p>}
      {error && <div className="space-y-2"><ErrorBox error={error} /><button className="btn btn-sm" type="button" onClick={reload}>{t("retry")}</button></div>}
      {!loading && !error && data && (data.deadlines.length === 0
        ? <Empty>{includeClosed ? copy.emptyAll : copy.empty}</Empty>
        : <ul className="m-0 list-none space-y-2 p-0">
          {data.deadlines.map((deadline) => (
            <li className="panel panel-tight space-y-2" key={deadline.id}>
              <div className="flex flex-wrap items-baseline gap-2">
                <a className="min-w-0 flex-1 font-semibold wrap-anywhere" href={`#/?${new URLSearchParams({ deadline: deadline.id, expediente: dossier })}`}>{deadline.title}</a>
                <DaysChip deadline={deadline} />
              </div>
              <div className="help flex flex-wrap items-baseline gap-2">
                <time dateTime={deadline.date}>{dayLabel(deadline.date, lang, { year: true })}</time>
                {deadline.document && <a className="min-w-0 wrap-anywhere" href={sourceHref(deadline.document, deadline.page)}>{deadline.document.title}{deadline.page ? ` · ${deadline.page}` : ""}</a>}
              </div>
            </li>
          ))}
        </ul>)}
    </section>
  );
}
