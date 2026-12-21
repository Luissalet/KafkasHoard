import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { dayLabel, isoDate, plainTitle, rel } from "../format.js";
import { ItemError } from "../components/FamilyArrival.jsx";
import Frame from "../components/Frame.jsx";
import { onScreen } from "../components/Gestures.jsx";
import { Icon16, Menu, MenuButton } from "../components/kit.jsx";
import PapersSide from "../components/PapersSide.jsx";
import { ProposalAt, ProposalBar } from "../components/ProposalMarks.jsx";
import { useProposals } from "../components/Proposals.jsx";
import { Busy, ErrorBox, Field, Section, useBusy, useLoad } from "../components/ui.jsx";

const fileUrl = (id, ext, query = "") => `/api/letters/${encodeURIComponent(id)}/file.${ext}${query}`;
const uriOf = (id) => `hoard://kafka/letter/${id}`;
const download = (url) => { const a = document.createElement("a"); a.href = url; a.download = ""; document.body.append(a); a.click(); a.remove(); };

// What can be done with a letter, for its menu, the row's and Ctrl K.
function useLetterItems() {
  const { t, dialog, changed, notify, done, confirm, toastError } = useApp();
  return useCallback((x) => {
    const go = (fn) => async () => { try { await fn(); } catch (error) { toastError(error); } };
    const reopen = go(async () => { await api.call("letter_reopen", { letter: x.id }); changed(); notify(t("letter_back")); });
    return [
      x.state === "draft" ? { label: t("letter_send"), icon: "enviar", words: "enviado presentado registro burofax sent", run: () => dialog({ kind: "sent", letter: x }) } : { label: t("letter_unsend"), icon: "deshacer", run: reopen },
      { label: t("save_pdf"), icon: "documento", words: "descargar imprimir download print", run: () => download(fileUrl(x.id, "pdf")) },
      { label: t("save_pdf_all"), icon: "copiar", words: "descargar adjuntos registro download", run: () => download(fileUrl(x.id, "pdf", "?attachments=1")) },
      { label: t("save_word"), icon: "documento", words: "descargar docx download", run: () => download(fileUrl(x.id, "docx")) },
      x.doc_id && { label: t("see_paper"), icon: "ojo", run: () => { window.location.hash = `#/documentos/${x.doc_id}`; } },
      { label: t("family_copy"), icon: "copiar", run: go(async () => { await navigator.clipboard.writeText(uriOf(x.id)); notify(t("family_copied")); }) },
      null,
      { label: t("letter_delete"), icon: "papelera", danger: true, run: go(async () => {
        if (!(await confirm({ title: t("letter_delete_q"), message: x.subject }))) return;
        await api.call("letter_delete", { letter: x.id, confirm: true });
        changed();
        if (window.location.hash.includes(x.id)) window.location.hash = "#/escritos";
        done && notify(t("deleted"));
      }) },
    ].filter((i) => i !== false && i !== undefined);
  }, [t, dialog, changed, notify, done, confirm, toastError]);
}

// A text that grows with what it says and lights the gaps still to fill.
const Grow = React.forwardRef(function Grow({ value, onChange, label, readOnly, className = "" }, ref) {
  const parts = String(value).split(/(\[[^[\]]{3,160}\])/);
  return (
    <span className={`k-crece ${className}`}>
      <span aria-hidden="true">{parts.map((p, i) => (i % 2 ? <mark key={i}>{p}</mark> : p))}{"\u200b"}</span>
      <textarea ref={ref} value={value} aria-label={label} readOnly={readOnly} rows={1} spellCheck onChange={(e) => onChange(e.target.value)} />
    </span>
  );
});

