import React, { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { dayLabel } from "../format.js";
import { DeadlineCard } from "./cards.jsx";
import DeadlineProofs from "./DeadlineProofs.jsx";
import FamilyHistory from "./FamilyHistory.jsx";
import SearchPresets from "./SearchPresets.jsx";
import { Empty, ErrorBox, Field, useLoad } from "./ui.jsx";

const labels = {
  es: { title: "Buscar plazos", closed: "Cerrados", loading: "Cargando plazos…", empty: "No se han encontrado plazos.",
    returnSearch: "Volver a la búsqueda de plazos" },
  en: { title: "Search deadlines", closed: "Closed", loading: "Loading deadlines…", empty: "No deadlines found.",
    returnSearch: "Back to deadline search" },
};

function deadlineSearchHref({ text, filter }, deadline = "") {
  const query = new URLSearchParams({ buscarPlazos: "1" });
  if (text) query.set("qPlazos", text);
  if (filter && filter !== "all") query.set("estadoPlazos", filter);
  if (deadline) query.set("deadline", deadline);
  return `#/?${query}`;
}

function Matches({ args, repeat }) {
  const { t, lang, version } = useApp();
  const copy = labels[lang] || labels.es;
  const { data, error, loading, reload } = useLoad(() => api.call("deadlines_list", args), [args, version, repeat]);
  return (
    <div className="space-y-2">
      {loading && <p className="help" role="status">{copy.loading}</p>}
      {error && <><ErrorBox error={error} /><button type="button" className="btn btn-sm" onClick={reload}>{t("retry")}</button></>}
      {!loading && !error && data?.deadlines.length === 0 && <Empty>{copy.empty}</Empty>}
      {data?.deadlines.map((deadline) => (
        <a key={deadline.id} className="btn flex w-full flex-wrap justify-between gap-2 text-left" href={deadlineSearchHref(args, deadline.id)}>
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

export default function DeadlineHistory({ selected, onChanged, focusProofs, query }) {
  const { t, lang } = useApp();
  const copy = labels[lang] || labels.es;
  const searching = query?.has("buscarPlazos");
  const searchedText = query?.get("qPlazos") || "";
  const searchedFilter = query?.get("estadoPlazos") || "all";
  const args = useMemo(() => searching ? { text: searchedText, filter: searchedFilter } : null,
    [searching, searchedText, searchedFilter]);
  const [text, setText] = useState(searchedText);
  const [filter, setFilter] = useState(searchedFilter);
  const [open, setOpen] = useState(Boolean(searching));
  const [repeat, setRepeat] = useState(0);
  const detail = useRef(null);
  useEffect(() => {
    setText(searchedText);
    setFilter(searchedFilter);
    if (searching) setOpen(true);
  }, [searchedText, searchedFilter, searching]);
  useEffect(() => {
    if (selected) detail.current?.focus();
  }, [selected]);
  if (selected) return (
    <section ref={detail} tabIndex={-1} className="space-y-2">
      <a className="btn btn-sm" href={args ? deadlineSearchHref(args) : "#/"}>{args ? copy.returnSearch : copy.title}</a>
    <HistoryDetail key={selected} id={selected} onChanged={onChanged} focusProofs={focusProofs} />
    </section>
  );
  return (
    <details className="panel panel-tight" open={open} onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="font-semibold">{copy.title}</summary>
      <form className="my-3 flex flex-wrap items-end gap-3" onSubmit={(event) => {
        event.preventDefault();
        const href = deadlineSearchHref({ text: text.trim(), filter });
        if (window.location.hash === href) setRepeat((previous) => previous + 1);
        else window.location.hash = href;
      }}>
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
      <SearchPresets area="deadlines" parameters={args || {}} canSave={Boolean(args)} href={deadlineSearchHref} />
      {args && <Matches args={args} repeat={repeat} />}
    </details>
  );
}
