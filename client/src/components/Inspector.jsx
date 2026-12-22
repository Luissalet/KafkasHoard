import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { parseAmount } from "../copilot-context.js";
import { dayLabel, fileSize, money, plainTitle } from "../format.js";
import { DOC_KINDS, WARRANTY_KINDS } from "../meta.js";
import { deadlineItems, docItems, PAYS, useActions } from "./actions.js";
import { DeadlineFields, deadlineInit, docInit, saveDeadline, saveDoc, useDraft } from "./DeadlineForm.jsx";
import DeadlineProofs from "./DeadlineProofs.jsx";
import DocumentProofDeadlines from "./DocumentProofDeadlines.jsx";
import { LedgerLink, LegalBasis, SeriesTable } from "./DocParts.jsx";
import { ItemError } from "./FamilyArrival.jsx";
import FamilyHistory from "./FamilyHistory.jsx";
import FamilyLinks, { localLink } from "./FamilyLinks.jsx";
import FamilyRelated from "./FamilyRelated.jsx";
import FamilySend from "./FamilySend.jsx";
import LetterOffer from "./LetterOffer.jsx";
import MemoryPublish from "./MemoryPublish.jsx";
import Paper from "./Paper.jsx";
import { ProposalAt, ProposalBar, ProposalItems } from "./ProposalMarks.jsx";
import { useProposals } from "./Proposals.jsx";
import { Icon16, MenuButton } from "./kit.jsx";
import { Busy, Days, ErrorBox, Field, Rel, Section, useBusy, useLoad } from "./ui.jsx";

const FIELD_LABEL = { kind: "f_kind", issuer: "f_issuer", ref: "f_ref", amount: "f_amount", "date:issue": "f_issue", "date:due": "f_due", "date:effect_from": "f_effect_from",
  "date:effect_to": "f_effect_to", "date:renewal": "f_renewal", "date:purchase": "f_purchase", "date:delivery": "f_delivery", "date:expiry": "f_expiry", "date:notified": "f_notified",
  "date:itv_next": "f_itv", "date:permanence_end": "f_permanence", "date:period_from": "f_period_from", "date:period_to": "f_period_to", "date:offence": "f_offence" };
const TABS = ["data", "paper", "history", "law", "family"];

function Why({ d, doc, locate }) {
  const { t, lang } = useApp();
  const source = localLink(d.url);
  return (
    <div className="k-porque">
      {d.basis && <FamilyLinks as="p" lang={lang} key={`b/${d.basis}`}>{d.basis}</FamilyLinks>}
      {d.evidence && <FamilyLinks as="blockquote" lang={lang} key={`e/${d.evidence}`}>{d.evidence}</FamilyLinks>}
      <p className="k-fila-c">
        {doc && d.page && d.evidence && <button type="button" className="k-link" onClick={() => locate({ page: d.page, evidence: d.evidence })}>{t("see_page", { n: d.page })}</button>}
        {d.confidence > 0 && d.confidence < 90 && <span className="k-t3">{t("confidence_n", { n: d.confidence })}</span>}
        {d.edited && <span className="k-t3" title={t("edited_hint")}>{t("edited")}</span>}
        {d.source && (source ? <a href={source} target="_blank" rel="noreferrer">{t("from_source", { source: d.source })}</a> : <span className="k-t3">{t("from_source", { source: d.source })}</span>)}
      </p>
      {d.source_ref?.startsWith("hoard://") && <FamilyLinks as="p" lang={lang} key={`o/${d.source_ref}`}>{`${t("open_origin")}: ${d.source_ref}`}</FamilyLinks>}
      {d.origin_pending && <p role="status">{t("origin_pending", { source: d.source })}</p>}
    </div>
  );
}

