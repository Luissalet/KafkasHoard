import React from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { dayLabel } from "../format.js";
import { Busy, Icon, ICONS, Section, useBusy, useLoad } from "./ui.jsx";

// The letters this paper asks for, one click away, and the ones already begun.
export default function LetterOffer({ doc, deadline = "" }) {
  const { t, lang, version, changed } = useApp();
  const [busy, run] = useBusy();
  const { data } = useLoad(() => api.call("letter_options", { doc, deadline }), [doc, deadline, version]);
  if (!data?.kinds?.length) return null;
  const write = (kind) => run(kind, async () => {
    const letter = await api.call("letter_prepare", { doc, deadline, kind });
    changed();
    window.location.hash = `#/escritos/${letter.id}`;
  });
  return (
    <Section id="sec-letters" title={t("nav_letters")} count={data.letters.length || null}>
      <div className="panel space-y-3">
        {data.letters.map((x) => (
          <div key={x.id} className="flex flex-wrap items-center gap-2">
            <a className="min-w-0 wrap-anywhere" href={`#/escritos/${x.id}`}>{x.subject}</a>
            {x.state === "sent" ? <span className="chip chip-ok">{t("lt_sent_day", { day: dayLabel(x.sent_on, lang, { weekday: false }) })}</span> : <span className="chip">{t("lt_draft")}</span>}
          </div>
        ))}
        <div className="flex flex-wrap gap-2">
          {data.kinds.map((k, i) => (
            <Busy key={k.kind} className={`btn btn-sm ${data.likely && i === 0 && !data.letters.length ? "btn-primary" : ""}`} busy={busy[k.kind]} onClick={() => write(k.kind)}><Icon d={ICONS.pencil} size={14} />{k.label}</Busy>
          ))}
        </div>
      </div>
    </Section>
  );
}