// The letter on paper, written in place.
function Sheet({ x, form, set, store, body }) {
  const { t, lang } = useApp();
  const sent = x.state === "sent";
  const me = x.sender;
  const waiting = (path) => (store?.changes || []).some((c) => c.path === path && c.status === "pending");
  return (
    <article className="k-papel k-carta" aria-label={form.subject}>
      <p><b>{me.name || <mark>{`[${t("your_name")}]`}</mark>}</b>{me.id && <span>DNI/NIE {me.id}</span>}{String(me.address || "").split("\n").map((l, i) => <span key={i}>{l}</span>)}<span>{[me.email, me.phone].filter(Boolean).join(", ")}</span></p>
      <div className="k-para"><Grow className="font-semibold" value={form.to_name} label={t("letter_to")} readOnly={sent} onChange={(v) => set("to_name", v.replace(/\n/g, " "))} />
        {(form.to_address || !sent) && <Grow value={form.to_address} label={t("address")} readOnly={sent} onChange={(v) => set("to_address", v)} />}</div>
      <p className="k-fecha">{x.place_date}</p>
      <div className="k-asunto"><b>Asunto: </b>{waiting("subject") ? <hoard-proposal-text uri={uriOf(x.id)} path="subject" lang={lang} /> : <Grow value={form.subject} label={t("subject")} readOnly={sent} onChange={(v) => set("subject", v.replace(/\n/g, " "))} />}</div>
      {waiting("body") ? <hoard-proposal-text uri={uriOf(x.id)} path="body" lang={lang} class="k-cuerpo" /> : <Grow ref={body} className="k-cuerpo" value={form.body} label={t("text")} readOnly={sent} onChange={(v) => set("body", v)} />}
      <p className="k-firma">{me.name}{me.id && <span>DNI/NIE {me.id}</span>}</p>
      {x.attachments.length > 0 && <div className="k-anexos">Se adjunta:<ol>{x.attachments.map((d) => <li key={d.id}>{plainTitle(d.title)}</li>)}</ol></div>}
    </article>
  );
}

const ME = [["name", "your_name"], ["id", "your_id"], ["address", "address", true], ["email", "email"], ["phone", "phone"]];

function Signer({ me, reload }) {
  const { t, notify } = useApp();
  const [form, setForm] = useState(me);
  const [busy, run] = useBusy();
  const key = JSON.stringify(me);
  useEffect(() => setForm(JSON.parse(key)), [key]);
  const dirty = me.guessed || ME.some(([k]) => (form[k] || "") !== (me[k] || ""));
  const save = () => run("s", async () => { await api.call("settings_set", { values: Object.fromEntries(ME.map(([k]) => [`me.${k}`, form[k] || ""])) }); notify(t("saved")); await reload(); });
  return (
    <Section id="sec-me" title={t("who_signs")} actions={<Busy className="h-btn h-btn-s" busy={busy.s} disabled={!dirty || !form.name} onClick={save}>{t("save")}</Busy>}>
      {me.guessed && me.name && <p className="k-porque k-t3">{t("signer_guessed")}</p>}
      {ME.map(([k, label, tall]) => <Field key={k} label={t(label)} tall={tall}>{tall ? <textarea className="h-campo" rows={2} value={form[k] || ""} onChange={(e) => setForm({ ...form, [k]: e.target.value })} /> : <input className="h-campo" value={form[k] || ""} onChange={(e) => setForm({ ...form, [k]: e.target.value })} />}</Field>)}
    </Section>
  );
}

