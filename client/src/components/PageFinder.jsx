import React, { useEffect, useRef, useState } from "react";
import { useApp } from "../context.js";
import { api } from "../api.js";
import { ErrorBox } from "./ui.jsx";

// Keep the submitted phrase out of the address, browser history and storage.
let pending;
export function rememberMatch(id, snippet) {
  pending = snippet?.page && { id, page: snippet.page, text: snippet.query || snippet.snippet?.match(/\*\*(.+?)\*\*/)?.[1] };
}

export function previewMatch(id, page) {
  const match = pending;
  pending = null;
  return match && match.id === id && match.page === page ? match.text : "";
}

export function MarkedPage({ url, alt, boxes = [], onError }) {
  return (
    <div className="relative">
      <img src={url} alt={alt} className="block rounded-md border" style={{ borderColor: "var(--line)", background: "#fff", width: "100%" }} onError={onError} />
      {boxes.map(([l, t, r, b], i) => <span aria-hidden="true" key={i} style={{
        position: "absolute", pointerEvents: "none", left: l * 100 + "%", top: t * 100 + "%",
        width: (r - l) * 100 + "%", height: (b - t) * 100 + "%", outline: "2px solid #bb6200", background: "#ffcb413d"
      }} />)}
    </div>
  );
}

function Crop({ url, boxes, rotation = 0, label }) {
  // The image and viewBox share page coordinates. No screenshot is persisted.
  const [size, setSize] = useState(null);
  useEffect(() => {
    const image = new Image();
    image.onload = () => setSize({ width: image.naturalWidth, height: image.naturalHeight });
    image.src = url;
    return () => { image.onload = null; };
  }, [url]);
  if (!size) return null;
  const { width, height } = size;
  const sideways = rotation % 180 !== 0;
  const px = sideways ? 0.028 : 0.1;
  const py = sideways ? 0.1 : 0.028;
  const l = Math.max(0, Math.min(...boxes.map(b => b[0])) - px);
  const t = Math.max(0, Math.min(...boxes.map(b => b[1])) - py);
  const r = Math.min(1, Math.max(...boxes.map(b => b[2])) + px);
  const b = Math.min(1, Math.max(...boxes.map(b => b[3])) + py);
  const cx = (l + r) * width / 2, cy = (t + b) * height / 2;
  const w = sideways ? (b - t) * height : (r - l) * width;
  const h = sideways ? (r - l) * width : (b - t) * height;
  return (
    <svg role="img" aria-label={label} data-testid="citation-crop" className="rounded-md"
      style={{ background: "white", width: "100%", maxHeight: 180 }}
      viewBox={[cx - w / 2, cy - h / 2, w, h].join(" ")}>
      <g transform={`rotate(${-rotation} ${cx} ${cy})`}>
        <image href={url} width={width} height={height} />
        {boxes.map(([x, y, x2, y2], i) =>
          <rect key={i} x={x * width} y={y * height} width={(x2 - x) * width} height={(y2 - y) * height}
            stroke="#bb6200" strokeWidth="1.5" vectorEffect="non-scaling-stroke" fill="#ffcb413d" />)}
      </g>
    </svg>
  );
}

export default function PageFinder({ doc, page, initialPage, request, onSelect, failed }) {
  const { t } = useApp();
  const [text, setText] = useState("");
  const [result, setResult] = useState(null);
  const [index, setIndex] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const target = useRef(null);
  const sequence = useRef(0);
  const active = result?.matches[index];
  const context = Array.from(active?.context || "");

  function clear(value) {
    sequence.current++;
    setBusy(false);
    setResult(null);
    setText(value);
    setError(null);
    onSelect(null);
  }

  async function find(value, onlyPage, offset = 0, last = false) {
    const token = ++sequence.current;
    setError(null);
    setBusy(true);
    try {
      const data = await api.call("doc_locate", { doc: doc.id, page: onlyPage, query: value.trim(), offset });
      if (token !== sequence.current) return;
      // A previously started backend reports unknown tools as HTTP 200.
      if (!Array.isArray(data?.matches)) throw new Error(t("locate_unavailable"));
      const i = last ? Math.max(0, data.matches.length - 1) : 0;
      setResult({ ...data, onlyPage });
      setIndex(i);
      onSelect(data.matches[i] || null);
    } catch (e) {
      if (token === sequence.current) setError(e);
    } finally {
      if (token === sequence.current) setBusy(false);
    }
  }

  useEffect(() => {
    const timer = setTimeout(() => {
      const value = request?.text || previewMatch(doc.id, initialPage);
      if (value) {
        const phrase = value.trim().slice(0, 300);
        clear(phrase);
        const citedPage = request?.page || initialPage;
        if (citedPage) onSelect({ page: citedPage, boxes: [] });
        if (phrase) find(phrase, citedPage);
        target.current?.scrollIntoView({ block: "center" });
      }
    }, 0);
    return () => { clearTimeout(timer); sequence.current++; };
  }, [doc.id, request, initialPage]);

  function step(delta) {
    const next = index + delta;
    if (next < 0) return find(text, result.onlyPage, Math.max(0, result.offset - 12), true);
    if (next === result.matches.length) return find(text, result.onlyPage, result.next_offset);
    setIndex(next);
    onSelect(result.matches[next]);
  }

  return (
    <div ref={target} className="panel panel-tight space-y-2" data-testid="doc-locate">
      <form className="flex items-center gap-2" onSubmit={(e) => { e.preventDefault(); if (text.trim()) find(text); }}>
        <input type="search" className="field min-w-0 flex-1" aria-label={t("locate_prompt")} placeholder={t("locate_prompt")}
          maxLength={300} value={text} onChange={(e) => clear(e.target.value)} />
        <button type="submit" className="btn btn-sm" disabled={busy || !text.trim()}>{t("locate_all")}</button>
      </form>
      <ErrorBox error={error} />
      {busy && <p className="help" role="status">{t("locate_busy")}</p>}
      {!busy && result && !active && <p className="help" role="status">{t(result.onlyPage ? "locate_none_page" : "locate_none")}</p>}
      {active && (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <span className="help mr-auto" role="status">{t(result.onlyPage ? "locate_page_count" : "locate_count",
              { n: result.offset + index + 1, total: result.total, page: active.page })}</span>
            <button type="button" className="btn btn-sm" aria-label={t("locate_prev")} disabled={busy || result.offset + index === 0} onClick={() => step(-1)}>←</button>
            <button type="button" className="btn btn-sm" aria-label={t("locate_next")} disabled={busy || result.offset + index + 1 === result.total} onClick={() => step(1)}>→</button>
          </div>
          {active.page !== page ? <button className="btn btn-sm" type="button" onClick={() => onSelect(active)}>{t("locate_return", { page: active.page })}</button>
            : active.boxes.length && !failed ? <Crop key={page} url={api.pageUrl(doc.id, page)} boxes={active.boxes} rotation={active.rotation} label={t("locate_crop", { page })} />
            : <p className="help">{t("locate_text")}</p>}
          <p className="text-sm wrap-anywhere">{context.slice(0, active.start).join("")}<mark>{context.slice(active.start, active.end).join("")}</mark>{context.slice(active.end).join("")}</p>
        </>
      )}
    </div>
  );
}
