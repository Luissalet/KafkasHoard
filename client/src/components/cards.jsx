import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { changedFields } from "../copilot-context.js";
import { useApp } from "../context.js";
import { DEADLINE_KINDS, RECURRING } from "../meta.js";
import { Busy, Field, Modal, useBusy } from "./ui.jsx";

const NEW_DEADLINE = { title: "", date: "", kind: "custom", remind: "", recurring: "none", notes: "" };

export function AddDeadline({ docId, onClose, onSaved }) {
  const { t, notify, changed } = useApp();
  const [busy, run] = useBusy();
  const [form, setForm] = useState(NEW_DEADLINE);
  const [wrong, setWrong] = useState({});
  const latest = useRef(form);
  latest.current = form;
  // Creation form: the copilot sees what is typed so far (there is no object id yet).
  useEffect(() => {
    const provide = (event) => {
      const fields = changedFields(NEW_DEADLINE, latest.current);
      event.detail.provide({ kind: "deadline-new", object_id: null, ...(docId ? { doc_id: docId } : {}), dirty: Object.keys(fields).length > 0, fields });
    };
    window.addEventListener("kafka:context-request", provide);
    return () => window.removeEventListener("kafka:context-request", provide);
  }, [docId]);
  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));
  const save = (e) => {
    e.preventDefault();
    const remind = form.remind.split(/[\s,;]+/).filter(Boolean).map(Number);
    const next = { title: form.title.trim() ? "" : t("need_title"), date: form.date ? "" : t("need_date"), remind: remind.some((n) => !Number.isInteger(n) || n < 0 || n > 365) ? t("bad_reminders") : "" };
    setWrong(next);
    if (Object.values(next).some(Boolean)) return;
    run("save", async () => {
      await api.call("deadline_add", { title: form.title.trim(), date: form.date, kind: form.kind, remind: remind.length ? remind : undefined, recurring: form.recurring, notes: form.notes, doc: docId || "" });
      notify(t("deadline_added"));
      changed();
      await onSaved?.();
    });
  };
  return (
    <Modal title={t("add_deadline")} onClose={onClose} wide>
      <form onSubmit={save} noValidate>
        <Field label={t("deadline")} error={wrong.title}><input className="h-campo" aria-invalid={!!wrong.title} value={form.title} onChange={(e) => set("title", e.target.value)} placeholder={t("add_title_ph")} /></Field>
        <div className="k-campos">
          <Field label={t("date")} error={wrong.date}><input className="h-campo" aria-invalid={!!wrong.date} type="date" value={form.date} onChange={(e) => set("date", e.target.value)} /></Field>
          <Field label={t("kind")}>
            <select className="h-sel" value={form.kind} onChange={(e) => set("kind", e.target.value)}>
              {DEADLINE_KINDS.map((k) => <option key={k} value={k}>{t(`dk_${k}`)}</option>)}
            </select>
          </Field>
          <Field label={t("recurring")}>
            <select className="h-sel" value={form.recurring} onChange={(e) => set("recurring", e.target.value)}>
              {RECURRING.map((r) => <option key={r} value={r}>{t(`rec_${r}`)}</option>)}
            </select>
          </Field>
          <Field label={t("remind_before")} error={wrong.remind}><input className="h-campo" aria-invalid={!!wrong.remind} value={form.remind} onChange={(e) => set("remind", e.target.value)} placeholder="30, 7, 0" /></Field>
        </div>
        <Field label={t("notes")}><textarea className="h-campo" rows={2} value={form.notes} onChange={(e) => set("notes", e.target.value)} /></Field>
        <div className="h-pie">
          <button type="button" className="h-btn" onClick={onClose}>{t("cancel")}</button>
          <Busy type="submit" className="h-btn h-btn-1" busy={busy.save}>{t("add")}</Busy>
        </div>
      </form>
    </Modal>
  );
}

export function SnippetText({ snippet }) {
  const parts = [];
  const re = /\*\*(.+?)\*\*/gs;   // the search tool marks hits as **word**
  let last = 0;
  let m;
  const text = snippet || "";
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) parts.push({ text: text.slice(last, m.index), hit: false });
    parts.push({ text: m[1], hit: true });
    last = m.index + m[0].length;
  }
  if (last < text.length) parts.push({ text: text.slice(last), hit: false });
  return (
    <span className="wrap-anywhere">
      {parts.map((p, i) => p.hit ? <mark key={i}>{p.text}</mark> : <span key={i}>{p.text}</span>)}
    </span>
  );
}
