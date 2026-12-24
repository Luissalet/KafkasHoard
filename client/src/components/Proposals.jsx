// What an agent proposes and nobody has decided yet, on the page it is about: a paper, its deadlines or a letter. The list
// of changes is the shared script's element (served by this app), in the colours of the page.
import React, { useEffect, useState } from "react";
import { useApp } from "../context.js";
import { DEADLINE_KINDS, DOC_KINDS } from "../meta.js";
import { dayLabel, money } from "../format.js";

const SCRIPT = "/api/family/proposals.js";

// How a proposed value reads: «312,40 €», «mié 20 ene 2027», «Factura».
function describe(value, change, t, lang) {
  const field = (change?.path || "").split("/").pop();
  if (value === null || value === undefined || value === "") return null;
  if (typeof value === "object" && !Array.isArray(value) && value.title) return [value.title, value.date && dayLabel(value.date, lang, { year: true }), value.amount ? money(value.amount, "EUR", lang) : ""].filter(Boolean).join(" · ");
  if (Array.isArray(value)) return value.join(", ");
  if (field === "amount") return money(value, "EUR", lang);
  if (/date|period_/.test(field) && /^\d{4}-\d{2}-\d{2}/.test(value)) return dayLabel(value, lang, { year: true });
  if (field === "kind") return DOC_KINDS.includes(value) ? t(`kind_${value}`) : DEADLINE_KINDS.includes(value) ? t(`dk_${value}`) : value;
  if (field === "recurring") return t(`rec_${value}`);
  return null;
}

/** `uri` is one address, or the start of several ending in «/». Nothing while there is nothing waiting. */
export default function Proposals({ uri }) {
  const { t, lang, changed } = useApp();
  const [uris, setUris] = useState([]);
  useEffect(() => {
    let live = true;
    setUris([]);
    const mine = (it) => (uri.endsWith("/") ? it.startsWith(uri) : it === uri);
    const read = () => fetch("/api/family/proposals").then((r) => r.json()).then(({ proposals = [] }) => {
      if (!live) return;
      const found = [...new Set(proposals.filter((p) => p.counts?.pending && mine(p.uri)).map((p) => p.uri))];
      if (found.length) import(/* @vite-ignore */ SCRIPT.slice(0)).then(() => { if (window.hoardProposals) window.hoardProposals.describe = (value, change) => describe(value, change, t, lang); }).catch(() => {});
      // once shown they stay, so that the last decision can still be undone
      setUris((before) => (found.every((x) => before.includes(x)) ? before : [...new Set([...before, ...found])]));
    }).catch(() => {});
    read();
    const timer = setInterval(() => { if (!document.hidden) read(); }, 20000);
    const applied = (event) => { if (event.detail?.uri && mine(event.detail.uri)) changed(); };
    document.addEventListener("hoard-proposal-applied", applied);
    return () => { live = false; clearInterval(timer); document.removeEventListener("hoard-proposal-applied", applied); };
  }, [uri, t, lang, changed]);
  if (!uris.length) return null;
  return (
    <section className="panel space-y-3" data-testid="proposals">
      <h2>{t("proposals")}</h2>
      {uris.map((x) => <hoard-proposal key={x} uri={x} lang={lang} />)}
    </section>
  );
}
