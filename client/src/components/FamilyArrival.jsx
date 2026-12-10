import React, { useEffect, useRef, useState } from "react";
import { useApp } from "../context.js";
import { ErrorBox } from "./ui.jsx";

export function useArrival(active, key) {
  const ref = useRef(null);
  useEffect(() => {
    const node = ref.current;
    if (!active || !node) return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    node.dataset.hoardArrived = "";
    node.focus({ preventScroll: true });
    node.scrollIntoView({ block: "center", behavior: reduced ? "instant" : "smooth" });
    const timer = setTimeout(() => { delete node.dataset.hoardArrived; }, 4000);
    return () => { clearTimeout(timer); delete node.dataset.hoardArrived; };
  }, [active, key]);
  return ref;
}

export function ArrivalNotice({ active, title }) {
  const { t } = useApp();
  const [message, setMessage] = useState("");
  useEffect(() => {
    const timer = setTimeout(() => setMessage(active ? t("family_arrived", { title }) : ""), 0);
    return () => clearTimeout(timer);
  }, [active, title, t]);
  return <span className="sr-only" role="status">{message}</span>;
}

export function FamilyAddress({ kind, id }) {
  const { t, notify, toastError } = useApp();
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(`hoard://kafka/${kind}/${encodeURIComponent(id)}`);
      notify(t("family_copied"));
    } catch (error) {
      toastError(error);
    }
  };
  return <button type="button" className="btn btn-sm" onClick={copy}>{t("family_copy")}</button>;
}

export function ItemError({ error, back, label, retry }) {
  const { t } = useApp();
  const missing = error?.code === "not_found" || error?.status === 404;
  const ref = useArrival(missing, back);
  if (!error) return null;
  return (
    <div className="space-y-3">
      {missing ? <h1 ref={ref} tabIndex={-1}>{t("family_missing")}</h1> : <ErrorBox error={error} />}
      <a href={back} className="btn btn-sm">{label}</a>
      {!missing && <button className="btn btn-sm ml-2" onClick={retry}>{t("retry")}</button>}
    </div>
  );
}
