import React from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { dayLabel } from "../format.js";
import { Icon16, MenuButton } from "./kit.jsx";
import { Busy, useBusy, useLoad } from "./ui.jsx";

export async function prepareLetter(values) {
  const letter = await api.call("letter_prepare", values);
  window.location.hash = `#/escritos/${letter.id}`;
  return letter;
}

// The letter this paper asks for, one click away, and the ones already begun.
export default function LetterOffer({ doc, deadline }) {
  const { t, lang, version, changed } = useApp();
  const [busy, run] = useBusy();
  const { data } = useLoad(() => api.call("letter_options", { doc: doc.id, deadline: deadline?.id || "" }), [doc.id, deadline?.id, version]);
  if (!data?.kinds.length) return null;
  const [first, ...rest] = data.kinds;
  const write = (kind) => run("w", async () => { await prepareLetter({ doc: doc.id, deadline: deadline?.id || "", kind }); changed(); });
  return (
    <div className="space-y-1">
      {data.letters.map((x) => (
        <a key={x.id} className="h-fila no-underline" href={`#/escritos/${x.id}`}><Icon16 n="lapiz" /><span className="h-crece">{x.subject}</span><small>{x.state === "sent" ? t("sent_day", { day: dayLabel(x.sent_on, lang, { weekday: false }) }) : t("draft")}</small></a>
      ))}
      <div className="k-fila-c">
        {data.likely && <Busy className="h-btn" busy={busy.w} onClick={() => write(first.kind)}><Icon16 n="lapiz" />{first.label}</Busy>}
        {(!data.likely || rest.length > 0) && <MenuButton label={t(data.likely ? "other_letter" : "write_letter")} className={data.likely ? undefined : "h-btn h-btn-0 h-btn-s"} items={(data.likely ? rest : data.kinds).map((k) => ({ label: k.label, icon: "lapiz", run: () => write(k.kind) }))}>{data.likely ? null : <><Icon16 n="lapiz" />{t("write_letter")}</>}</MenuButton>}
      </div>
    </div>
  );
}
