import React from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { deadlineProofHref } from "../deadline-proof-route.js";
import { dayLabel } from "../format.js";
import { useLoad } from "./ui.jsx";

const labels = {
  es: { title: "Plazos que acredita este documento", page: "Página" },
  en: { title: "Deadlines this document proves", page: "Page" },
};

export default function DocumentProofDeadlines({ doc }) {
  const { lang, version } = useApp();
  const copy = labels[lang] || labels.es;
  const { data } = useLoad(() => api.call("document_proof_deadlines", { doc }), [doc, version]);
  if (!data?.deadlines.length) return null;
  return (
    <section className="k-bloque k-junto space-y-2" aria-label={copy.title}>
      <h2>{copy.title}</h2>
      <ul className="m-0 list-none space-y-1 p-0">
        {data.deadlines.map(({ deadline_id, occurrence, page, title }) => (
          <li key={JSON.stringify([deadline_id, occurrence, page])} className="flex flex-wrap items-baseline gap-2">
            <a className="min-w-0 flex-1 wrap-anywhere" href={deadlineProofHref(deadline_id)}>{title}</a>
            {page > 0 && <span className="h-sub">{copy.page} {page}</span>}
            <time className="h-sub" dateTime={occurrence}>{dayLabel(occurrence, lang, { year: true })}</time>
          </li>
        ))}
      </ul>
    </section>
  );
}
