import { ArrivalNotice, FamilyAddress, ItemError, useArrival } from "../components/FamilyArrival.jsx";
import FamilyLinks from "../components/FamilyLinks.jsx";
import React, { useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { plainTitle } from "../format.js";
import Frame, { SideGroup, SideRow } from "../components/Frame.jsx";
import { Icon16, MenuButton } from "../components/kit.jsx";
import { useActions } from "../components/actions.js";
import { Busy, Chip, Empty, ErrorBox, Field, Rel, Section, useBusy, useLoad } from "../components/ui.jsx";

const STATE_CLASS = { fresh: "h-ins-ok", changed: "h-ins-on", missing: "h-ins-x", stale: "h-ins-on" };

function DocPicker({ docs, picked, setPicked }) {
  const { t } = useApp();
  if (!docs.length) return <Empty>{t("no_documents")}</Empty>;
  return (
    <div className="k-bloque k-junto space-y-1" style={{ maxHeight: 460, overflowY: "auto" }}>
      {docs.map((d) => (
        <label key={d.id} className="flex items-center gap-2 ">
          <input type="checkbox" className="h-cas" checked={picked.includes(d.id)} onChange={(e) => setPicked(e.target.checked ? [...picked, d.id] : picked.filter((x) => x !== d.id))} />
          <span className="min-w-0 flex-1" style={{ overflowWrap: "anywhere" }}>{plainTitle(d.title)}</span>
          <span className="k-t3 k-no-m">{d.issue_date?.slice(0, 4)}</span>
        </label>
      ))}
    </div>
  );
}

function Cites({ items }) {
  return <span className="h-sub" style={{ overflowWrap: "anywhere" }}>{items.join(", ")}</span>;
}

function Positions({ positions }) {
  return (
    <div className="k-campos">
      {positions.map((p, i) => (
        <div key={i} className="k-bloque k-junto space-y-1">
          <div className="font-semibold">{p.display}</div>
          {(p.sources || []).map((s, k) => <div key={k} className="h-sub" style={{ overflowWrap: "anywhere" }}>{s.cite || s} {s.text || ""}</div>)}
        </div>
      ))}
    </div>
  );
}

function Conclusion({ d }) {
  const { t } = useApp();
  const c = d.conclusion;
  const groups = d.synthesis.contradictions;
  return (
    <div className="space-y-4">
      <Section id="sec-conflicts" title={t("dos_conflicts")} count={groups.length}>
        {groups.length === 0 ? <p className="k-t3">{t("dos_no_conflicts")}</p> : groups.map((g) => (
          <article key={g.id} className="k-bloque space-y-2" aria-label={g.subject}>
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold">{g.subject}</span>
              <Chip className="h-ins-on">{t(`dos_nature_${g.nature || "disjoint"}`)}</Chip>
              {!g.relevant && <Chip>{t("dos_other")}</Chip>}
            </div>
            <Positions positions={g.positions} />
            <p className="h-sub">{t("dos_not_resolved")}</p>
          </article>
        ))}
      </Section>
      <Section id="sec-agreed" title={t("dos_agreed")} count={c.agreed.length}>
        {c.agreed.length === 0 ? <p className="k-t3">{t("dos_no_agreed")}</p> : c.agreed.map((a) => (
          <div key={a.group} className="k-bloque k-junto"><div>{a.statement}</div><Cites items={a.sources} /></div>
        ))}
      </Section>
      <Section id="sec-questions" title={t("dos_questions")} count={c.open_questions.length}>
        {c.open_questions.length === 0 ? <p className="k-t3">{t("dos_no_questions")}</p> : (
          <ul className="list-disc space-y-1 pl-5">{c.open_questions.map((q, i) => <li key={i} style={{ overflowWrap: "anywhere" }}>{q}</li>)}</ul>
        )}
      </Section>
    </div>
  );
}

function SourceBlock({ sec }) {
  const { t } = useApp();
  return (
    <article className="k-bloque space-y-2" aria-label={sec.title}>
      <div className="flex flex-wrap items-center gap-2">
        <a className="font-semibold" href={`#/documentos/${sec.doc_id}`}>{sec.title || sec.doc_id}</a>
        {sec.ocr && <Chip className="h-ins-on">OCR</Chip>}
        {sec.table_rows > 0 && <Chip>{t("dos_table_rows", { n: sec.table_rows })}</Chip>}
        <Chip>{t("dos_claims_n", { n: sec.claims_total })}</Chip>
      </div>
      {sec.passages.length === 0 ? <p className="h-sub">{t("dos_no_passages")}</p> : (
        <ul className="space-y-1">{sec.passages.map((p) => <li key={p.cite} style={{ overflowWrap: "anywhere" }}>{p.text} <span className="h-sub">{p.cite}</span></li>)}</ul>
      )}
      <details>
        <summary className="h-sub">{t("dos_claims")}</summary>
        <div className="mt-2 overflow-x-auto">
          <table className="h-tabla k-suelta">
            <thead><tr><th>{t("dos_claim")}</th><th>{t("dos_value")}</th><th>{t("dos_cite")}</th></tr></thead>
            <tbody>
              {sec.claims.map((c) => (
                <tr key={c.id}><td style={{ overflowWrap: "anywhere" }}>{c.claim}</td><td>{c.kind === "requirement" ? t(`dos_req_${c.value}`) : `${c.raw}`}</td><td>{c.cite}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </article>
  );
}

function Detail({ id, query }) {
  const { t, lang, version, changed, notify, confirm } = useApp();
  const a = useActions();
  const [busy, run] = useBusy();
  const { data, error, reload } = useLoad(() => api.call("kafka_dossier_status", { dossier: id, detail: "full" }), [id, version]);
  const d = data?.dossier;
  const st = data?.status;
  const arrived = query.has("family") && !!d && !error;
  const target = useArrival(arrived, id);
  if (error && (!d || error.code === "not_found")) return <div className="k-hoja"><ItemError error={error} back="#/expedientes" label={t("nav_dossiers")} retry={reload} /></div>;
  if (!d) return <div className="k-hoja" aria-busy="true"><i className="h-esq block" style={{ width: "50%" }} /></div>;
  const refresh = () => run("r", async () => {
    const r = await api.call("kafka_dossier_refresh", { dossier: id, detail: "full" });
    notify(r.unchanged ? t("dos_up_to_date") : t("dos_refreshed", { n: r.recomputed.length }));
    changed();
    await reload();
  });
  const remove = () => run("d", async () => {
    if (!(await confirm({ title: t("dos_delete"), message: t("dos_delete_msg") }))) return;
    await api.call("kafka_dossier_delete", { dossier: id, confirm: true });
    window.location.hash = "#/expedientes";
    changed();
  });
  return (
    <div className="k-hoja">
      <ErrorBox error={error} />
      <header ref={target} tabIndex={-1}>
        <div className="k-fila-c">
          <FamilyLinks as="h1" lang={lang} key={d.question} className="h-crece wrap-anywhere">{d.question}</FamilyLinks>
          <Chip className={STATE_CLASS[st.state]}>{t(`dos_state_${st.state}`)}</Chip>
          <MenuButton label={t("more")} items={[
            { label: t("dos_refresh"), icon: "girar", run: refresh }, { label: t("dos_package"), icon: "archivo", run: () => { window.location.hash = `#/documentos?entregas=${encodeURIComponent(id)}`; } },
            { label: t("family_copy"), icon: "copiar", run: () => a.copyAddress("dossier", id) }, null, { label: t("dos_delete"), icon: "papelera", danger: true, run: remove }]} />
        </div>
        <p className="k-t3">{t("dos_updated")} <Rel ts={d.updated_ts} /></p>
      </header>
      <ArrivalNotice active={arrived} title={d.question} />
      {st.state === "stale" && (
        <div className="h-aviso k-aviso-0" role="status">
          <span className="h-crece">{t("dos_stale_msg")} {st.sources.filter((s) => s.state !== "fresh").map((s) => `${s.title} (${t(`dos_state_${s.state}`).toLowerCase()})`).join(", ")}</span>
          <Busy className="h-btn h-btn-s" busy={busy.r} onClick={refresh}>{t("dos_refresh")}</Busy>
        </div>
      )}
      <Conclusion d={d} />
      <Section id="sec-sources" title={t("dos_sources")} count={Object.keys(d.sections).length}>
        <div>{Object.values(d.sections).map((sec) => <SourceBlock key={sec.doc_id} sec={sec} />)}</div>
      </Section>
    </div>
  );
}

function Diff() {
  const { t, lang } = useApp();
  const [busy, run] = useBusy();
  const docs = useLoad(() => api.call("docs_list", { limit: 200 }), []);
  const [before, setBefore] = useState("");
  const [after, setAfter] = useState("");
  const [result, setResult] = useState(null);
  const list = docs.data?.documents || [];
  const go = () => run("g", async () => setResult(await api.call("kafka_requirements_diff", { before, after, lang })));
  return (
    <div className="k-hoja">
      <h1>{t("dos_diff")}</h1>
      <p className="h-sub">{t("dos_diff_intro")}</p>
      <div className="k-campos">
        <Field label={t("dos_before")}><select className="h-sel" value={before} onChange={(e) => setBefore(e.target.value)}><option value="" />{list.map((d) => <option key={d.id} value={d.id}>{d.title}</option>)}</select></Field>
        <Field label={t("dos_after")}><select className="h-sel" value={after} onChange={(e) => setAfter(e.target.value)}><option value="" />{list.map((d) => <option key={d.id} value={d.id}>{d.title}</option>)}</select></Field>
        <Busy className="h-btn" busy={busy.g} disabled={!before || !after} onClick={go}>{t("dos_compare")}</Busy>
      </div>
      {result && (
        <div className="space-y-2">
          <p className="h-sub">{t("dos_diff_summary", result.summary)}</p>
          {result.changes.length === 0 ? <Empty>{t("dos_diff_none")}</Empty> : result.changes.map((c) => (
            <article key={c.index} className="k-bloque space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <Chip className={c.change === "added" ? "h-ins-ok" : c.change === "removed" ? "h-ins-x" : "h-ins-on"}>{t(`dos_change_${c.change}`)}</Chip>
                {c.clause && <span className="font-semibold">{t("dos_clause", { n: c.clause })}</span>}
              </div>
              <div className="k-campos">
                <div style={{ overflowWrap: "anywhere" }}>{c.before ? <><div>{c.before.text}</div><div className="h-sub">{c.before.cite}</div></> : null}</div>
                <div style={{ overflowWrap: "anywhere" }}>{c.after ? <><div>{c.after.text}</div><div className="h-sub">{c.after.cite}</div></> : null}</div>
              </div>
              {c.claims.map((k, i) => (
                <div key={i} className="h-sub">
                  {k.label || k.subject}: {k.before.map((x) => x.display).join(", ") || "—"} → {k.after.map((x) => x.display).join(", ") || "—"}
                </div>
              ))}
            </article>
          ))}
        </div>
      )}
    </div>
  );
}

function New() {
  const { t, lang, version, changed } = useApp();
  const [busy, run] = useBusy();
  const [question, setQuestion] = useState("");
  const [picked, setPicked] = useState([]);
  const docs = useLoad(() => api.call("docs_list", { limit: 200 }), [version]);
  const create = () => run("c", async () => {
    const r = await api.call("kafka_dossier", { question, doc_ids: picked.length ? picked : undefined, lang, detail: "summary" });
    changed();
    window.location.hash = `#/expedientes/${r.id}`;
  });
  return (
    <form className="k-hoja" onSubmit={(e) => { e.preventDefault(); create(); }}>
      <h1>{t("dos_new")}</h1>
      <Field label={t("dos_question")}><input className="h-campo" value={question} maxLength={400} onChange={(e) => setQuestion(e.target.value)} placeholder={t("dos_question_ph")} /></Field>
      <div className="h-dato k-alto"><span>{t("nav_papers")}</span><div><DocPicker docs={docs.data?.documents || []} picked={picked} setPicked={setPicked} /><span className="k-t3">{picked.length ? t(picked.length === 1 ? "paper_1" : "papers_n", { n: picked.length }) : t("dos_pick_hint")}</span></div></div>
      <Busy type="submit" className="h-btn h-btn-1" busy={busy.c} disabled={question.trim().length < 3}>{t("dos_create")}</Busy>
    </form>
  );
}

export default function Expedientes({ param, query }) {
  const { t, version } = useApp();
  const { data, error } = useLoad(() => api.call("kafka_dossier_status", {}), [version]);
  const items = data?.dossiers || [];
  const view = query.get("ver") || "";
  const id = param || (view ? "" : items[0]?.id || "");
  const side = (
    <>
      <SideGroup title={t("nav_dossiers")}>
        {items.map((s) => <SideRow key={s.id} href={`#/expedientes/${s.id}`} here={s.id === id} n={s.state === "fresh" ? s.sources.length : t(`dos_state_${s.state}`)} alert={s.state === "missing"} data-hoard-thing={`hoard://kafka/dossier/${s.id}`} data-hoard-title={s.question} title={s.question}>{s.question}</SideRow>)}
        {data && !items.length && <p className="k-t3 px-2">{t("dos_empty")}</p>}
      </SideGroup>
      <SideGroup>
        <SideRow href="#/expedientes?ver=comparar" here={view === "comparar"} icon="comparar">{t("dos_diff")}</SideRow>
        <SideRow href="#/documentos?entregas=1" icon="enviar">{t("deliveries")}</SideRow>
      </SideGroup>
    </>
  );
  return (
    <Frame title={t("nav_dossiers")} side={side} status={data ? t(items.length === 1 ? "dossier_1" : "dossiers_n", { n: items.length }) : ""} tools={<>
      <span className="h-crece" /><a className={`h-btn ${view === "nuevo" || (data && !items.length) ? "" : "h-btn-1"}`} href="#/expedientes?ver=nuevo"><Icon16 n="mas" />{t("dos_new")}</a>
    </>}>
      {error && <div className="k-hoja"><ErrorBox error={error} /></div>}
      {view === "comparar" ? <Diff /> : view === "nuevo" || (data && !id) ? <New /> : id ? <Detail key={id} id={id} query={query} /> : null}
    </Frame>
  );
}
