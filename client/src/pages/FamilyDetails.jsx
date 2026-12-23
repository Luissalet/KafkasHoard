import React from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { DeadlineCard } from "../components/cards.jsx";
import { ArrivalNotice, FamilyAddress, ItemError, useArrival } from "../components/FamilyArrival.jsx";
import LetterOffer from "../components/LetterOffer.jsx";
import { Section, useLoad } from "../components/ui.jsx";
import { dayLabel, money } from "../format.js";

export function SeriesBlock({ series, always = false }) {
  const { t, lang } = useApp();
  if (!series || (!always && series.history.length < 2)) return null;
  return (
    <Section id="sec-series" title={t("series_title")} count={series.history.length} actions={!always && series.id && (
      <a href={`#/series/${encodeURIComponent(series.id)}`} className="btn btn-sm">{t("series_open")}</a>
    )}>
      <div className="panel overflow-x-auto p-0">
        <table className="grid">
          <thead><tr><th>{t("period")}</th><th>{t("document")}</th><th className="r">{t("f_amount")}</th><th className="r">{t("change")}</th></tr></thead>
          <tbody>
            {series.history.map((h) => (
              <tr key={h.doc_id}>
                <td className="num whitespace-nowrap">{h.date ? dayLabel(h.date, lang, { weekday: false, year: true }) : "—"}</td>
                <td className="wrap-anywhere"><a href={`#/documentos/${h.doc_id}`}>{h.title}</a></td>
                <td className="r num">{money(h.amount, h.currency, lang)}</td>
                <td className="r num" style={{ color: h.pct > 0 ? "var(--danger)" : h.pct < 0 ? "var(--ok)" : undefined }}>{h.pct === null || h.pct === undefined ? "—" : `${h.pct > 0 ? "+" : ""}${h.pct} %`}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Section>
  );
}

export function SeriesDetail({ param, query }) {
  const { t, version } = useApp();
  const { data, error, reload } = useLoad(() => api.call("price_history", { series: param || "." }), [param, version]);
  const series = data?.series?.[0];
  const arrived = query.has("family") && !!series && !error;
  const target = useArrival(arrived, param);
  if (error) return <ItemError error={error} back="#/documentos" label={t("nav_documents")} retry={reload} />;
  if (!series) return <p role="status">{t("family_loading")}</p>;
  return (
    <div className="space-y-5">
      <a href="#/documentos" className="btn btn-sm">{t("nav_documents")}</a>
      <header ref={target} tabIndex={-1} className="flex flex-wrap items-center gap-3" data-hoard-thing={`hoard://kafka/series/${param}`} data-hoard-title={series.label || t("series_title")} data-hoard-drag="off">
        <h1 className="min-w-0 wrap-anywhere">{series.label || t("series_title")}</h1>
        <FamilyAddress kind="series" id={param} />
      </header>
      <ArrivalNotice active={arrived} title={series.label || t("series_title")} />
      <SeriesBlock series={series} always />
    </div>
  );
}

export function DeadlineDetail({ param, query }) {
  const { t, version } = useApp();
  const { data, error, reload } = useLoad(() => api.call("deadline_get", { deadline: param || "." }), [param, version]);
  const deadline = data?.deadline;
  const arrived = query.has("family") && !!deadline && !error;
  const target = useArrival(arrived, param);
  if (error) return <ItemError error={error} back="#/" label={t("nav_deadlines")} retry={reload} />;
  if (!deadline) return <p role="status">{t("family_loading")}</p>;
  return (
    <div className="space-y-5">
      <a href="#/" className="btn btn-sm">{t("nav_deadlines")}</a>
      <header ref={target} tabIndex={-1} className="flex flex-wrap items-center gap-3" data-hoard-thing={`hoard://kafka/deadline/${param}`} data-hoard-type="deadline" data-hoard-title={deadline.title} data-hoard-drag="off">
        <h1 className="min-w-0 wrap-anywhere">{deadline.title}</h1>
        <FamilyAddress kind="deadline" id={param} />
      </header>
      <ArrivalNotice active={arrived} title={deadline.title} />
      <DeadlineCard d={deadline} onChanged={reload} />
      {deadline.doc_id && <LetterOffer doc={deadline.doc_id} deadline={deadline.id} />}
    </div>
  );
}
