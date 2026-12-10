import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { dayLabel } from "../format.js";
import { DeadlineCard } from "./cards.jsx";
import DeadlineProofs from "./DeadlineProofs.jsx";
import FamilyHistory from "./FamilyHistory.jsx";
import { Empty, ErrorBox, Field, useLoad } from "./ui.jsx";

const labels = {
  es: { title: "Buscar plazos", closed: "Cerrados", loading: "Cargando plazos…", empty: "No se han encontrado plazos." },
  en: { title: "Search deadlines", closed: "Closed", loading: "Loading deadlines…", empty: "No deadlines found." },
};

function Matches({ args }) {
  const { t, lang, version } = useApp();
  const copy = labels[lang] || labels.es;
  const { data, error, loading, reload } = useLoad(() => api.call("deadlines_list", args), [args, version]);
  return (
    <div className="space-y-2">
      {loading && <p className="help" role="status">{copy.loading}</p>}
      {error && <><ErrorBox error={error} /><button type="button" className="btn btn-sm" onClick={reload}>{t("retry")}</button></>}
      {!loading && !error && data?.deadlines.length === 0 && <Empty>{copy.empty}</Empty>}
      {data?.deadlines.map((deadline) => (
        <a key={deadline.id} className="btn flex w-full flex-wrap justify-between gap-2 text-left" href={`#/?deadline=${encodeURIComponent(deadline.id)}`}>
          <span className="min-w-0 wrap-anywhere">{deadline.title}</span><span>{dayLabel(deadline.date, lang, { year: true })}</span>
        </a>
      ))}
    </div>
  );
}

function HistoryDetail({ id, onChanged, focusProofs }) {
  const { t, lang, version } = useApp();
  const { data, error, reload } = useLoad(() => api.call("deadline_get", { deadline: id }), [id, version]);
  if (error) return <><ErrorBox error={error} /><button type="button" className="btn btn-sm" onClick={reload}>{t("retry")}</button></>;
  if (!data) return <p className="help" role="status">{(labels[lang] || labels.es).loading}</p>;
  return (
    <div className="space-y-3">
      <DeadlineCard d={data.deadline} onChanged={onChanged} />
      <DeadlineProofs deadline={data.deadline} focus={focusProofs} />
      <FamilyHistory uri={`hoard://kafka/deadline/${id}`} />
    </div>
  );
}

export default function DeadlineHistory({ selected, onChanged, focusProofs }) {
  const { t, lang } = useApp();
  const copy = labels[lang] || labels.es;
  const [text, setText] = useState("");
  const [filter, setFilter] = useState("all");
  const [args, setArgs] = useState(null);
  const [open, setOpen] = useState(false);
  const detail = useRef(null);
  useEffect(() => {
    if (selected) detail.current?.focus();
  }, [selected]);
  if (selected) return (
    <section ref={detail} tabIndex={-1} className="space-y-2">
      <a className="btn btn-sm" href="#/">{copy.title}</a>
    <HistoryDetail key={selected} id={selected} onChanged={onChanged} focusProofs={focusProofs} />
    </section>
  );
  return (
    <details className="panel panel-tight" open={open} onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="font-semibold">{copy.title}</summary>
      <form className="my-3 flex flex-wrap items-end gap-3" onSubmit={(event) => { event.preventDefault(); setArgs({ text: text.trim(), filter }); }}>
        <Field label={t("search")} className="min-w-44 flex-1">
          <input type="search" className="field" value={text} onChange={(event) => setText(event.target.value)} maxLength={80} />
        </Field>
        <Field label={t("state")} className="min-w-36">
          <select className="field" value={filter} onChange={(event) => setFilter(event.target.value)}>
            <option value="all">{t("all")}</option>
            <option value="open">{t("state_active")}</option>
            <option value="overdue">{t("g_overdue")}</option>
            <option value="upcoming">{t("g_month")}</option>
            <option value="done">{copy.closed}</option>
          </select>
        </Field>
        <button type="submit" className="btn btn-primary">{t("search")}</button>
      </form>
      {args && <Matches args={args} />}
    </details>
  );
}
