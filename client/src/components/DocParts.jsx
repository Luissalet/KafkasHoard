import React, { useEffect, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { dayLabel, money } from "../format.js";
import { localLink } from "./FamilyLinks.jsx";
import { Icon16 } from "./kit.jsx";
import { Busy, Chip, ErrorBox, Field, Section, useBusy } from "./ui.jsx";

const LINKABLE = new Set(["invoice", "receipt"]);

// The Ledger movement of an invoice or receipt: where it is once linked, otherwise a button that looks for it and lists the candidates.
export function LedgerLink({ doc, onChanged }) {
  const { t, lang, notify } = useApp();
  const [busy, run] = useBusy();
  const [found, setFound] = useState(null);
  const link = doc.ledger_tx;
  const url = localLink(link?.url);
  if (!link && !(LINKABLE.has(doc.kind) && doc.amount !== null && doc.amount !== undefined)) return null;
  const search = (txId) => run("link", async () => {
    const r = await api.call("document_link_tx", txId ? { doc_id: doc.id, tx_id: txId } : { doc_id: doc.id });
    if (r.linked) { notify(t("ledger_linked")); setFound(null); await onChanged(); } else setFound(r);
  });
  return (
    <Section id="sec-ledger" title={t("ledger_tx")} actions={link
      ? url && <a className="h-btn h-btn-0 h-btn-s" href={url} target="_blank" rel="noopener noreferrer"><Icon16 n="fuera" size={14} />{t("ledger_open")}</a>
      : <Busy className="h-btn h-btn-s" busy={busy.link} onClick={() => search("")}>{t("ledger_link")}</Busy>}>
      {link && <p>{[link.merchant, link.amount !== null && link.amount !== undefined ? money(link.amount, doc.currency, lang) : "", link.date ? dayLabel(link.date, lang, { year: true }) : ""].filter(Boolean).join(", ")}</p>}
      {found && <p className="k-porque">{found.candidates?.length ? t("ledger_pick") : `${t("ledger_none")}${found.reason ? `. ${found.reason}` : ""}`}</p>}
      {(found?.candidates || []).map((c) => (
        <button key={c.tx_id} type="button" className="h-fila" disabled={busy.link} onClick={() => search(c.tx_id)} title={t("ledger_use")}>
          <span className="h-crece">{c.merchant}</span><small>{dayLabel(c.date, lang)}</small><span className="num">{money(c.amount, doc.currency, lang)}</span>
        </button>
      ))}
    </Section>
  );
}

// The norms the paper rests on (its deadlines' rules and the norms its text names), each as it read on the paper's date.
export function LegalBasis({ doc }) {
  const { t, lang } = useApp();
  const [busy, run] = useBusy();
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [norm, setNorm] = useState("");
  const [article, setArticle] = useState("");
  const call = (key, args) => run(key, async () => {
    setError(null);
    try { setData(await api.call("kafka_law_cite", { doc: doc.id, text: true, ...args })); if (key === "a") { setNorm(""); setArticle(""); } }
    catch (e) { setError(e); }
  });
  useEffect(() => { call("l", {}); }, [doc.id]); // eslint-disable-line react-hooks/exhaustive-deps
  const remove = (cid) => run(`x${cid}`, async () => { await api.call("kafka_law_uncite", { citation: cid }); await call("l", {}); });
  const items = data?.citations || [];
  const missing = error?.code === "missing" || /corpus is not/i.test(error?.message || "");
  if (missing) return <div className="space-y-3"><p>{t("law_missing")}</p><a className="h-btn" href="#/leyes">{t("law_download")}</a></div>;
  if (error) return <div className="space-y-3"><ErrorBox error={error} /><button type="button" className="h-btn" onClick={() => call("l", {})}>{t("retry")}</button></div>;
  if (!data) return <span className="h-carga">{t("law_reading")}</span>;
  return (
    <>
      <div className="k-fila-c"><span className="h-crece k-t2">{items.length ? t("law_basis_as_of", { date: dayLabel(data.date, lang, { year: true }) }) : t("law_basis_none")}</span>
        <Busy className="h-btn h-btn-0 h-btn-s" busy={busy.r} onClick={() => call("r", { refresh: true })}>{t("law_basis_refresh")}</Busy></div>
      {items.map((c) => (
        <article key={c.id} className="k-parte space-y-1" aria-label={`${c.label} ${c.norm}`}>
          <div className="k-fila-c">
            <a className="h-crece font-semibold" href={`#/leyes?norm=${encodeURIComponent(c.norm)}&article=${encodeURIComponent(c.article)}&date=${c.as_of}`}>{c.label}</a>
            {c.changed && <Chip className="h-ins-on">{t("law_changed_since", { date: dayLabel(c.changed.effective, lang, { year: true }) })}</Chip>}
            <Busy className="h-btn h-btn-0 h-btn-s" busy={busy[`x${c.id}`]} onClick={() => remove(c.id)}>{t("law_remove")}</Busy>
          </div>
          <p className="wrap-anywhere">{c.title}</p>
          <p className="k-t3">{t(`law_origin_${c.origin}`)}, {t("law_in_force_since", { date: dayLabel(c.version_date, lang, { year: true }) }).toLowerCase()}</p>
          {c.note && <p className="k-porque">{c.note}</p>}
          {c.text && <details><summary className="k-t2">{t("law_show_text")}</summary><p className="mt-1" style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{c.text}</p></details>}
        </article>
      ))}
      <Section id="sec-cite" title={t("law_add")}>
        <Field label={t("law_query")}><input className="h-campo" value={norm} maxLength={200} placeholder="Ley 39/2015" onChange={(e) => setNorm(e.target.value)} /></Field>
        <Field label={t("law_article")}><input className="h-campo" value={article} maxLength={80} onChange={(e) => setArticle(e.target.value)} /></Field>
        <div className="k-fila-c k-fin-c"><Busy className="h-btn" busy={busy.a} disabled={!norm.trim()} onClick={() => call("a", { norm, article })}>{t("law_add")}</Busy></div>
      </Section>
      <p className="k-porque k-t3">{t("law_disclaimer")}</p>
    </>
  );
}

// What the same policy or bill has cost each time.
export function SeriesTable({ series, always = false }) {
  const { t, lang } = useApp();
  if (!series || (!always && series.history.length < 2)) return null;
  const top = Math.max(...series.history.map((h) => h.amount || 0), 1);
  return (
    <Section id="sec-series" title={t("series_title")} actions={!always && series.id && <a className="h-btn h-btn-0 h-btn-s" href={`#/series/${encodeURIComponent(series.id)}`}>{t("series_open")}</a>}>
      <table className="h-tabla"><tbody>
        {series.history.map((h) => (
          <tr key={h.doc_id}>
            <td><a href={`#/documentos/${h.doc_id}`}>{h.date ? dayLabel(h.date, lang, { weekday: false, year: true }) : h.title}</a></td>
            <td style={{ width: "34%" }}><div className="h-prog h-neutro" style={{ "--v": (h.amount || 0) / top }} /></td>
            <td className="h-num">{money(h.amount, h.currency, lang)}</td>
            <td className={`h-num ${h.pct > 0 ? "k-urge" : ""}`} style={h.pct < 0 ? { color: "var(--hoard-bien)" } : undefined}>{h.pct === null || h.pct === undefined ? "" : `${h.pct > 0 ? "+" : ""}${String(h.pct).replace(".", lang === "es" ? "," : ".")} %`}</td>
          </tr>
        ))}
      </tbody></table>
    </Section>
  );
}
