import React, { useEffect, useRef, useState } from "react";
import Proposals from "../components/Proposals.jsx";
import PageFinder, { MarkedPage } from "../components/PageFinder.jsx";
import { api } from "../api.js";
import { changedFields, docUpdateValues, rebaseForm } from "../copilot-context.js";
import { useApp } from "../context.js";
import { AddDeadline, DeadlineCard, DocRow } from "../components/cards.jsx";
import FamilyLinks, { localLink } from "../components/FamilyLinks.jsx";
import { ArrivalNotice, FamilyAddress, ItemError, useArrival } from "../components/FamilyArrival.jsx";
import { SeriesBlock } from "./FamilyDetails.jsx";
import LetterOffer from "../components/LetterOffer.jsx";
import FamilyRelated from "../components/FamilyRelated.jsx";
import { Busy, Chip, ErrorBox, Field, Icon, ICONS, KindChip, Rel, Section, useBusy, useLoad } from "../components/ui.jsx";
import { fileSize, money } from "../format.js";
import { DOC_KINDS, WARRANTY_KINDS } from "../meta.js";

const PPTX_MIME = "application/vnd.openxmlformats-officedocument.presentationml.presentation";

const FIELD_LABEL = { kind: "f_kind", issuer: "f_issuer", ref: "f_ref", amount: "f_amount", "date:issue": "f_issue", "date:due": "f_due", "date:effect_from": "f_effect_from",
  "date:effect_to": "f_effect_to", "date:renewal": "f_renewal", "date:purchase": "f_purchase", "date:delivery": "f_delivery", "date:expiry": "f_expiry", "date:notified": "f_notified",
  "date:itv_next": "f_itv", "date:permanence_end": "f_permanence", "date:period_from": "f_period_from", "date:period_to": "f_period_to", "date:offence": "f_offence" };

