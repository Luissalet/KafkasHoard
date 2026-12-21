import React, { useEffect, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { clock, plainTitle } from "../format.js";
import Frame from "../components/Frame.jsx";
import { Icon16 } from "../components/kit.jsx";
import { Busy, ErrorBox, Field, Section, useBusy, useLoad } from "../components/ui.jsx";

// Rewrite the paragraphs of a filed PDF, put pages in and turn them. The original stays; each run leaves a new copy.
export default function EditorPdf({ side, status, docId }) {
  const { t, lang, version, notify } = useApp();
  const available = !!status?.available;
  const docs = useLoad(() => api.call("docs_list", { limit: 200 }), [version]);
  const pdfs = (docs.data?.documents || []).filter((d) => d.mime === "application/pdf");
  const [picked, setPicked] = useState(docId || "");
  const ref = picked || pdfs[0]?.id || "";
  const doc = pdfs.find((d) => d.id === ref);
  const [page, setPage] = useState(1);
  const [texts, setTexts] = useState({});           // "page/paragraph" -> new text
  const [insert, setInsert] = useState({ path: "", at: "2" });
  const [turn, setTurn] = useState({ pages: "", degrees: "90" });
  const [filter, setFilter] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [busy, run] = useBusy();
  useEffect(() => { setTexts({}); setPage(1); setResult(null); setError(null); }, [ref]);
  const paragraphs = useLoad(() => (available && ref ? api.call("pdf_text_paragraphs", { doc: ref, page }) : Promise.resolve(null)), [available, ref, page]);
  const revisions = useLoad(() => (ref ? api.call("pdf_artifacts", { doc: ref }) : Promise.resolve(null)), [ref, result]);
  const catalog = useLoad(() => (filter ? api.call("pdf_catalog", {}) : Promise.resolve(null)), [!!filter]);
  const edits = Object.entries(texts);
  const total = Math.max(1, doc?.pages || 1);
  const apply = (event) => {
    event.preventDefault();
    run("go", async () => {
      setError(null);
      try {
        const actions = edits.map(([key, text]) => { const [p, n] = key.split("/").map(Number); return { tool: "text_edit", arguments: { page: p, paragraph: n, text } }; });
        const pages = turn.pages.split(/[;,\s]+/).filter(Boolean).map(Number);
        if (pages.some((n) => !Number.isInteger(n) || n < 1)) throw new Error(t("pc_pages_invalid"));
        if (pages.length) actions.push({ tool: "page_rotate", arguments: { pages, degrees: Number(turn.degrees) } });
        if (insert.path.trim()) actions.push({ tool: "page_insert_file", arguments: { path: insert.path.trim(), at: Math.max(1, Number(insert.at) || 1) } });
        setResult(await api.call("pdf_workflow", { doc: ref, actions }));
        setTexts({}); setTurn({ pages: "", degrees: "90" }); setInsert({ path: "", at: "2" });
        notify(t("pc_saved"));
      } catch (e) { setError(e); }
    });
  };
  const list = paragraphs.data?.paragraphs || [];
  const ready = edits.length > 0 || turn.pages.trim() || insert.path.trim();
  const found = filter ? (catalog.data?.tools || []).filter((x) => `${x.name} ${x.description}`.toLowerCase().includes(filter.toLowerCase())).slice(0, 40) : [];
  const files = [...(result?.artifacts || []), ...(revisions.data?.artifacts || [])].filter((x, i, all) => all.findIndex((y) => y.artifact_id === x.artifact_id) === i);
  const inspector = (
    <form className="contents" onSubmit={apply} noValidate>
      <div className="k-insp-cab"><h2>{t("changes")}</h2></div>
      <div className="h-rueda"><div className="k-insp">
        {edits.length ? <div>{edits.map(([key, text]) => <div key={key} className="k-con-menu"><button type="button" className="h-fila" onClick={() => setPage(Number(key.split("/")[0]))}><small>{t("family_page", { n: key.split("/")[0] })}</small><span className="h-crece">{text || t("empty_value")}</span></button>
          <button type="button" className="h-btn h-btn-0 h-btn-i" aria-label={t("undo")} onClick={() => setTexts((now) => { const next = { ...now }; delete next[key]; return next; })}><Icon16 n="deshacer" size={14} /></button></div>)}</div> : <p className="k-t3">{t("no_text_changes")}</p>}
        <Section id="sec-turn" title={t("turn_pages")}>
          <Field label={t("tl_pages")}><input className="h-campo" value={turn.pages} placeholder="1, 3" onChange={(e) => setTurn({ ...turn, pages: e.target.value })} /></Field>
          <Field label={t("tl_degrees")}><select className="h-sel" value={turn.degrees} onChange={(e) => setTurn({ ...turn, degrees: e.target.value })}><option value="90">90°</option><option value="180">180°</option><option value="270">270°</option></select></Field>
        </Section>
        <Section id="sec-insert" title={t("insert_pdf")}>
          <Field label={t("file")}><input className="h-campo" value={insert.path} placeholder={"C:\\Papeles\\anexo.pdf"} onChange={(e) => setInsert({ ...insert, path: e.target.value })} /></Field>
          <Field label={t("insert_at")}><input className="h-campo" type="number" min="1" value={insert.at} onChange={(e) => setInsert({ ...insert, at: e.target.value })} /></Field>
        </Section>
        <ErrorBox error={error} />
        {files.length > 0 && <Section id="sec-copies" title={t("copies")}>{files.map((x) => <a key={x.artifact_id} className="h-fila no-underline" href={api.workshopFileUrl(x.path)} title={x.path}><Icon16 n="documento" /><span className="h-crece">{x.path.split(/[\\/]/).pop()}</span><small>{x.created_ts ? clock(x.created_ts, lang) : ""}</small></a>)}</Section>}
        <Section id="sec-catalog" title={t("engine_tools")}>
          <input className="h-campo" type="search" value={filter} placeholder={t("engine_tools_ph")} aria-label={t("engine_tools_ph")} onChange={(e) => setFilter(e.target.value)} />
          {found.map((x) => <details key={x.name} className="k-junto"><summary>{x.name}</summary><p className="k-porque">{x.description}</p><pre className="k-mono" style={{ whiteSpace: "pre-wrap" }}>{JSON.stringify(x.input_schema?.properties || {}, null, 1)}</pre></details>)}
        </Section>
      </div></div>
      <div className="k-pie"><span className="h-crece" /><Busy type="submit" className="h-btn h-btn-1" busy={busy.go} disabled={!available || !ref || !ready}>{t("save_copy")}</Busy></div>
    </form>
  );
  return (
    <Frame title={t("pc_title")} side={side} className="k-taller" inspector={inspector} inspectorLabel={t("changes")} tools={<>
      <h1 className="k-sr">{t("pc_title")}</h1>
      <select className="h-sel" style={{ maxWidth: 360 }} value={ref} aria-label={t("paper")} onChange={(e) => setPicked(e.target.value)}>{pdfs.map((d) => <option key={d.id} value={d.id}>{plainTitle(d.title)}</option>)}</select>
      <button type="button" className="h-btn h-btn-i" disabled={page <= 1} aria-label={t("prev_page")} onClick={() => setPage(page - 1)}><Icon16 n="atras" /></button>
      <button type="button" className="h-btn h-btn-i" disabled={page >= total} aria-label={t("next_page")} onClick={() => setPage(page + 1)}><Icon16 n="sigue" /></button>
      <span className="k-t2">{t("page_of", { n: page, total })}</span></>}
      notice={status && !available && <div className="h-aviso"><span className="h-crece">{t("pc_unavailable")}</span></div>}>
      <div className="k-editor">
        {ref && <div className="k-papel"><img src={api.pageUrl(ref, page)} alt={t("page_alt", { n: page })} /></div>}
        <div className="space-y-2">
          {paragraphs.error && <ErrorBox error={paragraphs.error} />}
          {list.map((x, i) => { const n = x.paragraph ?? x.number ?? i + 1; const key = `${page}/${n}`; return (
            <textarea key={key} className="h-campo" aria-label={t("paragraph_n", { n })} rows={Math.min(8, Math.max(1, Math.ceil((texts[key] ?? x.text).length / 58)))} value={texts[key] ?? x.text}
              onChange={(e) => setTexts((now) => { const next = { ...now }; if (e.target.value === x.text) delete next[key]; else next[key] = e.target.value; return next; })} />); })}
          {available && paragraphs.data && !list.length && <p className="k-t3">{t("no_paragraphs")}</p>}
        </div>
      </div>
    </Frame>
  );
}