// One deadline, open: its form, why that date, and what closes it. It tells the panel when there is something to save.
function DeadlineForm({ d, doc, store, locate, report }) {
  const draft = useDraft(d, deadlineInit, { kind: "deadline-form" });
  const dirty = Object.keys(draft.changes).length > 0;
  const now = useRef(null);
  now.current = async () => { const sent = draft.changes; await saveDeadline(d, sent); draft.saved(sent); };
  useEffect(() => { report("deadline", dirty ? () => now.current() : null); return () => report("deadline", null); }, [dirty, report]);
  return (
    <div>
      <DeadlineFields d={d} draft={draft} store={store} />
      <Why d={d} doc={doc} locate={locate} />
    </div>
  );
}

function DocFields({ doc, deadlines, store, report, amountFact, locate }) {
  const { t, lang } = useApp();
  const draft = useDraft(doc, docInit, { kind: "document-form" });
  const { form, set } = draft;
  const dirty = Object.keys(draft.changes).length > 0;
  const now = useRef(null);
  now.current = async () => { const sent = draft.changes; await saveDoc(doc, sent); draft.saved(sent); };
  useEffect(() => { report("document", dirty ? () => now.current() : null); return () => report("document", null); }, [dirty, report]);
  const edited = new Set(doc.edited || []);
  const label = (key, text) => (edited.has(key) ? <span title={t("edited_hint")}>{text}<span className="k-t3"> *</span></span> : text);
  const badAmount = form.amount !== "" && Number.isNaN(parseAmount(form.amount));
  const line = (key, text, type = "text", more = {}) => (
    <React.Fragment key={key}>
      <Field label={label(key, text)} {...more.field}><input className="h-campo" type={type} value={form[key]} onChange={(e) => set(key, e.target.value)} {...more.input} /></Field>
      <ProposalAt store={store} path={key} />
    </React.Fragment>
  );
  return (
    <div>
      {line("title", t("paper"))}
      {line("issuer", t("f_from"))}
      <Field label={label("kind", t("kind"))}>
        <select className="h-sel" value={form.kind} onChange={(e) => set("kind", e.target.value)}>{DOC_KINDS.map((k) => <option key={k} value={k}>{t(`kind_${k}`)}</option>)}</select>
      </Field>
      <ProposalAt store={store} path="kind" />
      {line("amount", t("f_amount"), "text", { field: { error: badAmount ? t("bad_amount") : "" }, input: { inputMode: "decimal", "aria-invalid": badAmount } })}
      {amountFact && <span className="k-ayuda"><button className="k-link" type="button" onClick={() => locate(amountFact)}>{t("locate_amount", { page: amountFact.page, value: money(amountFact.value, doc.currency, lang) })}</button></span>}
      {line("issue_date", t("f_issue"), "date")}
      {line("ref", t("f_ref"))}
      {line("item", t("f_item"))}
      {(form.period_from || form.period_to || ["bill", "insurance", "subscription", "payslip", "contract"].includes(form.kind)) && <>{line("period_from", t("f_period_from"), "date")}{line("period_to", t("f_period_to"), "date")}</>}
      {WARRANTY_KINDS.has(form.kind) && line("warranty_years", t("warranty_years"), "text", { input: { inputMode: "decimal", placeholder: deadlines.some((d) => d.kind === "warranty_end") ? "3" : "" } })}
      {line("tags", t("tags"), "text", { input: { placeholder: t("tags_ph") } })}
      <Field label={label("notes", t("notes"))} tall><textarea className="h-campo" rows={3} value={form.notes} onChange={(e) => set("notes", e.target.value)} /></Field>
      <ProposalAt store={store} path="notes" />
      {doc.notes?.includes("hoard://") && <FamilyLinks as="p" lang={lang} key={doc.notes} className="k-ayuda wrap-anywhere" data-testid="doc-notes-links">{doc.notes}</FamilyLinks>}
    </div>
  );
}