function Preview({ doc, pages, initialPage, family, request }) {
  const [hit, setHit] = useState(null);
  const { t, lang } = useApp();
  const total = Math.max(1, doc.pages || pages.length || 1);
  const requested = Math.min(initialPage || 1, total);
  const [selection, select] = useState({ locator: initialPage, page: requested });
  const page = selection.locator === initialPage ? Math.min(selection.page, total) : requested;
  const setPage = (next) => select({ locator: initialPage, page: next });
  const [failed, setFailed] = useState(false);
  const target = useArrival(family && !!initialPage, initialPage);
  useEffect(() => setFailed(false), [page, doc.id]);
  const visual = doc.has_file && (doc.mime === "application/pdf" || (doc.mime || "").startsWith("image/"));
  const text = pages.find((p) => p.page === page)?.text || "";
  const slides = doc.mime === PPTX_MIME;
  return (
    <section className="space-y-2" aria-label={t("preview")} ref={target} tabIndex={-1}>
      <div className="flex flex-wrap items-center gap-2">
        <h2>{t("preview")}</h2>
        {total > 1 && (
          <div className="ml-auto flex items-center gap-1.5">
            <button type="button" className="btn btn-sm" disabled={page <= 1} onClick={() => setPage(page - 1)} aria-label={t(slides ? "prev_slide" : "prev_page")}><Icon d={ICONS.back} size={13} /></button>
            <span className="num help">{t(slides ? "slide_of" : "page_of", { n: page, total })}</span>
            <button type="button" className="btn btn-sm" disabled={page >= total} onClick={() => setPage(page + 1)} aria-label={t(slides ? "next_slide" : "next_page")}><Icon d={ICONS.chevron} size={13} /></button>
          </div>
        )}
        {doc.has_file && <a className="btn btn-sm" href={api.fileUrl(doc.id) + (doc.mime === "application/pdf" ? "#page=" + page : "")} target="_blank" rel="noopener noreferrer"><Icon d={ICONS.external} size={13} />{t("open_original")}</a>}
        {doc.has_file && doc.mime === "application/pdf" && <a className="btn btn-sm" href={`#/taller?doc=${encodeURIComponent(doc.id)}`}><Icon d={ICONS.tools} size={13} />{t("tl_open_in_workshop")}</a>}
      </div>
      <PageFinder doc={doc} page={page} initialPage={initialPage} request={request} failed={failed}
        onSelect={(next) => { setHit(next); if (next) setPage(next.page); }} />
      {visual && !failed ? (
        <MarkedPage url={api.pageUrl(doc.id, page)} alt={t("page_alt", { n: page })} boxes={hit?.page === page ? hit.boxes : []}
          onError={() => setFailed(true)} />
      ) : (
        <FamilyLinks as="div" key={`text/${page}/${text}`} lang={lang} className="mono panel overflow-auto" style={{ maxHeight: 520, whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{text || t(slides ? "no_text_slide" : "no_text")}</FamilyLinks>
      )}
      {visual && text && (
        <details>
          <summary className="font-semibold">{t("read_text")}</summary>
          <FamilyLinks as="div" key={`ocr/${page}/${text}`} lang={lang} className="mono panel mt-2 overflow-auto" style={{ maxHeight: 360, whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{text}</FamilyLinks>
        </details>
      )}
    </section>
  );
}

function Fields({ doc, onSaved, amountFact, locate }) {
  const { t, lang, notify } = useApp();
  const [busy, run] = useBusy();
  const init = () => ({ title: doc.title || "", kind: doc.kind, issuer: doc.issuer || "", ref: doc.ref || "", amount: String(doc.amount ?? ""), issue_date: doc.issue_date || "",
    period_from: doc.period_from || "", period_to: doc.period_to || "", item: doc.item || "", tags: (doc.tags || []).join(", "), notes: doc.notes || "",
    warranty_years: doc.warranty_months ? String(doc.warranty_months / 12) : "" });
  const [form, setForm] = useState(init);
  // `base` is what the form was loaded with: only fields the user changed from it are saved, so an edit made meanwhile (by the assistant) is kept.
  const base = useRef(null);
  if (base.current === null) base.current = form;
  const latest = useRef(form);
  latest.current = form;
  // The document reloaded (a turn ended, something else saved): fields the user has not touched follow it, touched ones stay as typed.
  useEffect(() => {
    const previous = base.current;
    const next = init();
    base.current = next;
    setForm((f) => rebaseForm(previous, next, f));
  }, [doc]); // eslint-disable-line react-hooks/exhaustive-deps
  // The copilot asks what is typed but not saved yet.
  useEffect(() => {
    const provide = (event) => {
      const fields = changedFields(base.current, latest.current);
      event.detail.provide({ kind: "document-form", object_id: doc.id, dirty: Object.keys(fields).length > 0, fields });
    };
    window.addEventListener("kafka:context-request", provide);
    return () => window.removeEventListener("kafka:context-request", provide);
  }, [doc.id]);
  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));
  const edited = new Set(doc.edited || []);
  const mark = (k) => (edited.has(k) ? <Chip className="chip-accent" title={t("edited_hint")}>{t("edited")}</Chip> : null);
  const save = (e) => {
    e.preventDefault();
    const changedNow = changedFields(base.current, form);
    const values = docUpdateValues(changedNow);
    if (Object.keys(values).length === 0) return;
    const saved = form;
    run("save", async () => {
      await api.call("doc_update", { doc: doc.id, ...values });
      // What was just saved is the new baseline, so it is not sent again if the user keeps editing other fields.
      base.current = { ...base.current, ...Object.fromEntries(Object.keys(changedNow).map((k) => [k, saved[k]])) };
      notify(t("saved"));
      await onSaved();
    });
  };
  return (
    <form className="panel space-y-3" onSubmit={save} noValidate aria-label={t("fields")}>
      <Field label={<>{t("title")} {mark("title")}</>}><input className="field" value={form.title} onChange={(e) => set("title", e.target.value)} /></Field>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label={<>{t("kind")} {mark("kind")}</>}>
          <select className="field" value={form.kind} onChange={(e) => set("kind", e.target.value)}>
            {DOC_KINDS.map((k) => <option key={k} value={k}>{t(`kind_${k}`)}</option>)}
          </select>
        </Field>
        <Field label={<>{t("f_issuer")} {mark("issuer")}</>}><input className="field" value={form.issuer} onChange={(e) => set("issuer", e.target.value)} /></Field>
        <Field label={<>{t("f_ref")} {mark("ref")}</>}><input className="field" value={form.ref} onChange={(e) => set("ref", e.target.value)} /></Field>
        <div>
          <Field label={<>{t("f_amount")} {mark("amount")}</>}><input className="field num" inputMode="decimal" value={form.amount} onChange={(e) => set("amount", e.target.value)} /></Field>
          {amountFact && <button className="btn btn-sm mt-1" type="button" onClick={() => locate(amountFact)}>
            {t("locate_amount", { page: amountFact.page, value: money(amountFact.value, doc.currency, lang) })}
          </button>}
        </div>
        <Field label={<>{t("f_issue")} {mark("issue_date")}</>}><input className="field" type="date" value={form.issue_date} onChange={(e) => set("issue_date", e.target.value)} /></Field>
        <Field label={<>{t("f_item")} {mark("item")}</>}><input className="field" value={form.item} onChange={(e) => set("item", e.target.value)} /></Field>
        <Field label={<>{t("f_period_from")} {mark("period_from")}</>}><input className="field" type="date" value={form.period_from} onChange={(e) => set("period_from", e.target.value)} /></Field>
        <Field label={<>{t("f_period_to")} {mark("period_to")}</>}><input className="field" type="date" value={form.period_to} onChange={(e) => set("period_to", e.target.value)} /></Field>
        {WARRANTY_KINDS.has(form.kind) && <Field label={t("warranty_years")} hint={t("warranty_years_hint")}><input className="field num" inputMode="decimal" value={form.warranty_years} onChange={(e) => set("warranty_years", e.target.value)} placeholder="3" /></Field>}
        <Field label={t("tags")} hint={t("tags_hint")}><input className="field" value={form.tags} onChange={(e) => set("tags", e.target.value)} /></Field>
      </div>
      <Field label={t("notes")}><textarea className="field" rows={2} value={form.notes} onChange={(e) => set("notes", e.target.value)} /></Field>
      <Busy type="submit" className="btn btn-primary btn-sm" busy={busy.save}>{t("save")}</Busy>
    </form>
  );
}

const LINKABLE = new Set(["invoice", "receipt"]);

// The Ledger movement of an invoice or receipt: the chip once linked, otherwise a button that looks for it and lists the candidates.
function LedgerLink({ doc, onChanged }) {
  const { t, lang, notify } = useApp();
  const [busy, run] = useBusy();
  const [found, setFound] = useState(null);
  const link = doc.ledger_tx;
  const linkUrl = localLink(link?.url);
  if (!link && !(LINKABLE.has(doc.kind) && doc.amount !== null && doc.amount !== undefined)) return null;
  const search = (txId) => run("link", async () => {
    const r = await api.call("document_link_tx", txId ? { doc_id: doc.id, tx_id: txId } : { doc_id: doc.id });
    if (r.linked) { notify(t("ledger_linked")); setFound(null); await onChanged(); } else setFound(r);
  });
  return (
    <div className="panel space-y-2" aria-label={t("ledger_tx")}>
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-semibold">{t("ledger_tx")}</span>
        {link ? (
          <>
            <Chip className="chip-ok">{t("ledger_linked")}</Chip>
            <span className="help">{[link.merchant, link.amount !== null && link.amount !== undefined ? money(link.amount, doc.currency, lang) : "", link.date].filter(Boolean).join(" · ")}</span>
            {linkUrl && <a className="btn btn-sm ml-auto" href={linkUrl} target="_blank" rel="noopener noreferrer"><Icon d={ICONS.external} size={13} />{t("ledger_open")}</a>}
          </>
        ) : (
          <Busy className="btn btn-sm" busy={busy.link} onClick={() => search("")}>{t("ledger_link")}</Busy>
        )}
      </div>
      {found && (
        <div className="space-y-2">
          <p className="help">{found.candidates?.length ? t("ledger_pick") : `${t("ledger_none")}${found.reason ? ` · ${found.reason}` : ""}`}</p>
          {(found.candidates || []).map((c) => (
            <div key={c.tx_id} className="flex flex-wrap items-center gap-2">
              <span className="num">{c.date}</span><span>{c.merchant}</span><span className="num">{money(c.amount, doc.currency, lang)}</span>
              <Chip>{Math.round((c.score || 0) * 100)} %</Chip>
              <Busy className="btn btn-sm ml-auto" busy={busy.link} onClick={() => search(c.tx_id)}>{t("ledger_use")}</Busy>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// The norms the paper rests on (its deadlines' rules and the norms its text names), each as it read on the paper's date.
function LegalBasis({ doc }) {
  const { t } = useApp();
  const [busy, run] = useBusy();
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [open, setOpen] = useState({});
  const [norm, setNorm] = useState("");
  const [article, setArticle] = useState("");
  const call = (key, args) => run(key, async () => {
    setError(null);
    try { setData(await api.call("kafka_law_cite", { doc: doc.id, text: true, ...args })); }
    catch (e) { setError(e); }
  });
  const remove = (cid) => run(`x${cid}`, async () => { await api.call("kafka_law_uncite", { citation: cid }); call("l", {}); });
  const items = data?.citations || [];
  return (
    <Section id="sec-law" title={t("law_basis")} count={data ? items.length : undefined} actions={
      <>
        <Busy className="btn btn-sm" busy={busy.l} onClick={() => call("l", {})}>{t("law_basis_find")}</Busy>
        {data && <Busy className="btn btn-sm" busy={busy.r} onClick={() => call("r", { refresh: true })}>{t("law_basis_refresh")}</Busy>}
      </>
    }>
      <ErrorBox error={error} />
      {data && <p className="help">{t("law_basis_as_of", { date: data.date })}</p>}
      {data && items.length === 0 && <p className="help">{t("law_basis_none")}</p>}
      {items.map((c) => (
        <article key={c.id} className="panel panel-tight space-y-1" aria-label={`${c.label} ${c.norm}`}>
          <div className="flex flex-wrap items-center gap-2">
            <a className="font-semibold" href={`#/leyes?norm=${encodeURIComponent(c.norm)}&article=${encodeURIComponent(c.article)}&date=${c.as_of}`}>{c.label}</a>
            <span className="min-w-0 flex-1" style={{ overflowWrap: "anywhere" }}>{c.title}</span>
            <Chip>{t(`law_origin_${c.origin}`)}</Chip>
            <Chip className="chip-ok">{t("law_in_force_since", { date: c.version_date })}</Chip>
            {c.changed && <Chip className="chip-amber">{t("law_changed_since", { date: c.changed.effective })}</Chip>}
            <Busy className="btn btn-sm" busy={busy[`x${c.id}`]} onClick={() => remove(c.id)}>{t("law_remove")}</Busy>
          </div>
          {c.note && <div className="help" style={{ overflowWrap: "anywhere" }}>{c.note}</div>}
          {c.text && (
            <details open={!!open[c.id]} onToggle={(e) => setOpen((o) => ({ ...o, [c.id]: e.target.open }))}>
              <summary className="help">{t("law_show_text")}</summary>
              <p className="text-[13px]" style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{c.text}</p>
            </details>
          )}
        </article>
      ))}
      {data && (
        <div className="grid gap-2 sm:grid-cols-[minmax(0,1fr)_8rem_auto] sm:items-end">
          <Field label={t("law_query")}><input className="field" value={norm} maxLength={200} placeholder="Ley 39/2015" onChange={(e) => setNorm(e.target.value)} /></Field>
          <Field label={t("law_article")}><input className="field" value={article} maxLength={80} onChange={(e) => setArticle(e.target.value)} /></Field>
          <Busy className="btn btn-sm" busy={busy.a} disabled={!norm.trim()} onClick={() => call("a", { norm, article })}>{t("law_add")}</Busy>
        </div>
      )}
      {data && <p className="help">{t("law_disclaimer")}</p>}
    </Section>
  );
}

export default function Detalle({ id, query }) {
  const { t, lang, notify, confirm, changed, version, done } = useApp();
  const [busy, run] = useBusy();
  const [adding, setAdding] = useState(false);
  const [evidence, setEvidence] = useState(null);
  const [useModel, setUseModel] = useState(false);
  const { data, error, reload } = useLoad(() => api.document(id), [id, version]);
  const [relatedCount, setRelatedCount] = useState(null);
  const related = useRef(null);
  const family = query.has("family");
  const page = Number(query.get("p"));
  const initialPage = Number.isSafeInteger(page) && page > 0 ? page : 0;
  const target = useArrival(family && !!data && !initialPage && !error, id);
  if (error && (!data || error.code === "not_found")) return <ItemError error={error} back="#/documentos" label={t("nav_documents")} retry={reload} />;
  if (!data) return <p role="status">{t("family_loading")}</p>;
  const doc = data.document;
  const refresh = async () => { changed(); await reload(); };
  const reprocess = () => run("rp", async () => {
    const r = await api.call("doc_reprocess", { doc: id, llm: useModel });
    notify(r.llm === "unavailable" ? t("model_unavailable") : t("reprocessed"));
    await refresh();
  });
  const remove = async () => {
    const ok = await confirm({ title: t("delete_doc"), message: t("delete_doc_msg", { title: doc.title }) });
    if (!ok) return;
    run("rm", async () => { await api.call("doc_delete", { doc: id, confirm: true }); notify(t("deleted")); changed(); window.location.hash = "#/documentos"; });
  };
  const setState = (state) => run("st", async () => { const was = doc.state; await api.call("doc_update", { doc: id, state }); done(() => api.call("doc_update", { doc: id, state: was })); notify(t("saved")); await refresh(); });
  const isPrivate = doc.state === "archived" || (doc.tags || []).some((tag) => /^(private|privad[oa])$/i.test(tag.trim()));
  const arrivalLabel = initialPage ? `${doc.title} · ${t("family_page", { n: Math.min(initialPage, Math.max(1, doc.pages || data.pages?.length || 1)) })}` : doc.title;
  const locate = (f) => setEvidence({ id: doc.id, initial: initialPage, page: f.page, text: f.evidence.replace(/…$/, "") });
  const facts = (data.facts || []).filter((f) => !["kind", "issuer"].includes(f.field) || f.evidence);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-2">
        <a href="#/documentos" className="btn btn-sm"><Icon d={ICONS.back} size={13} />{t("nav_documents")}</a>
        <KindChip kind={doc.kind} label={doc.kind_label} />
        {doc.state === "review" && <Chip className="chip-amber">{t("needs_review")}</Chip>}
        {doc.state === "archived" && <Chip>{t("archived")}</Chip>}
        {doc.ocr && <Chip title={t("ocr_hint")}>OCR</Chip>}
        <Chip>{t(`src_${doc.source}`)}</Chip>
        <span className="help">{doc.file_name} {doc.size ? `· ${fileSize(doc.size)}` : ""} · <Rel ts={doc.created_ts} /></span>
      </div>
      <header ref={target} tabIndex={-1} data-hoard-thing={`hoard://kafka/document/${id}`} data-hoard-type="document" data-hoard-title={doc.title} data-hoard-drag="off">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="min-w-0 wrap-anywhere">{doc.title}</h1>
          <FamilyAddress kind="document" id={id} />
          {!isPrivate && (
            <button type="button" className="btn btn-sm" aria-controls="document-related" onClick={() => {
              related.current?.focus();
              related.current?.scrollIntoView({ block: "start" });
            }}>{relatedCount === null ? t("family_related_jump") : t("family_related_count", { n: relatedCount })}</button>
          )}
        </div>
        <p className="help wrap-anywhere">{[doc.issuer, doc.ref, doc.amount !== null ? money(doc.amount, doc.currency, lang) : "", doc.order_ref ? `${t("order_ref")} ${doc.order_ref}` : ""].filter(Boolean).join(" · ")}</p>
      </header>
      <ArrivalNotice active={family} title={arrivalLabel} />
      <ErrorBox error={error} />
      <Proposals uri={`hoard://kafka/document/${doc.id}`} />
      {doc.state === "review" && (
        <div className="banner banner-warn flex flex-wrap items-center gap-3" role="status">
          <span>{t("review_explain")} {(data.extraction_notes || []).map((n) => t(`note_${n}`)).filter((x, i, a) => !x.startsWith("note_") && a.indexOf(x) === i).join(" ")}</span>
          <Busy className="btn btn-sm btn-primary" busy={busy.st} onClick={() => setState("ok")}><Icon d={ICONS.check} size={13} />{t("mark_ok")}</Busy>
        </div>
      )}
      {doc.notes_extraction?.some((n) => n.startsWith("unreadable") || n.includes("OCR is unavailable")) && <div className="banner banner-info">{t(data.pages?.some((p) => p.text?.trim()) ? "ocr_partial" : "ocr_missing")}</div>}

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div className="min-w-0 space-y-5">
          <Preview key={doc.id + "/" + initialPage} doc={doc} pages={data.pages || []} initialPage={initialPage}
            family={family || !!initialPage} request={evidence?.id === doc.id && evidence.initial === initialPage ? evidence : null} />
        </div>
        <div className="min-w-0 space-y-5">
          <Section id="sec-dl" title={t("g_deadlines")} count={data.deadlines.length} actions={<button type="button" className="btn btn-sm" onClick={() => setAdding(true)}><Icon d={ICONS.plus} size={13} />{t("add_deadline")}</button>}>
            {data.deadlines.length === 0 ? <p className="help">{t("no_deadlines")}</p> : (
              <div className="space-y-2">
                {data.deadlines.map((d) => <DeadlineCard key={d.id} d={d} showDoc={false} onChanged={reload} />)}
              </div>
            )}
          </Section>
          <LetterOffer doc={doc.id} />
          <LedgerLink doc={doc} onChanged={refresh} />
          <LegalBasis doc={doc} />
          <Fields doc={doc} onSaved={refresh} locate={locate} amountFact={facts.find((f) => f.field === "amount" && f.page && f.evidence)} />
          {doc.notes && (
            <Section id="sec-notes" title={t("notes")}>
              <FamilyLinks key={doc.notes} lang={lang} className="panel" data-testid="doc-notes-links">
                <p style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{doc.notes}</p>
              </FamilyLinks>
            </Section>
          )}
          <SeriesBlock series={data.series} />
          {data.neighbours?.length > 0 && (
            <Section id="sec-neigh" title={t("same_series")}><div className="space-y-2">{data.neighbours.map((n) => <DocRow key={n.id} d={n} />)}</div></Section>
          )}
          <details>
            <summary className="font-semibold">{t("facts_title")} <Chip>{facts.length}</Chip></summary>
            <div className="panel mt-2 overflow-x-auto p-0">
              <table className="grid">
                <thead><tr><th>{t("field")}</th><th>{t("value")}</th><th>{t("evidence")}</th></tr></thead>
                <tbody>
                  {facts.map((f, i) => (
                    <tr key={i}>
                      <td className="whitespace-nowrap">{FIELD_LABEL[f.field] ? t(FIELD_LABEL[f.field]) : f.field}</td>
                      <td className="num">{String(f.value)}</td>
                      <td className="help" style={{ overflowWrap: "anywhere" }}>{f.page ? <a href={`#/documentos/${doc.id}?p=${f.page}`}>p. {f.page}</a> : null} {f.evidence}
                        {f.page && f.evidence && <button type="button" className="btn btn-sm ml-1" data-testid={"locate-" + f.field}
                          onClick={() => locate(f)}>{t("locate_fact")}</button>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
          {data.mails?.length > 0 && (
            <Section id="sec-mail" title={t("from_mail")}>
              {data.mails.map((m) => <div key={m.message_id} className="panel panel-tight"><div className="font-semibold">{m.subject}</div><div className="help">{m.from_name || m.from_address} · <Rel ts={m.ts} /></div></div>)}
            </Section>
          )}
          {data.notifications?.length > 0 && (
            <details>
              <summary className="font-semibold">{t("sent_notifications")} <Chip>{data.notifications.length}</Chip></summary>
              <ul className="help mt-2 space-y-1 pl-4">{data.notifications.map((n) => <li key={n.id}>{n.title} · <Rel ts={n.ts} /></li>)}</ul>
            </details>
          )}
          {data.llm && <p className="help">{data.llm.used ? t("model_used") : t("model_not_used", { why: data.llm.error || "" })}</p>}
        </div>
      </div>
      <div id="document-related" className="family-related" tabIndex={-1} ref={related}>
        <FamilyRelated docId={doc.id} title={doc.title} lang={lang} isPrivate={isPrivate} onCount={setRelatedCount} />
      </div>
      <div className="panel flex flex-wrap items-center gap-3">
            <Busy className="btn btn-sm" busy={busy.rp} onClick={reprocess}><Icon d={ICONS.refresh} size={13} />{t("reprocess")}</Busy>
            <label className="inline-flex items-center gap-2 help"><input type="checkbox" checked={useModel} onChange={(e) => setUseModel(e.target.checked)} />{t("ask_model")}</label>
            {doc.state !== "archived" ? <Busy className="btn btn-sm" busy={busy.st} onClick={() => setState("archived")}><Icon d={ICONS.archive} size={13} />{t("archive")}</Busy> : <Busy className="btn btn-sm" busy={busy.st} onClick={() => setState("ok")}>{t("unarchive")}</Busy>}
            <Busy className="btn btn-sm btn-danger ml-auto" busy={busy.rm} onClick={remove}><Icon d={ICONS.trash} size={13} />{t("delete")}</Busy>
      </div>
      {adding && <AddDeadline docId={id} onClose={() => setAdding(false)} onSaved={async () => { setAdding(false); await reload(); }} />}
    </div>
  );
}
