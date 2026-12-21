import React, { useRef, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { AddDeadline } from "./cards.jsx";
import { fileDetail, fileFromFamily } from "./FamilyFileIntake.jsx";
import FamilySend from "./FamilySend.jsx";
import { SendOriginals } from "./SelectionFamilyActions.jsx";
import { Busy, ErrorBox, Field, Modal, useBusy, useLoad } from "./ui.jsx";

function Form({ title, onClose, submit, label, busy, error, disabled, children }) {
  const { t } = useApp();
  return (
    <Modal title={title} onClose={onClose} wide>
      <form onSubmit={(e) => { e.preventDefault(); submit(); }}>
        {children}
        <ErrorBox error={error} />
        <div className="h-pie">
          <button type="button" className="h-btn" onClick={onClose}>{t("cancel")}</button>
          <Busy type="submit" className="h-btn h-btn-1" busy={busy} disabled={disabled}>{label}</Busy>
        </div>
      </form>
    </Modal>
  );
}

function useSubmit(onClose) {
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const run = async (fn) => {
    setBusy(true); setError(null);
    try { await fn(); onClose(); } catch (e) { setError(e); setBusy(false); }
  };
  return { error, busy, run };
}

function Paste({ onClose }) {
  const { t, changed } = useApp();
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const s = useSubmit(onClose);
  return (
    <Form title={t("add_paste")} onClose={onClose} label={t("file_it")} busy={s.busy} error={s.error} disabled={text.trim().length < 10} submit={() => s.run(async () => {
      const r = await api.call("doc_add_text", { title, text });
      changed();
      window.location.hash = `#/documentos/${encodeURIComponent(r.duplicate_of || r.documents[0].id)}`;
    })}>
      <Field label={t("title")}><input className="h-campo" value={title} onChange={(e) => setTitle(e.target.value)} /></Field>
      <Field label={t("text")} tall><textarea className="h-campo" rows={9} value={text} onChange={(e) => setText(e.target.value)} data-first required /></Field>
    </Form>
  );
}

function FromAtlas({ onClose }) {
  const { t, changed } = useApp();
  const [uri, setUri] = useState("");
  const [revision, setRevision] = useState("");
  const s = useSubmit(onClose);
  return (
    <Form title={t("add_atlas")} onClose={onClose} label={t("file_it")} busy={s.busy} error={s.error} disabled={!uri.trim()} submit={() => s.run(async () => {
      const receipt = await fileFromFamily(uri, revision);
      changed();
      window.location.hash = fileDetail(receipt);
    })}>
      <Field label={t("address")}><input className="h-campo" value={uri} placeholder="hoard://atlas/file/…" onChange={(e) => setUri(e.target.value)} required /></Field>
      <Field label={t("revision_optional")}><input className="h-campo" value={revision} onChange={(e) => setRevision(e.target.value)} /></Field>
    </Form>
  );
}

function FromMinutes({ onClose }) {
  const { t, changed, notify } = useApp();
  const [ref, setRef] = useState("");
  const s = useSubmit(onClose);
  return (
    <Form title={t("add_minutes")} onClose={onClose} label={t("add_deadlines")} busy={s.busy} error={s.error} disabled={!ref.trim()} submit={() => s.run(async () => {
      const m = ref.trim().match(/^hoard:\/\/(?:funes|talos)\/minutes\/([^/?#]+)/i);
      const r = await api.call("deadlines_from_minutes", { minutes_id: m ? decodeURIComponent(m[1]) : ref.trim() });
      if (!r.ok) throw new Error(r.error || t("minutes_failed"));
      changed();
      notify(t("minutes_done", { n: r.added.length, s: r.skipped.length }));
    })}>
      <Field label={t("minutes_ref")}><input className="h-campo" value={ref} placeholder="hoard://talos/minutes/…" onChange={(e) => setRef(e.target.value)} required /></Field>
    </Form>
  );
}

function Calendar({ onClose }) {
  const { t, changed, notify } = useApp();
  const [name, setName] = useState("");
  const [items, setItems] = useState(null);
  const input = useRef(null);
  const s = useSubmit(onClose);
  const read = async (file) => { if (file) { setName(file.name); setItems(await file.text()); } };
  return (
    <Form title={t("add_calendar")} onClose={onClose} label={t("add_deadlines")} busy={s.busy} error={s.error} disabled={!items} submit={() => s.run(async () => {
      const r = await api.call("deadlines_import", { items });
      changed();
      notify(t("minutes_done", { n: r.deadlines.length, s: r.skipped.length }));
    })}>
      <Field label={t("file")}>
        <span className="k-fila-c"><button type="button" className="h-btn" data-first onClick={() => input.current.click()}>{t("choose_file")}</button><span className="k-corta">{name || <span className="k-t3">.ics, .json</span>}</span></span>
        <input ref={input} type="file" accept=".ics,.json" hidden onChange={(e) => read(e.target.files[0])} />
      </Field>
    </Form>
  );
}

function ToDossier({ docs, onClose }) {
  const { t, lang, changed } = useApp();
  const [target, setTarget] = useState("");
  const [question, setQuestion] = useState("");
  const { data } = useLoad(() => api.call("kafka_dossier_status", { detail: "index" }), []);
  const s = useSubmit(onClose);
  return (
    <Form title={docs.length === 1 ? t("to_dossier") : t("to_dossier_n", { n: docs.length })} onClose={onClose} label={target ? t("add") : t("dos_create")} busy={s.busy} error={s.error}
      disabled={!target && question.trim().length < 3} submit={() => s.run(async () => {
        const doc_ids = docs.map((d) => d.id);
        const r = target ? await api.call("kafka_dossier_add_sources", { dossier: target, doc_ids }) : await api.call("kafka_dossier", { question: question.trim(), doc_ids, lang });
        changed();
        window.location.hash = `#/expedientes/${encodeURIComponent(r.id)}`;
      })}>
      {data?.dossiers?.length > 0 && <Field label={t("dossier")}>
        <select className="h-sel" value={target} onChange={(e) => setTarget(e.target.value)}><option value="">{t("dos_new")}</option>{data.dossiers.map((d) => <option key={d.id} value={d.id}>{d.question}</option>)}</select>
      </Field>}
      {!target && <Field label={t("dos_question")}><input className="h-campo" data-first value={question} maxLength={400} placeholder={t("dos_question_ph")} onChange={(e) => setQuestion(e.target.value)} /></Field>}
    </Form>
  );
}

const CHANNELS = ["registry", "burofax", "mail", "post", "hand", "web"];

// How and when it went; with the receipt, that is the proof of the deadline.
function Sent({ letter, onClose }) {
  const { t, changed, done, notify } = useApp();
  const [form, setForm] = useState({ on: new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10), channel: "registry", proof: "" });
  const { data } = useLoad(() => api.call("docs_list", { limit: 100 }), []);
  const s = useSubmit(onClose);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  return (
    <Form title={t("letter_send")} onClose={onClose} label={t("letter_send")} busy={s.busy} error={s.error} submit={() => s.run(async () => {
      await api.call("letter_sent", { letter: letter.id, ...form });
      changed();
      done(t("letter_sent_ok"), async () => { await api.call("letter_reopen", { letter: letter.id }); changed(); notify(t("letter_back")); });
    })}>
      <Field label={t("date")}><input className="h-campo" type="date" value={form.on} onChange={set("on")} required /></Field>
      <Field label={t("letter_how")}><select className="h-sel" data-first value={form.channel} onChange={set("channel")}>{CHANNELS.map((c) => <option key={c} value={c}>{t(`way_${c}`)}</option>)}</select></Field>
      <Field label={t("receipt")}><select className="h-sel" value={form.proof} onChange={set("proof")}><option value="">{t("no_receipt")}</option>{(data?.documents || []).map((d) => <option key={d.id} value={d.id}>{d.title.replaceAll(" · ", ", ")}</option>)}</select></Field>
    </Form>
  );
}

function SaveSearch({ area, parameters, onClose }) {
  const { t, changed, notify } = useApp();
  const [name, setName] = useState("");
  const s = useSubmit(onClose);
  return (
    <Form title={t("save_search")} onClose={onClose} label={t("save")} busy={s.busy} error={s.error} disabled={!name.trim()} submit={() => s.run(async () => {
      await api.call("search_preset_save", { area, name: name.trim(), parameters });
      changed();
      notify(t("saved"));
    })}>
      <Field label={t("name")}><input className="h-campo" data-first value={name} onChange={(e) => setName(e.target.value)} required /></Field>
    </Form>
  );
}

// Every dialog of the app, opened with dialog({ kind, … }).
export default function Dialogs({ request, onClose }) {
  const { t, refreshDash } = useApp();
  if (!request) return null;
  switch (request.kind) {
    case "paste": return <Paste onClose={onClose} />;
    case "atlas": return <FromAtlas onClose={onClose} />;
    case "minutes": return <FromMinutes onClose={onClose} />;
    case "calendar": return <Calendar onClose={onClose} />;
    case "deadline": return <AddDeadline docId={request.docId} onClose={onClose} onSaved={() => { onClose(); refreshDash(); }} />;
    case "sent": return <Sent letter={request.letter} onClose={onClose} />;
    case "search": return <SaveSearch area={request.area} parameters={request.parameters} onClose={onClose} />;
    case "dossier": return <ToDossier docs={request.docs} onClose={onClose} />;
    case "project": return <Modal title={t("to_project")} onClose={onClose} wide><SendOriginals documents={request.docs} plain /></Modal>;
    case "send": return <Modal title={t("to_notebook")} onClose={onClose} wide><FamilySend doc={request.doc.id} initialPage={request.page || ""} plain /></Modal>;
    default: return null;
  }
}
