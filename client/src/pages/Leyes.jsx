import React, { useEffect, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { dayLabel } from "../format.js";
import Frame, { SideGroup, SideRow } from "../components/Frame.jsx";
import { Busy, Chip, ErrorBox, Switch, useBusy, useLoad } from "../components/ui.jsx";

// Spanish law kept on this computer: find a norm, read an article as it was in force on a date, its history, and the cited
// articles of open papers that changed. Every read is the same tool the assistant uses (kafka_law_*).
const params = (query) => (query instanceof URLSearchParams ? query : new URLSearchParams(typeof query === "string" ? query : ""));
const today = () => new Date().toISOString().slice(0, 10);

function ArticleText({ text }) {
  return <p style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere", maxWidth: "76ch", lineHeight: "21px" }}>{text}</p>;
}

function Status({ status, reload }) {
  const { t, lang, notify, changed } = useApp();
  const [busy, run] = useBusy();
  const sync = () => run("s", async () => {
    const r = await api.call("kafka_law_sync", {});
    notify(t("law_synced", { n: r.norms ?? r.status?.norms ?? 0 }));
    reload();
    changed();
  });
  const auto = (on) => run("a", async () => { await api.call("settings_set", { values: { "law.auto_sync": on ? "1" : "0" } }); reload(); });
  if (!status) return null;
  if (!status.available) return (
    <div className="h-vacio"><b>{t("law_missing")}</b><Busy className="h-btn h-btn-1" busy={busy.s} onClick={sync}>{t(busy.s ? "law_downloading" : "law_download")}</Busy></div>
  );
  return (
    <SideGroup title={t("law_copy")}>
      <p className="px-2 k-t3">{t("law_status", { n: status.norms, date: status.newest_reform ? dayLabel(status.newest_reform, lang, { weekday: false, year: true }) : "" })}</p>
      <SideRow onClick={sync} icon="girar">{t(busy.s ? "law_downloading" : "law_sync")}</SideRow>
      <label className="h-fila"><span className="h-crece">{t("law_auto")}</span><Switch checked={status.auto_sync} onChange={auto} label={t("law_auto")} /></label>
    </SideGroup>
  );
}

function Reader({ norm, initialArticle, initialDate }) {
  const { t, lang } = useApp();
  const [busy, run] = useBusy();
  const [article, setArticle] = useState(initialArticle || "");
  const [date, setDate] = useState(initialDate || today());
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState(null);
  const [error, setError] = useState(null);
  const read = (art = article) => run("r", async () => {
    setError(null); setHistory(null);
    try { setResult(await api.call("kafka_law_article", { norm: norm.id, article: art, date })); }
    catch (e) { setError(e); setResult(null); }
  });
  const loadHistory = () => run("h", async () => {
    setError(null);
    try { setHistory(await api.call("kafka_law_history", { norm: norm.id, article })); }
    catch (e) { setError(e); }
  });
  useEffect(() => { read(initialArticle || ""); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [norm.id]);
  const open = (key) => { setArticle(key); read(key); };
  const since = (v) => t("law_in_force_since", { date: dayLabel(v, lang, { weekday: false, year: true }) });
  return (
    <div className="k-hoja">
      <header><h1 className="wrap-anywhere">{norm.title}</h1>
        <p className="k-t3">{norm.id}, {t("law_versions", { n: norm.versions })}, <a href={norm.url} target="_blank" rel="noreferrer">{t("law_open_boe")}</a></p></header>
      <form className="k-fila-c" onSubmit={(e) => { e.preventDefault(); read(); }}>
        <input className="h-campo" style={{ width: 150 }} value={article} maxLength={80} aria-label={t("law_article")} placeholder={t("law_article_ph")} onChange={(e) => setArticle(e.target.value)} />
        <input className="h-campo" style={{ width: 150 }} type="date" value={date} aria-label={t("law_date")} onChange={(e) => setDate(e.target.value)} />
        <Busy type="submit" className="h-btn" busy={busy.r}>{t("law_read")}</Busy>
        <Busy className="h-btn h-btn-0" busy={busy.h} disabled={!article.trim()} onClick={loadHistory}>{t("law_history")}</Busy>
      </form>
      <ErrorBox error={error} />
      {result && result.articles && (
        <div>
          <p className="k-t3 px-2 pb-1">{since(result.version.effective)}</p>
          {result.articles.map((x) => <button key={x.key} type="button" className="h-fila" onClick={() => open(x.key)}><span className="h-crece">{x.heading}</span></button>)}
        </div>
      )}
      {result && result.text !== undefined && (
        <article className="space-y-2" aria-label={result.heading}>
          <h2>{result.heading}</h2>
          <p className="k-fila-c k-t3"><span>{since(result.version.effective)}</span>
            {result.version.reform && <a href={result.version.reform_url} target="_blank" rel="noreferrer">{t("law_reform", { id: result.version.reform })}</a>}
            {result.changed_since && <Chip className="h-ins-on">{result.changed_since.repealed ? t("law_repealed") : t("law_changed_since", { date: dayLabel(result.changed_since.effective, lang, { weekday: false, year: true }) })}</Chip>}
            {result.before_first_version && <Chip className="h-ins-on">{t("law_before_first")}</Chip>}</p>
          <ArticleText text={result.text} />
          <button type="button" className="h-btn h-btn-0 h-btn-s" onClick={() => { setArticle(""); read(""); }}>{t("law_articles")}</button>
        </article>
      )}
      {history && history.versions.map((v) => (
        <article key={v.commit} className="k-parte space-y-2">
          <p className="k-fila-c k-t3"><span>{since(v.effective)}</span>
            {v.reform && <a href={v.reform_url} target="_blank" rel="noreferrer">{t("law_reform", { id: v.reform })}</a>}
            {!v.present && <Chip className="h-ins-x">{t("law_repealed")}</Chip>}</p>
          {v.present && <ArticleText text={v.text} />}
        </article>
      ))}
      <p className="k-t3" style={{ maxWidth: "76ch" }}>{t("law_disclaimer")}</p>
    </div>
  );
}

export default function Leyes({ query }) {
  const { t, version } = useApp();
  const q = params(query);
  const [busy, run] = useBusy();
  const status = useLoad(() => api.call("kafka_law_status", {}), [version]);
  const changes = useLoad(() => api.call("kafka_law_changes", {}), [version]);
  const [text, setText] = useState(q.get("norm") || "");
  const [hits, setHits] = useState(null);
  const [norm, setNorm] = useState(null);
  const search = (value = text) => run("f", async () => {
    if (!value.trim()) return;
    const r = await api.call("kafka_law_find", { query: value });
    setHits(r.norms);
    setNorm(r.norms[0] || null);
  });
  const ready = !!status.data?.available;
  useEffect(() => { if (q.get("norm") && ready) { setText(q.get("norm")); search(q.get("norm")); } /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [ready, q.get("norm")]);
  const changed = changes.data?.changed || [];
  const side = ready && (
    <>
      {hits && <SideGroup title={t("law_results")}>{hits.map((n) => <SideRow key={n.id} onClick={() => setNorm(n)} here={norm?.id === n.id} title={n.title}>{n.title}</SideRow>)}{!hits.length && <p className="px-2 k-t3">{t("law_none")}</p>}</SideGroup>}
      {changed.length > 0 && <SideGroup title={t("law_changes")}>{changed.map((c) => <SideRow key={c.id} href={`#/documentos/${c.doc_id}`} title={c.title}>{`${c.label}, ${c.title}`}</SideRow>)}</SideGroup>}
      <Status status={status.data} reload={status.reload} />
    </>
  );
  return (
    <Frame title={t("nav_law")} side={side} status={ready ? t("law_status_short", { n: status.data.norms }) : ""} tools={ready && (
      <form className="contents" role="search" onSubmit={(e) => { e.preventDefault(); search(); }}>
        <input className="h-campo" style={{ maxWidth: 420 }} type="search" value={text} maxLength={200} aria-label={t("law_query")} placeholder={t("law_query_ph")} onChange={(e) => setText(e.target.value)} />
        <Busy type="submit" className="h-btn" busy={busy.f} disabled={!text.trim()}>{t("law_search")}</Busy>
      </form>
    )}>
      <h1 className="k-sr">{t("nav_law")}</h1>
      <ErrorBox error={status.error} />
      {status.data && !ready && <Status status={status.data} reload={status.reload} />}
      {ready && (norm ? <Reader key={norm.id} norm={norm} initialArticle={q.get("article") || ""} initialDate={q.get("date") || ""} />
        : <div className="h-vacio"><b>{t(hits ? "law_none" : "law_start")}</b>{!hits && <span className="k-fila-c">{["Ley 39/2015", "Ley de Contrato de Seguro", "RDL 7/2021"].map((x) => <button key={x} type="button" className="h-btn" onClick={() => { setText(x); search(x); }}>{x}</button>)}</span>}</div>)}
    </Frame>
  );
}
