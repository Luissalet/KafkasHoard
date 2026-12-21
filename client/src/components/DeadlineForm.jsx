import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { changedFields, deadlineUpdateValues, docUpdateValues, parseReminders, rebaseForm } from "../copilot-context.js";
import { useApp } from "../context.js";
import { RECURRING } from "../meta.js";
import { Field } from "./ui.jsx";
import { ProposalAt } from "./ProposalMarks.jsx";

// What is half written in each record, kept while the page is open: moving through the list loses nothing.
const halfWritten = new Map();

// A form over a record that may change meanwhile: untouched fields follow it, touched ones stay, and only those are saved.
export function useDraft(record, init, editor) {
  const slot = `${editor.kind}/${record.id}`;
  const [form, setForm] = useState(() => ({ ...init(record), ...halfWritten.get(slot) }));
  const base = useRef(null);
  if (base.current === null) base.current = init(record);
  const latest = useRef(form);
  latest.current = form;
  const key = JSON.stringify(init(record));
  useEffect(() => {
    const previous = base.current;
    base.current = init(record);
    setForm((f) => rebaseForm(previous, base.current, f));
  }, [record.id, key]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const provide = (event) => {
      const fields = changedFields(base.current, latest.current);
      event.detail.provide({ ...editor, object_id: record.id, dirty: Object.keys(fields).length > 0, fields });
    };
    window.addEventListener("kafka:context-request", provide);
    return () => window.removeEventListener("kafka:context-request", provide);
  }, [record.id]); // eslint-disable-line react-hooks/exhaustive-deps
  const changes = changedFields(base.current, form);
  if (Object.keys(changes).length) halfWritten.set(slot, changes); else halfWritten.delete(slot);
  return {
    form, set: (k, v) => setForm((f) => ({ ...f, [k]: v })), changes,
    reset: () => setForm(base.current),
    saved: (values) => { base.current = { ...base.current, ...values }; setForm((f) => ({ ...f })); },
  };
}

export const deadlineInit = (d) => ({ title: d.title, date: d.date, remind: (d.remind || []).join(", "), recurring: d.recurring, notes: d.notes || "" });
export const docInit = (doc) => ({
  title: doc.title || "", kind: doc.kind, issuer: doc.issuer || "", ref: doc.ref || "", amount: doc.amount === null || doc.amount === undefined ? "" : Number(doc.amount).toFixed(2).replace(".", ","),
  issue_date: doc.issue_date || "", period_from: doc.period_from || "", period_to: doc.period_to || "", item: doc.item || "", tags: (doc.tags || []).join(", "),
  notes: doc.notes || "", warranty_years: doc.warranty_months ? String(doc.warranty_months / 12).replace(".", ",") : "",
});

export async function saveDeadline(d, changes) {
  const values = { ...changes };
  if ("remind" in values) {
    values.remind = parseReminders(values.remind);
    if (values.remind === null) throw Object.assign(new Error("reminders"), { field: "remind" });
  }
  const send = deadlineUpdateValues(values);
  if (Object.keys(send).length) await api.call("deadline_update", { deadline: d.id, ...send });
}

export async function saveDoc(doc, changes) {
  const send = docUpdateValues(changes);
  if (Object.keys(send).length) await api.call("doc_update", { doc: doc.id, ...send });
}

export function DeadlineFields({ d, draft, store }) {
  const { t } = useApp();
  const { form, set } = draft;
  const at = (f) => (d.doc_id ? `deadlines/${d.id}/${f}` : f);
  const wrong = form.remind.trim() && parseReminders(form.remind) === null;
  return (
    <>
      <Field label={t("deadline")}><input className="h-campo" value={form.title} onChange={(e) => set("title", e.target.value)} /></Field>
      <ProposalAt store={store} path={at("title")} />
      <Field label={t("date")}><input className="h-campo" type="date" value={form.date} onChange={(e) => set("date", e.target.value)} /></Field>
      <ProposalAt store={store} path={at("date")} />
      <Field label={t("remind_before")} error={wrong ? t("bad_reminders") : ""}><input className="h-campo" value={form.remind} placeholder="30, 7, 0" aria-invalid={!!wrong} onChange={(e) => set("remind", e.target.value)} /></Field>
      <ProposalAt store={store} path={at("remind")} />
      <Field label={t("recurring")}><select className="h-sel" value={form.recurring} onChange={(e) => set("recurring", e.target.value)}>{RECURRING.map((r) => <option key={r} value={r}>{t(`rec_${r}`)}</option>)}</select></Field>
      <ProposalAt store={store} path={at("recurring")} />
      <Field label={t("notes")} tall><textarea className="h-campo" rows={2} value={form.notes} onChange={(e) => set("notes", e.target.value)} /></Field>
      <ProposalAt store={store} path={at("notes")} />
    </>
  );
}
