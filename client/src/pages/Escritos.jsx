import React, { useCallback, useEffect, useRef, useState } from "react";
import Proposals from "../components/Proposals.jsx";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { ItemError } from "../components/FamilyArrival.jsx";
import { Busy, Empty, ErrorBox, Field, Icon, ICONS, Modal, Section, useBusy, useLoad } from "../components/ui.jsx";
import { dayLabel, rel } from "../format.js";

const FIELDS = ["to_name", "to_address", "place", "date", "subject", "body"];
const ME = [["name", "lt_your_name"], ["id", "lt_your_id"], ["address", "lt_address", true], ["email", "lt_email"], ["phone", "lt_phone"]];
const WAYS = ["registry", "burofax", "mail", "post", "hand", "web"];
const fileUrl = (id, ext, query = "") => `/api/letters/${encodeURIComponent(id)}/file.${ext}${query}`;

function StateChip({ x }) {
  const { t, lang } = useApp();
  if (x.state === "sent") return <span className="chip chip-ok">{t("lt_sent_day", { day: dayLabel(x.sent_on, lang, { weekday: false }) })}</span>;
  if (x.missing?.length) return <span className="chip chip-amber">{t(x.missing.length === 1 ? "lt_gaps_1" : "lt_gaps_n", { n: x.missing.length })}</span>;
  return <span className="chip chip-accent">{t("lt_ready")}</span>;
}

