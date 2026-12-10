import React, { useEffect, useRef } from "react";

// «Family links»: every hoard://app/type/id written in the text under this box becomes a link «app · title» that
// opens the exact place in the app that owns it. The script is the shared one, served by this app's own server
// (/api/family/uri-links.js); the server relays the opening to the hub with the app's token.
// Callers give the box a `key` that changes with its text, so React never updates a text node the script has split.
const SCRIPT_SRC = ["", "api", "family", "uri-links.js"].join("/");
let loading = null;
export function loadFamilyLinks() {
  if (!loading) loading = import(/* @vite-ignore */ SCRIPT_SRC).catch(() => { loading = null; return null; });
  return loading;
}

export const hasFamilyUri = (text) => String(text || "").includes("hoard://");

export function localLink(value, origin = window.location.origin) {
  if (!value) return null;
  try {
    const url = new URL(value, origin);
    if (!["http:", "https:"].includes(url.protocol) || url.username || url.password) return null;
    const loopback = ["localhost", "[::1]"].includes(url.hostname) || /^127\.(?:\d{1,3}\.){2}\d{1,3}$/.test(url.hostname);
    return url.origin === origin || loopback ? url.href : null;
  } catch {
    return null;
  }
}

export default function FamilyLinks({ as: Tag = "div", lang, children, ...rest }) {
  const ref = useRef(null);
  useEffect(() => {
    let handle = null;
    let gone = false;
    if (!hasFamilyUri(ref.current?.textContent)) return;
    loadFamilyLinks().then((mod) => {
      if (gone || !ref.current || !mod || typeof mod.enhance !== "function") return;
      handle = mod.enhance(ref.current, { lang: lang === "en" ? "en" : "es" });
    });
    return () => { gone = true; handle?.disconnect?.(); };
  }, [lang]);
  return <Tag ref={ref} {...rest}>{children}</Tag>;
}
