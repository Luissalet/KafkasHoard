import React, { useEffect, useRef, useState } from "react";
import { useApp } from "../context.js";
import { loadFamilyLinks } from "./FamilyLinks.jsx";

const ELEMENT_SRC = "/api/family/related.js";
let loading = null;

function loadRelatedElement() {
  if (!loading) loading = import(/* @vite-ignore */ ELEMENT_SRC).catch(() => { loading = null; });
  return loading;
}

export default function FamilyRelated({ docId, title, lang, isPrivate, onCount }) {
  const { t } = useApp();
  const element = useRef(null);
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const node = element.current;
    let timer;
    let links;
    const opening = new Set();
    const update = (event) => {
      clearTimeout(timer);
      setSlow(false);
      const { state } = event.detail;
      const root = node.shadowRoot;
      const anchors = [...(root?.querySelectorAll("a[data-uri]") || [])];
      // The bundled element's state event has no result or error details yet.
      const result = event.detail.result || node._data;
      for (const anchor of anchors) {
        anchor.href = anchor.dataset.uri;
        const entry = result?.items?.find((item) => item.uri === anchor.dataset.uri);
        if (entry?.locator) anchor.dataset.hoardLocator = entry.locator;
      }
      if (state === "unavailable") {
        const note = root?.querySelector(".note");
        if (note) note.textContent = t(result?.reason === "memory_unavailable" ? "family_stopped" : "family_error");
      }
      onCount(state === "ready" || state === "empty" ? anchors.length : null);
      if (state === "loading") timer = setTimeout(() => setSlow(true), 1500);
    };
    const open = async (event) => {
      const anchor = event.composedPath().find((part) => part instanceof HTMLAnchorElement && part.dataset.uri);
      if (!anchor || (event.type === "auxclick" && event.button !== 1)) return;
      event.preventDefault();
      event.stopPropagation();
      if (opening.has(anchor)) return;
      opening.add(anchor);
      try {
        const module = await loadFamilyLinks();
        if (!module || !node.isConnected || !anchor.isConnected) return;
        links ||= module.enhance(node, { lang, describe: false, fallback: "tab" });
        anchor.dataset.hoardUri = anchor.dataset.uri;
        await links.open(anchor, { tab: event.ctrlKey || event.metaKey || event.button === 1 });
      } finally {
        opening.delete(anchor);
      }
    };
    node.addEventListener("hoard-related-state", update);
    node.addEventListener("click", open, true);
    node.addEventListener("auxclick", open, true);
    loadRelatedElement();
    return () => {
      clearTimeout(timer);
      links?.disconnect();
      node.removeEventListener("hoard-related-state", update);
      node.removeEventListener("click", open, true);
      node.removeEventListener("auxclick", open, true);
    };
  }, [lang, onCount, t]);
  return (
    <>
      {slow && <p className="help" role="status">{t("family_slow")}</p>}
      <hoard-related ref={element} uri={`hoard://kafka/document/${encodeURIComponent(docId)}`}
        item-title={isPrivate ? undefined : title} lang={lang} limit="6"
        data-private={isPrivate ? "" : undefined} private-label={t("family_private")} />
    </>
  );
}