function Facts({ doc, facts, locate }) {
  const { t, lang } = useApp();
  const read = (f) => (f.field === "kind" ? t(`kind_${f.value}`) : f.field === "amount" ? money(f.value, doc.currency, lang) : /^\d{4}-\d{2}-\d{2}$/.test(f.value) ? dayLabel(f.value, lang, { weekday: false, year: true }) : String(f.value));
  if (!facts.length) return null;
  return (
    <Section id="sec-facts" title={t("facts_title")}>
      <table className="h-tabla k-suelta"><tbody>
        {facts.map((f, i) => (
          <tr key={i}>
            <td className="k-t3">{FIELD_LABEL[f.field] ? t(FIELD_LABEL[f.field]) : f.field}</td>
            <td>{read(f)}{f.evidence && <span className="block k-t3">{f.evidence}</span>}
              {f.page && f.evidence && <button type="button" className="k-link k-t3" data-testid={`locate-${f.field}`} onClick={() => locate(f)}>{t("see_page", { n: f.page })}</button>}</td>
          </tr>
        ))}
      </tbody></table>
    </Section>
  );
}

function History({ data }) {
  const { t, lang } = useApp();
  const doc = data.document;
  return (
    <>
      <SeriesTable series={data.series} />
      {data.neighbours?.length > 0 && !data.series?.history?.length && (
        <Section id="sec-neigh" title={t("same_series")}>{data.neighbours.map((n) => <a key={n.id} className="h-fila no-underline" href={`#/documentos/${n.id}`}><span className="h-crece">{n.title}</span><small>{n.issue_date ? dayLabel(n.issue_date, lang, { weekday: false, year: true }) : ""}</small></a>)}</Section>
      )}
      <Section id="sec-in" title={t("arrived")}>
        <div className="h-dato"><span>{t("origin")}</span><span>{t(`src_${doc.source}`)}</span></div>
        <div className="h-dato"><span>{t("date")}</span><Rel ts={doc.created_ts} /></div>
        <div className="h-dato"><span>{t("file")}</span><span className="wrap-anywhere">{doc.file_name}{doc.size ? `, ${fileSize(doc.size)}` : ""}{doc.ocr ? ", OCR" : ""}</span></div>
        {doc.order_ref && <div className="h-dato"><span>{t("order_ref")}</span><span>{doc.order_ref}</span></div>}
        {(data.mails || []).map((m) => <div key={m.message_id} className="h-dato k-alto"><span>{t("src_mail")}</span><span className="wrap-anywhere">{m.subject}<span className="block k-t3">{m.from_name || m.from_address}, <Rel ts={m.ts} /></span></span></div>)}
        {data.llm && <div className="h-dato"><span>{t("model_pass")}</span><span>{data.llm.used ? t("model_used") : t("model_not_used", { why: data.llm.error || "" })}</span></div>}
      </Section>
      {data.notifications?.length > 0 && (
        <Section id="sec-sent" title={t("sent_notifications")}>{data.notifications.map((n) => <p key={n.id} className="k-porque">{n.title} <span className="k-t3"><Rel ts={n.ts} /></span></p>)}</Section>
      )}
      <FamilyHistory key={doc.id} uri={`hoard://kafka/document/${doc.id}`} />
    </>
  );
}

