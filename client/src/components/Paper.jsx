import React, { useEffect, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import FamilyLinks from "./FamilyLinks.jsx";
import { useArrival } from "./FamilyArrival.jsx";
import { Icon16 } from "./kit.jsx";
import PageFinder, { MarkedPage } from "./PageFinder.jsx";

const PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation";

// The paper itself: its page as it was scanned or printed, or the text it carries, with a finder that boxes what it finds.
export default function Paper({ doc, pages, initialPage = 0, family, request, children }) {
  const { t, lang } = useApp();
  const [hit, setHit] = useState(null);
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
  const slides = doc.mime === PPTX;
  return (
    <section aria-label={t("preview")} ref={target} tabIndex={-1} className="space-y-3">
      <PageFinder doc={doc} page={page} initialPage={initialPage} request={request} failed={failed} onSelect={(next) => { setHit(next); if (next) setPage(next.page); }} />
      <div className="k-fila-c">
        {total > 1 && <>
          <button type="button" className="h-btn h-btn-i" disabled={page <= 1} onClick={() => setPage(page - 1)} aria-label={t(slides ? "prev_slide" : "prev_page")}><Icon16 n="atras" /></button>
          <button type="button" className="h-btn h-btn-i" disabled={page >= total} onClick={() => setPage(page + 1)} aria-label={t(slides ? "next_slide" : "next_page")}><Icon16 n="sigue" /></button>
          <span className="k-t2">{t(slides ? "slide_of" : "page_of", { n: page, total })}</span>
        </>}
        <span className="h-crece" />
        {children}
        {doc.has_file && <a className="h-btn h-btn-0" href={api.fileUrl(doc.id) + (doc.mime === "application/pdf" ? `#page=${page}` : "")} target="_blank" rel="noopener noreferrer"><Icon16 n="fuera" />{t("open_original")}</a>}
      </div>
      <div className="k-papel">
        {visual && !failed
          ? <MarkedPage url={api.pageUrl(doc.id, page)} alt={t("page_alt", { n: page })} boxes={hit?.page === page ? hit.boxes : []} onError={() => setFailed(true)} />
          : <FamilyLinks as="div" key={`text/${page}/${text}`} lang={lang} className="k-lectura">{text || t(slides ? "no_text_slide" : "no_text")}</FamilyLinks>}
      </div>
      {visual && text && (
        <details>
          <summary className="k-t2">{t("read_text")}</summary>
          <FamilyLinks as="div" key={`ocr/${page}/${text}`} lang={lang} className="k-mono mt-2" style={{ whiteSpace: "pre-wrap" }}>{text}</FamilyLinks>
        </details>
      )}
    </section>
  );
}