function LetterList() {
  const { t, lang, version } = useApp();
  const { data, error } = useLoad(() => api.call("letters_list", {}), [version]);
  const rows = data?.letters || [];
  return (
    <div className="space-y-5">
      <header><h1>{t("nav_letters")}</h1><p className="help mt-1">{t("lt_intro")}</p></header>
      <ErrorBox error={error} />
      {data && !rows.length && <Empty>{t("lt_none")} <a href="#/documentos">{t("nav_documents")}</a></Empty>}
      {rows.length > 0 && (
        <div className="panel overflow-x-auto p-0">
          <table className="grid">
            <thead><tr><th>{t("lt_subject")}</th><th>{t("lt_to")}</th><th>{t("state")}</th><th>{t("lt_until")}</th></tr></thead>
            <tbody>{rows.map((r) => (
              <tr key={r.id} data-hoard-thing={`hoard://kafka/letter/${r.id}`} data-hoard-type="document" data-hoard-title={r.subject}>
                <td className="wrap-anywhere"><a href={`#/escritos/${r.id}`}>{r.subject}</a></td>
                <td className="wrap-anywhere">{r.to_name || "—"}</td>
                <td className="whitespace-nowrap"><StateChip x={r} /></td>
                <td className="num whitespace-nowrap">{r.due ? dayLabel(r.due, lang, { weekday: false, year: true }) : "—"}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// A text that grows with what it says and lights the gaps still to fill.
const Grow = React.forwardRef(function Grow({ value, onChange, label, readOnly, className = "" }, ref) {
  const parts = String(value).split(/(\[[^[\]]{3,160}\])/);
  return (
    <span className={`lt-grow ${className}`}>
      <span aria-hidden="true">{parts.map((p, i) => (i % 2 ? <mark key={i}>{p}</mark> : p))}{"\u200b"}</span>
      <textarea ref={ref} value={value} aria-label={label} readOnly={readOnly} rows={1} spellCheck onChange={(e) => onChange(e.target.value)} />
    </span>
  );
});

// The letter on paper, written in place.
function Sheet({ x, form, set, body }) {
  const { t } = useApp();
  const sent = x.state === "sent";
  const me = x.sender;
  const line = (fn) => (v) => fn(v.replace(/\n/g, " "));
  return (
    <article className="lt-sheet" aria-label={form.subject}>
      <p><b>{me.name || <mark>{`[${t("lt_your_name")}]`}</mark>}</b>{me.id && <span>DNI/NIE {me.id}</span>}{String(me.address || "").split("\n").map((l, i) => <span key={i}>{l}</span>)}<span>{[me.email, me.phone].filter(Boolean).join(", ")}</span></p>
      <div className="lt-gap"><Grow className="font-semibold" value={form.to_name} label={t("lt_to")} readOnly={sent} onChange={line((v) => set("to_name", v))} />
        {(form.to_address || !sent) && <Grow value={form.to_address} label={t("lt_address")} readOnly={sent} onChange={(v) => set("to_address", v)} />}</div>
      <p className="lt-gap">{x.place_date}</p>
      <div className="lt-gap lt-subject"><b>Asunto:</b><Grow value={form.subject} label={t("lt_subject")} readOnly={sent} onChange={line((v) => set("subject", v))} /></div>
      <Grow ref={body} className="lt-body" value={form.body} label={t("lt_text")} readOnly={sent} onChange={(v) => set("body", v)} />
      <p className="lt-sign">{me.name}{me.id && <span>DNI/NIE {me.id}</span>}</p>
      {x.attachments.length > 0 && <div className="lt-gap lt-small">Se adjunta:<ol className="list-decimal pl-5">{x.attachments.map((d) => <li key={d.id}>{d.title}</li>)}</ol></div>}
    </article>
  );
}

function SentDialog({ x, onClose, onSent }) {
  const { t } = useApp();
  const [form, setForm] = useState({ on: new Date().toLocaleDateString("sv"), channel: "registry", proof: "" });
  const { data } = useLoad(() => api.call("docs_list", { limit: 100 }), []);
  const [busy, run] = useBusy();
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });
  return (
    <Modal title={t("lt_send")} onClose={onClose} wide>
      <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); run("s", async () => { await api.call("letter_sent", { letter: x.id, ...form }); await onSent(); onClose(); }); }}>
        <Field label={t("date")}><input className="field" type="date" value={form.on} onChange={set("on")} required /></Field>
        <Field label={t("lt_how")}><select className="field" value={form.channel} onChange={set("channel")}>{WAYS.map((c) => <option key={c} value={c}>{t(`lt_way_${c}`)}</option>)}</select></Field>
        <Field label={t("lt_receipt")}><select className="field" value={form.proof} onChange={set("proof")}><option value="">{t("lt_no_receipt")}</option>{(data?.documents || []).map((d) => <option key={d.id} value={d.id}>{d.title}</option>)}</select></Field>
        <div className="flex justify-end gap-2"><button type="button" className="btn" onClick={onClose}>{t("cancel")}</button><Busy type="submit" className="btn btn-primary" busy={busy.s}>{t("lt_send")}</Busy></div>
      </form>
    </Modal>
  );
}

function Signer({ me, reload }) {
  const { t, notify } = useApp();
  const [form, setForm] = useState(me);
  const [busy, run] = useBusy();
  const key = JSON.stringify(me);
  useEffect(() => setForm(JSON.parse(key)), [key]);
  const dirty = me.guessed || ME.some(([k]) => (form[k] || "") !== (me[k] || ""));
  const save = () => run("s", async () => { await api.call("settings_set", { values: Object.fromEntries(ME.map(([k]) => [`me.${k}`, form[k] || ""])) }); notify(t("saved")); await reload(); });
  return (
    <Section id="lt-me" title={t("lt_who_signs")}>
      <div className="panel space-y-3">
        {me.guessed && me.name && <p className="help">{t("lt_signer_guessed")}</p>}
        {ME.map(([k, label, tall]) => <Field key={k} label={t(label)}>{React.createElement(tall ? "textarea" : "input", { className: "field", rows: tall ? 2 : undefined, value: form[k] || "", onChange: (e) => setForm({ ...form, [k]: e.target.value }) })}</Field>)}
        <Busy className="btn btn-sm" busy={busy.s} disabled={!dirty || !form.name} onClick={save}>{t("save")}</Busy>
      </div>
    </Section>
  );
}

// One letter with what is being typed: it is saved on its own a moment after each change.
function useLetter(id) {
  const { version, toastError } = useApp();
  const load = useLoad(() => api.call("letter_get", { letter: id }), [id, version]);
  const [typed, setTyped] = useState({});
  const [saving, setSaving] = useState(false);
  const pending = useRef({});
  const timer = useRef(null);
  const { reload } = load;
  const save = useCallback(async () => {
    clearTimeout(timer.current);
    const values = pending.current;
    if (!Object.keys(values).length) return;
    pending.current = {};
    setSaving(true);
    try {
      await api.call("letter_update", { letter: id, ...values });
      await reload();
      setTyped((now) => Object.fromEntries(Object.entries(now).filter(([k, v]) => k in pending.current || v !== values[k])));
    } catch (error) {
      pending.current = { ...values, ...pending.current };
      toastError(error);
      throw error;
    } finally { setSaving(false); }
  }, [id, reload, toastError]);
  const set = useCallback((key, value) => {
    setTyped((now) => ({ ...now, [key]: value }));
    pending.current = { ...pending.current, [key]: value };
    clearTimeout(timer.current);
    timer.current = setTimeout(() => save().catch(() => {}), 700);
  }, [save]);
  useEffect(() => () => { save().catch(() => {}); }, [save]);
  const x = load.data;
  const form = x ? Object.fromEntries(FIELDS.map((k) => [k, typed[k] ?? x[k] ?? ""])) : null;
  return { ...load, x, form, set, save, busy: saving || Object.keys(typed).length > 0 };
}

function Letter({ id }) {
  const { t, lang, changed, notify, confirm } = useApp();
  const { x, form, set, save, reload, error, busy: typing } = useLetter(id);
  const [busy, run] = useBusy();
  const [sending, setSending] = useState(false);
  const body = useRef(null);
  const docs = useLoad(() => api.call("docs_list", { limit: 200 }), []);
  if (error && !x) return <ItemError error={error} back="#/escritos" label={t("nav_letters")} retry={reload} />;
  if (!x) return <p role="status">{t("family_loading")}</p>;
  const sent = x.state === "sent";
  const act = (key, values) => run(key, async () => { await save(); await api.call("letter_update", { letter: x.id, ...values }); await reload(); });
  const gaps = [...`${form.to_name}\n${form.subject}\n${form.body}`.matchAll(/\[([^[\]]{3,160})\]/g)].map((m) => m[1]);
  if (!x.sender.name) gaps.unshift(t("lt_your_name_of"));
  const fill = (gap) => {
    if (gap === t("lt_your_name_of")) { document.querySelector("[aria-labelledby=lt-me] input")?.focus(); return; }
    const at = form.body.indexOf(`[${gap}]`);
    if (at < 0 || !body.current) { document.querySelector(".lt-sheet textarea")?.focus(); return; }
    body.current.focus();
    body.current.setSelectionRange(at, at + gap.length + 2);
  };
  const free = (docs.data?.documents || []).filter((d) => !x.attachments.some((a) => a.id === d.id));
  const reopen = () => run("r", async () => { await api.call("letter_reopen", { letter: x.id }); changed(); await reload(); notify(t("lt_back")); });
  const remove = () => run("d", async () => {
    if (!(await confirm({ title: t("lt_delete_q"), message: x.subject }))) return;
    await api.call("letter_delete", { letter: x.id, confirm: true });
    changed();
    window.location.hash = "#/escritos";
  });
  return (
    <div className="space-y-5">
      <a href="#/escritos" className="btn btn-sm">{t("nav_letters")}</a>
      <header className="flex flex-wrap items-center gap-3" data-hoard-thing={`hoard://kafka/letter/${x.id}`} data-hoard-type="document" data-hoard-title={x.subject}>
        <h1 className="min-w-0 wrap-anywhere">{form.subject || x.kind_label}</h1>
        <StateChip x={{ ...x, missing: sent ? [] : gaps }} />
        <span className="help" aria-live="polite">{typing ? t("lt_saving") : t("lt_saved_at", { when: rel(x.updated_ts, lang) })}</span>
      </header>
      <Proposals uri={`hoard://kafka/letter/${x.id}`} />
      <div className="flex flex-wrap gap-2">
        {sent ? <Busy className="btn" busy={busy.r} onClick={reopen}>{t("lt_unsend")}</Busy>
          : <button type="button" className="btn btn-primary" disabled={gaps.length > 0} title={gaps.length ? t("lt_missing") : undefined} onClick={() => run("o", async () => { await save(); setSending(true); })}>{t("lt_send")}</button>}
        <a className="btn" href={fileUrl(x.id, "pdf")} download><Icon d={ICONS.down} size={15} />PDF</a>
        <a className="btn" href={fileUrl(x.id, "docx")} download><Icon d={ICONS.down} size={15} />Word</a>
        {x.attachments.length > 0 && <a className="btn" href={fileUrl(x.id, "pdf", "?attachments=1")} download><Icon d={ICONS.down} size={15} />{t("lt_pdf_all")}</a>}
        {x.doc_id && <a className="btn" href={`#/documentos/${x.doc_id}`}><Icon d={ICONS.doc} size={15} />{t("lt_see_paper")}</a>}
        <Busy className="btn btn-danger" busy={busy.d} onClick={remove}><Icon d={ICONS.trash} size={15} />{t("delete")}</Busy>
      </div>
      {x.due && !sent && <div className="banner banner-warn">{t("lt_due", { day: dayLabel(x.due, lang, { year: true }) })}</div>}
      <div className="lt-cols">
        <Sheet x={x} form={form} set={set} body={body} />
        <div className="min-w-0 space-y-5">
          {sent && <Section id="lt-sent" title={t("lt_sent")}><div className="panel space-y-2">
            <p>{dayLabel(x.sent_on, lang, { year: true })}, {x.channel_label.toLowerCase()}</p>
            {x.result.filed && <p><a href={`#/documentos/${x.result.filed}`}>{t("lt_filed_copy")}</a></p>}
            {x.result.reply && <p><a href={`#/plazos/${x.result.reply}`}>{t("lt_wait_answer")}</a></p>}
          </div></Section>}
          {!sent && gaps.length > 0 && <Section id="lt-gaps" title={t("lt_missing")} count={gaps.length}><div className="panel space-y-1">{gaps.map((g, i) => <div key={i}><button type="button" className="btn-link text-left" onClick={() => fill(g)}>{g[0].toUpperCase() + g.slice(1)}</button></div>)}</div></Section>}
          {!sent && x.offered.length > 0 && <Section id="lt-reasons" title={t("lt_reasons")}><div className="panel space-y-2">{x.offered.map((r) => (
            <label key={r.reason} className="flex items-start gap-2"><input type="checkbox" checked={r.on} disabled={busy.u} onChange={() => act("u", { reasons: r.on ? x.reasons.filter((k) => k !== r.reason) : [...x.reasons, r.reason] })} /><span>{r.label}</span></label>
          ))}</div></Section>}
          {!sent && <Section id="lt-place" title={t("lt_place_date")}><div className="panel space-y-3">
            <Field label={t("lt_place")}><input className="field" value={form.place} onChange={(e) => set("place", e.target.value)} /></Field>
            <Field label={t("date")}><input className="field" type="date" value={form.date} onChange={(e) => e.target.value && set("date", e.target.value)} /></Field>
          </div></Section>}
          <Section id="lt-att" title={t("lt_goes_with")} count={x.attachments.length || null}><div className="panel space-y-2">
            {!x.attachments.length && <p className="help">{t("lt_nothing_attached")}</p>}
            {x.attachments.map((d) => <div key={d.id} className="flex items-center gap-2"><a className="min-w-0 flex-1 wrap-anywhere" href={`#/documentos/${d.id}`}>{d.title}</a>
              {!sent && <button type="button" className="btn btn-sm" aria-label={`${t("remove")} ${d.title}`} onClick={() => act("u", { attachments: x.attachments.filter((a) => a.id !== d.id).map((a) => a.id) })}><Icon d={ICONS.x} size={13} /></button>}</div>)}
            {!sent && free.length > 0 && <select className="field" value="" aria-label={t("lt_attach")} onChange={(e) => e.target.value && act("u", { attachments: [...x.attachments.map((a) => a.id), e.target.value] })}><option value="">{t("lt_attach")}</option>{free.map((d) => <option key={d.id} value={d.id}>{d.title}</option>)}</select>}
          </div></Section>
          {!sent && <Signer me={x.sender} reload={reload} />}
        </div>
      </div>
      {sending && <SentDialog x={x} onClose={() => setSending(false)} onSent={async () => { changed(); await reload(); notify(t("lt_sent_ok")); }} />}
    </div>
  );
}

export default function Escritos({ param }) {
  return param ? <Letter key={param} id={param} /> : <LetterList />;
}