function Panel({ x, form, set, store, save, reload, body, opened }) {
  const { t, lang, dialog, changed, toastError } = useApp();
  const items = useLetterItems();
  const [busy, run] = useBusy();
  const sent = x.state === "sent";
  const docs = useLoad(() => (sent ? Promise.resolve(null) : api.call("docs_list", { limit: 200 })), [sent]);
  const act = (values) => run("u", async () => { await save(); await api.call("letter_update", { letter: x.id, ...values }); await reload(); });
  const gaps = [...`${form.to_name}\n${form.subject}\n${form.body}`.matchAll(/\[([^[\]]{3,160})\]/g)].map((m) => m[1]);
  const fill = (gap) => {
    if (!opened) { window.location.hash = `#/escritos/${x.id}`; return; }
    const at = form.body.indexOf(`[${gap}]`);
    const node = body.current;
    if (at < 0 || !node) { document.querySelector(".k-para textarea")?.focus(); return; }
    node.focus(); node.setSelectionRange(at, at + gap.length + 2); node.scrollIntoView({ block: "center" });
  };
  const free = (docs.data?.documents || []).filter((d) => !x.attachments.some((a) => a.id === d.id));
  return (
    <>
      <div className="k-insp-cab"><h2>{x.kind_label}</h2>{sent ? <span className="h-ins h-ins-ok">{t("sent")}</span> : <span className="h-ins">{t("draft")}</span>}
        {!opened && <a className="h-btn h-btn-0 h-btn-i" href={`#/escritos/${x.id}`} aria-label={t("open_letter")} title={t("open_letter")}><Icon16 n="lapiz" /></a>}<MenuButton items={items(x)} label={t("more")} /></div>
      <ProposalBar store={store} />
      <div className="h-rueda"><div className="k-insp">
        {sent && <div><div className="h-dato"><span>{t("sent")}</span><span>{dayLabel(x.sent_on, lang, { year: true })}, {x.channel_label.toLowerCase()}</span></div>
          {x.result.filed && <a className="h-fila no-underline" href={`#/documentos/${x.result.filed}`}><Icon16 n="documento" /><span className="h-crece">{t("filed_copy")}</span></a>}
          {x.result.reply && <a className="h-fila no-underline" href={`#/plazos/${x.result.reply}`}><Icon16 n="plazo" /><span className="h-crece">{t("wait_answer")}</span></a>}</div>}
        {!sent && gaps.length > 0 && <Section id="sec-gaps" title={t("still_missing")}>{gaps.map((g, i) => <button key={i} type="button" className="h-fila" onClick={() => fill(g)}><Icon16 n="lapiz" size={14} /><span className="h-crece">{g[0].toUpperCase() + g.slice(1)}</span></button>)}</Section>}
        {!sent && x.offered.length > 0 && <Section id="sec-reasons" title={t("reasons")}>{x.offered.map((r) => (
          <label key={r.reason} className="h-fila"><input type="checkbox" className="h-cas" checked={r.on} disabled={busy.u} onChange={() => act({ reasons: r.on ? x.reasons.filter((k) => k !== r.reason) : [...x.reasons, r.reason] })} /><span className="h-crece">{r.label}</span></label>
        ))}</Section>}
        {!sent && <Section id="sec-head" title={t("heading")}>
          <Field label={t("letter_to")}><input className="h-campo" value={form.to_name} onChange={(e) => set("to_name", e.target.value)} /></Field><ProposalAt store={store} path="to_name" />
          <Field label={t("address")} tall><textarea className="h-campo" rows={2} value={form.to_address} onChange={(e) => set("to_address", e.target.value)} /></Field><ProposalAt store={store} path="to_address" />
          <Field label={t("place")}><input className="h-campo" value={form.place} onChange={(e) => set("place", e.target.value)} /></Field>
          <Field label={t("date")}><input className="h-campo" type="date" value={form.date} onChange={(e) => e.target.value && set("date", e.target.value)} /></Field>
        </Section>}
        <Section id="sec-att" title={t("goes_with")}>
          {x.attachments.map((d) => <div key={d.id} className="k-con-menu"><a className="h-fila no-underline" href={`#/documentos/${d.id}`}><Icon16 n="documento" /><span className="h-crece">{plainTitle(d.title)}</span></a>
            {!sent && <button type="button" className="h-btn h-btn-0 h-btn-i" aria-label={`${t("remove")} ${d.title}`} onClick={() => act({ attachments: x.attachments.filter((a) => a.id !== d.id).map((a) => a.id) })}><Icon16 n="x" size={14} /></button>}</div>)}
          {!sent && free.length > 0 && <select className="h-sel" value="" aria-label={t("attach_paper")} onChange={(e) => e.target.value && act({ attachments: [...x.attachments.map((a) => a.id), e.target.value] })}><option value="">{t("attach_paper")}</option>{free.map((d) => <option key={d.id} value={d.id}>{plainTitle(d.title)}</option>)}</select>}
        </Section>
        {!sent && <Signer me={x.sender} reload={reload} />}
        {x.due && !sent && <p className="k-porque">{t("letter_due", { day: dayLabel(x.due, lang, { year: true }) })}</p>}
      </div></div>
      <div className="k-pie">
        <MenuButton className="h-btn" label={t("download")} items={items(x).slice(1, 4)}>{t("download")}<Icon16 n="abajo" size={14} /></MenuButton><span className="h-crece" />
        {sent ? <Busy className="h-btn" busy={busy.r} onClick={() => run("r", async () => { await api.call("letter_reopen", { letter: x.id }); changed(); await reload(); })}>{t("letter_unsend")}</Busy>
          : <button type="button" className="h-btn h-btn-1" disabled={gaps.length > 0 || !x.sender.name} title={gaps.length ? t("still_missing") : undefined} onClick={async () => { try { await save(); dialog({ kind: "sent", letter: x }); } catch (error) { toastError(error); } }}>{t("letter_send")}</button>}
      </div>
    </>
  );
}

