import React, { useEffect, useRef } from "react";
import { useApp } from "../context.js";
import { describeValue } from "./Proposals.jsx";

const WAITING = new Set(["pending", "stale"]);
const placed = (c) => c.op !== "call";

function Value({ change, value }) {
  const { t, lang } = useApp();
  const text = describeValue(value, change, t, lang) ?? (value === null || value === undefined || value === "" ? t("empty_value") : String(value));
  return text;
}

function Buttons({ store, change }) {
  const { t } = useApp();
  if (change.status === "kept" || change.status === "discarded") return (
    <span className="k-dec"><span className="k-t3">{t(change.status === "kept" ? "kept" : "discarded")}</span>
      {change.undoable && <button type="button" className="h-btn h-btn-0 h-btn-s" disabled={store.busy} onClick={() => store.undo(change.id)}>{t("undo")}</button>}</span>
  );
  return (
    <span className="k-dec">
      <button type="button" className="h-btn h-btn-s" disabled={store.busy || change.status === "stale"} onClick={() => store.decide({ keep: [change.id] })}>{t("keep")} <kbd className="h-tecl">A</kbd></button>
      <button type="button" className="h-btn h-btn-0 h-btn-s" disabled={store.busy} onClick={() => store.decide({ discard: [change.id] })}>{t("discard")} <kbd className="h-tecl">X</kbd></button>
    </span>
  );
}

function Mark({ store, change, label }) {
  const { t } = useApp();
  const ref = useRef(null);
  const here = store.current === change.id;
  useEffect(() => { if (here) ref.current?.scrollIntoView({ block: "nearest" }); }, [here]);
  const quote = change.anchor?.quote;
  const before = quote !== undefined && quote !== null ? quote : change.before;
  return (
    <div ref={ref} className={`k-prop ${here ? "k-aqui" : ""} k-${change.status}`} onClick={() => store.select(change.id, { quiet: true })}>
      {label && <b>{label}</b>}
      <p>{change.op !== "insert" && before !== "" && <del><Value change={change} value={before} /></del>}{change.op !== "delete" && <ins><Value change={change} value={change.after} /></ins>}</p>
      {change.status === "stale" && <p className="k-t3">{t(`stale_${change.stale_reason}`)}</p>}
      {change.reason && <p className="k-t2">{change.reason}</p>}
      <Buttons store={store} change={change} />
    </div>
  );
}

const shown = (store, c) => WAITING.has(c.status) || (store.proposalOf(c.id)?.fresh && c.decided_at);

// The changes over one field, right under it.
export function ProposalAt({ store, path }) {
  const mine = (store?.changes || []).filter((c) => placed(c) && c.path === path && shown(store, c));
  return mine.map((c) => <Mark key={c.id} store={store} change={c} />);
}

// New and removed items of a list (deadlines the assistant adds or takes away).
export function ProposalItems({ store, list, label }) {
  const mine = (store?.changes || []).filter((c) => (c.op === "insert" || c.op === "delete") && c.path.startsWith(`${list}/`) && shown(store, c));
  return mine.map((c) => <Mark key={c.id} store={store} change={c} label={label(c)} />);
}

// Who proposes, what for, how many are left and the decisions over all of them; also the calls that have no place on the page.
export function ProposalBar({ store }) {
  const { t } = useApp();
  if (!store) return null;
  return store.proposals.map((p) => {
    const left = p.counts.pending;
    const calls = p.changes.filter((c) => c.op === "call" && shown(store, c));
    if (!left && !p.fresh && !p.counts.stale) return null;
    return (
      <section key={p.id} className="k-prop-bar" aria-label={t("proposal_of", { who: p.agent || t("assistant") })}>
        <div className="k-fila-c"><b className="h-crece k-corta">{t("proposal_of", { who: p.agent || t("assistant") })}</b><span className={left ? "h-ins h-ins-on" : "h-ins"}>{left ? t("proposal_left", { n: left, t: p.counts.total }) : t("proposal_decided")}</span></div>
        <p>{p.summary || p.request}</p>
        {calls.map((c) => <div key={c.id} className="k-prop"><b>{c.label}</b>{c.reason && <p className="k-t2">{c.reason}</p>}<Buttons store={store} change={c} /></div>)}
        {store.error && <p className="h-error" role="alert">{store.error === "offline" ? t("unreachable") : store.error}</p>}
        <div className="k-fila-c k-fin-c">
          {left > 0 && <><button type="button" className="h-btn h-btn-0 h-btn-s" disabled={store.busy} onClick={() => store.act([[`/${p.id}/decide`, { discard: "all" }, p.id]])}>{t("discard_all")}</button>
            <button type="button" className="h-btn h-btn-s" disabled={store.busy} onClick={() => store.act([[`/${p.id}/decide`, { keep: "all" }, p.id]])}>{t("keep_all")}</button></>}
          {!left && p.counts.kept + p.counts.discarded > 0 && <button type="button" className="h-btn h-btn-0 h-btn-s" disabled={store.busy} onClick={() => store.act([[`/${p.id}/undo`, {}, p.id]])}>{t("undo_last")}</button>}
        </div>
      </section>
    );
  });
}
