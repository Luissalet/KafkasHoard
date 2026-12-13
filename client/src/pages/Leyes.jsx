import React, { useEffect, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { Busy, Chip, Empty, ErrorBox, Field, Section, Switch, useBusy, useLoad } from "../components/ui.jsx";

// Spanish law kept on this computer: find a norm, read an article as it was in force on a date, its history, and the cited
// articles of open papers that changed. Every read is the same tool the assistant uses (kafka_law_*).
const params = (query) => (query instanceof URLSearchParams ? query : new URLSearchParams(typeof query === "string" ? query : ""));
const today = () => new Date().toISOString().slice(0, 10);

function ArticleText({ text }) {
  return <pre className="panel panel-tight text-[13px]" style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere", fontFamily: "inherit" }}>{text}</pre>;
}

function Status({ status, reload }) {
  const { t, notify, changed } = useApp();
  const [busy, run] = useBusy();
  const sync = () => run("s", async () => {
    const r = await api.call("kafka_law_sync", {});
    notify(t("law_synced", { n: r.norms ?? r.status?.norms ?? 0 }));
    reload();
    changed();
  });
  const auto = (on) => run("a", async () => { await api.call("settings_set", { values: { "law.auto_sync": on ? "1" : "0" } }); reload(); });
  if (!status) return null;
  if (!status.available) {
    return (
      <div className="panel space-y-2">
        <p>{t("law_missing")}</p>
        <Busy className="btn btn-primary" busy={busy.s} onClick={sync}>{t("law_download")}</Busy>
      </div>
    );
  }
  return (
    <div className="flex flex-wrap items-center gap-3">
      <Chip>{t("law_status", { n: status.norms, date: status.newest_reform || "—" })}</Chip>
      <Busy className="btn btn-sm" busy={busy.s} onClick={sync}>{t("law_sync")}</Busy>
      <span className="flex items-center gap-2 help"><Switch checked={status.auto_sync} onChange={auto} label={t("law_auto")} />{t("law_auto")}</span>
    </div>
  );
}

function Reader({ norm, initialArticle, initialDate }) {
  const { t } = useApp();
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
  return (
    <Section id="sec-law-reader" title={norm.title}>
      <div className="flex flex-wrap items-center gap-2">
        <Chip>{norm.id}</Chip>
        <Chip>{t("law_versions", { n: norm.versions })}</Chip>
        <a className="help" href={norm.url} target="_blank" rel="noreferrer">{t("law_open_boe")}</a>
      </div>
      <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto_auto_auto] sm:items-end">
        <Field label={t("law_article")} hint={t("law_article_hint")}>
          <input className="field" value={article} maxLength={80} onChange={(e) => setArticle(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") read(); }} />
        </Field>
        <Field label={t("law_date")}><input className="field" type="date" value={date} onChange={(e) => setDate(e.target.value)} /></Field>
        <Busy className="btn btn-primary" busy={busy.r} onClick={() => read()}>{t("law_read")}</Busy>
        <Busy className="btn" busy={busy.h} disabled={!article.trim()} onClick={loadHistory}>{t("law_history")}</Busy>
      </div>
      <ErrorBox error={error} />
      {result && result.articles && (
        <div className="panel panel-tight space-y-1" style={{ maxHeight: 320, overflowY: "auto" }}>
          <div className="help">{t("law_articles")} · {t("law_in_force_since", { date: result.version.effective })}</div>
          {result.articles.map((a) => (
            <button key={a.key} type="button" className="block text-left text-[13px] link" onClick={() => open(a.key)}>{a.heading}</button>
          ))}
        </div>
      )}
      {result && result.text !== undefined && (
        <article className="space-y-2" aria-label={result.heading}>
          <h3 className="font-semibold">{result.heading}</h3>
          <div className="flex flex-wrap gap-2">
            <Chip className="chip-ok">{t("law_in_force_since", { date: result.version.effective })}</Chip>
            {result.version.reform && <a className="chip" href={result.version.reform_url} target="_blank" rel="noreferrer">{t("law_reform", { id: result.version.reform })}</a>}
            {result.changed_since && <Chip className="chip-amber">{result.changed_since.repealed ? t("law_repealed") : t("law_changed_since", { date: result.changed_since.effective })}</Chip>}
            {result.before_first_version && <Chip className="chip-amber">{t("law_before_first")}</Chip>}
          </div>
          <ArticleText text={result.text} />
        </article>
      )}
      {history && (
        <div className="space-y-2">
          <h3 className="font-semibold">{t("law_history")} · {history.label}</h3>
          {history.versions.map((v) => (
            <article key={v.commit} className="space-y-1">
              <div className="flex flex-wrap gap-2">
                <Chip className="chip-ok">{t("law_in_force_since", { date: v.effective })}</Chip>
                {v.reform && <a className="chip" href={v.reform_url} target="_blank" rel="noreferrer">{t("law_reform", { id: v.reform })}</a>}
                {!v.present && <Chip className="chip-danger">{t("law_repealed")}</Chip>}
              </div>
              {v.present && <ArticleText text={v.text} />}
            </article>
          ))}
        </div>
      )}
      <p className="help">{t("law_disclaimer")}</p>
    </Section>
  );
}

function Changes({ version }) {
  const { t } = useApp();
  const changes = useLoad(() => api.call("kafka_law_changes", {}), [version]);
  const items = changes.data?.changed || [];
  return (
    <Section id="sec-law-changes" title={t("law_changes")} count={items.length}>
      <ErrorBox error={changes.error && changes.error.code !== "missing" ? changes.error : null} />
      {items.length === 0 ? <Empty>{t("law_changes_none")}</Empty> : items.map((c) => (
        <a key={c.id} href={`#/documentos/${c.doc_id}`} className="panel panel-tight flex flex-wrap items-center gap-2" style={{ textDecoration: "none", color: "inherit" }}>
          <span className="font-semibold">{c.label}</span>
          <span className="min-w-0 flex-1" style={{ overflowWrap: "anywhere" }}>{c.title}</span>
          <Chip className="chip-amber">{t("law_changed_since", { date: c.changed.effective })}</Chip>
        </a>
      ))}
    </Section>
  );
}

export default function Leyes({ query }) {
  const { t, version } = useApp();
  const q = params(query);
  const [busy, run] = useBusy();
  const status = useLoad(() => api.call("kafka_law_status", {}), [version]);
  const [text, setText] = useState(q.get("norm") || "");
  const [hits, setHits] = useState(null);
  const [norm, setNorm] = useState(null);
  const search = (value = text) => run("f", async () => {
    const r = await api.call("kafka_law_find", { query: value });
    setHits(r.norms);
    if (r.norms.length === 1 || (q.get("norm") && r.norms.length)) setNorm(r.norms[0]);
  });
  useEffect(() => { if (q.get("norm") && status.data?.available) search(q.get("norm")); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [status.data?.available]);
  return (
    <div className="space-y-6">
      <header>
        <h1>{t("nav_law")}</h1>
        <p className="help">{t("law_intro")}</p>
      </header>
      <ErrorBox error={status.error} />
      <Status status={status.data} reload={status.reload} />
      {status.data?.available && (
        <>
          <Section id="sec-law-find" title={t("law_query")}>
            <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-end">
              <Field label={t("law_query")} hint={t("law_query_hint")}>
                <input className="field" value={text} maxLength={200} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") search(); }} />
              </Field>
              <Busy className="btn btn-primary" busy={busy.f} disabled={!text.trim()} onClick={() => search()}>{t("law_search")}</Busy>
            </div>
            {hits && (hits.length === 0 ? <Empty>{t("law_none")}</Empty> : (
              <div className="space-y-1">
                {hits.map((n) => (
                  <button key={n.id} type="button" className={`panel panel-tight flex w-full flex-wrap items-center gap-2 text-left ${norm?.id === n.id ? "panel-selected" : ""}`} onClick={() => setNorm(n)}>
                    <span className="min-w-0 flex-1" style={{ overflowWrap: "anywhere" }}>{n.title}</span>
                    <span className="help">{n.id}</span>
                  </button>
                ))}
              </div>
            ))}
          </Section>
          {norm && <Reader key={norm.id} norm={norm} initialArticle={q.get("article") || ""} initialDate={q.get("date") || ""} />}
          <Changes version={version} />
        </>
      )}
    </div>
  );
}