const FIELDS = ["to_name", "to_address", "place", "date", "subject", "body"];

// One letter with what is being typed: it is saved on its own a moment after each change.
function useLetter(id) {
  const { version, toastError } = useApp();
  const load = useLoad(() => (id ? api.call("letter_get", { letter: id }) : Promise.resolve(null)), [id, version]);
  const x = load.data?.id === id ? load.data : null;
  const [typed, setTyped] = useState({});
  const [saving, setSaving] = useState(false);
  const pending = useRef({});
  const timer = useRef(null);
  const reload = load.reload;
  useEffect(() => { pending.current = {}; setTyped({}); }, [id]);
  const save = useCallback(async () => {
    clearTimeout(timer.current);
    const values = pending.current;
    if (!id || !Object.keys(values).length) return;
    pending.current = {};
    setSaving(true);
    try { await api.call("letter_update", { letter: id, ...values }); await reload(); setTyped((now) => Object.fromEntries(Object.entries(now).filter(([k, v]) => k in pending.current || v !== values[k]))); }
    catch (error) { pending.current = { ...values, ...pending.current }; toastError(error); throw error; } finally { setSaving(false); }
  }, [id, reload, toastError]);
  const set = useCallback((key, value) => {
    setTyped((now) => ({ ...now, [key]: value }));
    pending.current = { ...pending.current, [key]: value };
    clearTimeout(timer.current);
    timer.current = setTimeout(() => save().catch(() => {}), 700);
  }, [save]);
  useEffect(() => () => { save().catch(() => {}); }, [save]);
  const form = x ? Object.fromEntries(FIELDS.map((k) => [k, typed[k] ?? x[k] ?? ""])) : null;
  return { ...load, x, form, set, save, saving, typing: Object.keys(typed).length > 0 };
}