function Panel({ data, deadline, item, opened, request, onLocate, initialPage, family, reload }) {
  const { t, lang, dialog, changed, notify, toastError } = useApp();
  const a = useActions();
  const doc = data?.document || null;
  const deadlines = data?.deadlines || (deadline ? [deadline] : []);
  const uri = `hoard://kafka/${doc ? "document" : "deadline"}/${doc ? doc.id : deadline.id}`;
  const { store, pending } = useProposals(uri, () => { changed(); reload(); });
  const [tab, setTab] = useState("data");
  const first = item.type === "deadline" ? item.id : (deadlines.find((d) => d.state === "open") || deadlines[0])?.id;
  const [shown, setShown] = useState(first || "");
  useEffect(() => { if (item.type === "deadline") setShown(item.id); }, [item.type, item.id]);
  useEffect(() => { if (request && !opened) setTab("paper"); }, [request, opened]);
  const [savers, setSavers] = useState({});
  const report = useCallback((key, save) => setSavers((s) => (s[key] === save ? s : { ...s, [key]: save })), []);
  const [busy, run] = useBusy();
  const dirty = Object.values(savers).filter(Boolean);
  const save = async (event) => {
    event?.preventDefault();
    if (!dirty.length) return;
    run("save", async () => {
      try { for (const one of dirty) await one(); } catch (error) { if (error.field === "remind") { toastError(new Error(t("bad_reminders"))); return; } throw error; }
      notify(t("saved"));
      changed();
      await reload();
    });
  };
  const locate = (fact) => onLocate({ id: doc.id, page: fact.page, text: fact.evidence.replace(/…$/, "") });
  const facts = (data?.facts || []).filter((f) => !["kind", "issuer"].includes(f.field) || f.evidence);
  const current = deadlines.find((d) => d.id === shown);
  const isPrivate = !!doc && (doc.state === "archived" || (doc.tags || []).some((tag) => /^(private|privad[oa])$/i.test(tag.trim())));
  const closing = current || (deadlines.length === 1 ? deadlines[0] : null);
  const tabs = doc ? TABS : ["data", "history", "family"];
  const items = [...(current ? deadlineItems(a, current, t) : []), null, ...(doc ? docItems(a, doc, t, { viewing: opened }) : [{ label: t("family_copy"), icon: "copiar", run: () => a.copyAddress("deadline", deadline.id) }]), doc && current && null,
    doc && current && { label: t("delete_deadline"), icon: "papelera", danger: true, run: () => a.removeDeadline(current) }].filter((x) => x !== false && x !== undefined);
  return (
    <form className="contents" onSubmit={save} noValidate>
      <div className="k-insp-cab">
        <h2 title={plainTitle((doc || deadline).title)}>{plainTitle((doc || deadline).title)}</h2>
        {doc?.state === "review" ? <span className="h-ins h-ins-on">{t("needs_review")}</span> : doc?.state === "archived" ? <span className="h-ins">{t("archived")}</span> : null}
        {doc && !opened && <a className="h-btn h-btn-0 h-btn-i" href={`#/documentos/${doc.id}`} aria-label={t("open_paper")} title={t("open_paper")}><Icon16 n="documento" /></a>}
        <MenuButton items={items} label={t("more")} />
      </div>
      <div className="h-tabs" role="tablist" aria-label={t("detail")}>
        {tabs.map((k) => <button key={k} type="button" role="tab" id={`tab-${k}`} aria-selected={tab === k} aria-controls="k-panel" onClick={() => setTab(k)}>{t(`tab_${k}`)}</button>)}
      </div>
      <ProposalBar store={store} />
      <div className="h-rueda" id="k-panel" role="tabpanel" aria-labelledby={`tab-${tab}`}>
        <div className="k-insp">
          {/* The forms stay mounted so what is half written is not lost by looking at another tab. */}
          <div hidden={tab !== "data"} className="space-y-3">
            {doc?.state === "review" && (
              <div className="h-aviso k-aviso-0" role="status">
                <span className="h-crece">{(data.extraction_notes || []).map((n) => t(`note_${n}`)).filter((x, i, all) => !x.startsWith("note_") && all.indexOf(x) === i).join(" ") || t("review_explain")}</span>
                <button type="button" className="h-btn h-btn-s" onClick={() => a.setState([doc], "ok")}>{t("mark_ok")}</button>
              </div>
            )}
            {doc?.notes_extraction?.some((n) => n.startsWith("unreadable") || n.includes("OCR is unavailable")) && <p className="k-porque">{t(data.pages?.some((p) => p.text?.trim()) ? "ocr_partial" : "ocr_missing")}</p>}
            {deadlines.map((d) => (deadlines.length > 1 || d.id !== shown) && (
              <button key={d.id} type="button" className="h-fila k-plazo" aria-expanded={d.id === shown} onClick={() => setShown(d.id === shown ? "" : d.id)}>
                <Icon16 n={d.id === shown ? "abajo" : "sigue"} size={12} /><span className="h-crece">{d.title}</span><small>{dayLabel(d.date, lang, { weekday: false })}</small><Days d={d} />
              </button>
            )).filter(Boolean)}
            {current && <DeadlineForm key={current.id} d={current} doc={doc} store={store} locate={locate} report={report} />}
            {doc && <LetterOffer doc={doc} deadline={current?.state === "open" ? current : null} />}
            <ProposalItems store={store} list="deadlines" label={(c) => t(c.op === "insert" ? "deadline_new" : "deadline_gone")} />
            {doc && <button type="button" className="h-btn h-btn-0 h-btn-s" onClick={() => dialog({ kind: "deadline", docId: doc.id })}><Icon16 n="mas" />{t("add_deadline")}</button>}
            {doc && <div className="k-parte"><DocFields deadlines={deadlines} doc={doc} store={store} report={report} locate={locate} amountFact={facts.find((f) => f.field === "amount" && f.page && f.evidence)} /></div>}
            {doc && <LedgerLink doc={doc} onChanged={async () => { changed(); await reload(); }} />}
          </div>
          {tab === "paper" && <>
            {!opened && <Paper key={`${doc.id}/${initialPage}`} doc={doc} pages={data.pages || []} initialPage={initialPage} family={family} request={request?.id === doc.id ? request : null} />}
            <Facts doc={doc} facts={facts} locate={locate} />
          </>}
          {tab === "history" && (doc ? <History data={data} /> : <FamilyHistory uri={uri} showEmpty />)}
          {tab === "law" && <LegalBasis key={doc.id} doc={doc} />}
          {tab === "family" && <>
            {current && <DeadlineProofs key={current.id} deadline={current} />}
            {doc && <>
              <DocumentProofDeadlines doc={doc.id} />
              <FamilyRelated docId={doc.id} title={doc.title} lang={lang} isPrivate={isPrivate} onCount={() => {}} />
              <MemoryPublish doc={doc.id} />
              <FamilySend doc={doc.id} initialPage={initialPage || ""} />
            </>}
          </>}
        </div>
      </div>
      <div className="k-pie">
        <button type="button" className="h-btn h-btn-x" onClick={() => (item.type === "deadline" ? a.removeDeadline(current || deadline) : a.removeDocs([doc]).then((gone) => { if (gone && opened) window.location.hash = "#/documentos"; }))}>{t("delete")}</button>
        <span className="h-crece" />
        {pending.length > 0 && <span className="k-sr" role="status">{t("proposal_left", { n: pending.length, t: pending.length })}</span>}
        {closing && (closing.state === "open"
          ? <button type="button" className="h-btn" onClick={() => a.finish(closing)}>{t(PAYS.has(closing.kind) ? "mark_paid" : "mark_done_long")}</button>
          : <button type="button" className="h-btn" onClick={() => a.reopen(closing)}>{t("reopen")}</button>)}
        <Busy type="submit" className={`h-btn ${dirty.length ? "h-btn-1" : ""}`} busy={busy.save} disabled={!dirty.length}>{t("save")}</Busy>
      </div>
    </form>
  );
}

