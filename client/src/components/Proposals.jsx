import { useEffect, useRef, useState } from "react";
import { DEADLINE_KINDS, DOC_KINDS } from "../meta.js";
import { dayLabel, money } from "../format.js";
import { useApp } from "../context.js";

// How a proposed value reads: «312,40 €», «mié 20 ene 2027», «Factura».
export function describeValue(value, change, t, lang) {
  const field = (change?.path || "").split("/").pop();
  if (value === null || value === undefined || value === "") return null;
  if (typeof value === "object" && !Array.isArray(value) && value.title) return [value.title, dayLabel(value.date, lang, { year: true }), value.amount ? money(value.amount, "EUR", lang) : ""].filter(Boolean).join(" · ");
  if (Array.isArray(value)) return value.join(", ");
  if (field === "amount") return money(value, "EUR", lang);
  if (/date|period_/.test(field) && /^\d{4}-\d{2}-\d{2}/.test(value)) return dayLabel(value, lang, { year: true });
  if (field === "kind") return DOC_KINDS.includes(value) ? t(`kind_${value}`) : DEADLINE_KINDS.includes(value) ? t(`dk_${value}`) : value;
  if (field === "recurring") return t(`rec_${value}`);
  if (field === "state") return { ok: t("state_ok"), review: t("needs_review"), archived: t("archived"), done: t("st_done"), dismissed: t("st_dismissed"), open: t("st_open") }[value] || value;
  return null;
}

// The proposals of one address: what waits over each place, and the marks beside the elements with data-proposal-path.
export function useProposals(uri, onApplied) {
  const { t, lang } = useApp();
  const root = useRef(null);
  const [store, setStore] = useState(null);
  const [, repaint] = useState(0);
  const applied = useRef(onApplied);
  applied.current = onApplied;
  useEffect(() => {
    let off = () => {};
    let alive = true;
    const start = (tries = 40) => {
      if (!alive) return;
      const lib = window.hoardProposals;
      if (!lib) { if (tries) setTimeout(() => start(tries - 1), 100); return; }
      lib.describe = (value, change) => describeValue(value, change, t, lang);
      const mine = lib.store(uri);
      setStore(mine);
      off = mine.subscribe(() => repaint((n) => n + 1));
      if (root.current) lib.watch(root.current, { uri, lang });
      repaint((n) => n + 1);
    };
    start();
    const done = (event) => { if (event.detail?.uri === uri) applied.current?.(); };
    document.addEventListener("hoard-proposal-applied", done);
    return () => { alive = false; off(); document.removeEventListener("hoard-proposal-applied", done); };
  }, [uri, t, lang]);
  return { root, store, changes: store?.changes || [], pending: store?.pending || [] };
}