export default function Escritos({ param }) {
  const { t, lang, version, changed, setPane } = useApp();
  const items = useLetterItems();
  const list = useLoad(() => api.call("letters_list", {}), [version]);
  const rows = list.data?.letters || [];
  const [picked, setPicked] = useState("");
  const [menu, setMenu] = useState(null);
  const id = param || (rows.some((r) => r.id === picked) ? picked : rows[0]?.id || "");
  const one = useLetter(id);
  const body = useRef(null);
  const { store } = useProposals(id ? uriOf(id) : "hoard://kafka/letter/-", () => { changed(); one.reload(); });
  useEffect(() => {
    onScreen.itemsFor = (things) => { const r = rows.find((l) => uriOf(l.id) === things[0]?.uri) || (one.x && uriOf(one.x.id) === things[0]?.uri ? one.x : null); return r ? items(r) : []; };
    onScreen.pick = (uri) => { const r = rows.find((l) => uriOf(l.id) === uri); if (r) setPicked(r.id); };
    return () => { onScreen.itemsFor = () => []; onScreen.pick = null; };
  }, [rows, items, one.x]);
  const table = useRef(null);
  const onKey = (event) => {
    const at = rows.findIndex((r) => r.id === id);
    const to = { ArrowDown: at + 1, ArrowUp: at - 1 }[event.key];
    if (to !== undefined && rows[to]) { event.preventDefault(); setPicked(rows[to].id); requestAnimationFrame(() => table.current?.querySelector("[aria-selected=true]")?.focus()); }
    if (event.key === "Enter" && id) window.location.hash = `#/escritos/${id}`;
  };
  const x = one.x;
  const inspector = x ? <Panel key={x.id} x={x} form={one.form} set={one.set} save={one.save} reload={one.reload} store={store} body={body} opened={!!param} /> : null;
  const side = <PapersSide here="letters" />;
  const drafts = rows.filter((r) => r.state === "draft").length;
  const status = useMemo(() => (param ? (one.saving || one.typing ? t("saving") : x ? t("saved_at", { when: rel(x.updated_ts, lang) }) : "") : (rows.length ? t(drafts === 1 ? "draft_1" : "drafts_n", { n: drafts }) : "")), [param, one.saving, one.typing, x, drafts, t, lang]);
  if (param) return (
    <Frame title={x?.subject} side={side} inspector={inspector} status={status} tools={<>
      <a className="h-btn h-btn-0" href="#/escritos"><Icon16 n="atras" />{t("letters")}</a><h1 className="h-crece k-corta">{x?.subject}</h1>
      <button type="button" className="h-btn k-solo-m" onClick={() => setPane("inspector")}>{t("tab_data")}</button></>}>
      {one.error && !x ? <div className="k-hoja"><ItemError error={one.error} back="#/escritos" label={t("letters")} retry={one.reload} /></div>
        : x ? <div className="k-mesa" data-hoard-thing={uriOf(x.id)} data-hoard-type="document" data-hoard-title={x.subject} data-hoard-drag="off"><Sheet x={x} form={one.form} set={one.set} store={store} body={body} /></div> : <div className="k-mesa" aria-busy="true"><i className="h-esq block" style={{ height: 500 }} /></div>}
    </Frame>
  );
  return (
    <Frame title={t("letters")} side={side} inspector={inspector} status={status}>
      <h1 className="k-sr">{t("letters")}</h1>
      <ErrorBox error={list.error} />
      {rows.length > 0 && (
        <table className="h-tabla k-tabla" aria-label={t("letters")}>
          <thead><tr><th>{t("subject")}</th><th className="k-dk" style={{ width: "24%" }}>{t("letter_to")}</th><th style={{ width: 118 }}>{t("state")}</th><th className="k-dk" style={{ width: 118 }}>{t("letter_until")}</th></tr></thead>
          <tbody ref={table} onKeyDown={onKey}>{rows.map((r) => (
            <tr key={r.id} tabIndex={r.id === id ? 0 : -1} aria-selected={r.id === id} data-hoard-thing={uriOf(r.id)} data-hoard-type="document" data-hoard-title={r.subject} onClick={() => { setPicked(r.id); if (window.matchMedia("(max-width: 760px)").matches) window.location.hash = `#/escritos/${r.id}`; }}
              onDoubleClick={() => { window.location.hash = `#/escritos/${r.id}`; }} onContextMenu={(e) => { e.preventDefault(); setPicked(r.id); setMenu({ at: { x: e.clientX, y: e.clientY }, items: items(r) }); }}>
              <td><span className="k-corta">{r.subject}</span></td><td className="k-dk">{r.to_name}</td>
              <td>{r.state === "sent" ? <span className="h-ins h-ins-ok">{t("sent_day", { day: dayLabel(r.sent_on, lang, { weekday: false }) })}</span> : r.missing.length ? <span className="h-ins">{t(r.missing.length === 1 ? "gaps_1" : "gaps_n", { n: r.missing.length })}</span> : <span className="h-ins h-ins-on">{t("ready")}</span>}</td>
              <td className="k-dk">{r.due && isoDate(r.due) ? dayLabel(r.due, lang) : ""}</td>
            </tr>))}</tbody>
        </table>
      )}
      {list.data && !rows.length && <div className="h-vacio"><b>{t("no_letters")}</b><span>{t("no_letters_how")}</span><a className="h-btn" href="#/">{t("nav_deadlines")}</a></div>}
      {menu && <Menu at={menu.at} items={menu.items} label={t("more")} onClose={() => setMenu(null)} />}
    </Frame>
  );
}