// The detail of what is chosen in the list, or of the paper open beside it.
export default function Inspector({ item, version, ...rest }) {
  const { t } = useApp();
  const load = useLoad(async () => {
    if (!item) return null;
    let deadline = null;
    let docId = item.docId;
    if (item.type === "deadline" && !docId) { deadline = (await api.call("deadline_get", { deadline: item.id })).deadline; docId = deadline.doc_id; }
    const data = docId ? await api.document(docId) : null;
    return { key: item.key, item, deadline, data };
  }, [item?.key, version]);
  const ready = load.data;
  const memo = useMemo(() => ready, [ready]);
  if (!item) return null;
  if (load.error && (!memo || load.error.code === "not_found")) return <div className="k-insp"><ItemError error={load.error} back={item.type === "deadline" ? "#/" : "#/documentos"} label={t("nav_papers")} retry={load.reload} /></div>;
  if (!memo) return <div className="k-insp" aria-busy="true"><i className="h-esq block" style={{ width: "60%" }} /><i className="h-esq block" /><i className="h-esq block" style={{ width: "80%" }} /></div>;
  const id = memo.data?.document?.id || memo.deadline?.id;
  return <>{load.error && <ErrorBox error={load.error} />}<Panel key={`${memo.item.type}/${id}`} {...rest} data={memo.data} deadline={memo.deadline} item={memo.item} reload={load.reload} /></>;
}
