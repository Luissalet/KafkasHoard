import React from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { SideGroup, SideRow } from "./Frame.jsx";
import { Icon16, MenuButton } from "./kit.jsx";
import { useLoad } from "./ui.jsx";

export const docsHref = (values) => {
  const query = new URLSearchParams(Object.entries(values).filter(([, v]) => v));
  return query.size ? `#/documentos?${query}` : "#/documentos";
};
export const deadlinesHref = ({ text = "", filter = "", ver = "" } = {}) => {
  if (!text && !filter) return ver ? `#/?ver=${ver}` : "#/";
  const query = new URLSearchParams({ buscarPlazos: "1" });
  if (text) query.set("qPlazos", text);
  if (filter && filter !== "all") query.set("estadoPlazos", filter);
  return `#/?${query}`;
};

function Saved() {
  const { t, version, notify, toastError, changed } = useApp();
  const { data } = useLoad(async () => {
    const [docs, dls] = await Promise.all(["documents", "deadlines"].map((area) => api.call("search_presets_list", { area })));
    return [...docs.searches.map((s) => ({ ...s, href: docsHref(s.parameters) })), ...dls.searches.map((s) => ({ ...s, href: deadlinesHref(s.parameters) }))];
  }, [version]);
  if (!data?.length) return null;
  const items = (s) => [
    { label: t("copy_link"), icon: "copiar", run: () => navigator.clipboard.writeText(new URL(s.href, window.location.href).href).then(() => notify(t("copied")), () => notify(t("copy_failed"), "error")) },
    { label: t("remove"), icon: "papelera", danger: true, run: () => api.call("search_preset_remove", { id: s.id }).then(changed, toastError) },
  ];
  return (
    <SideGroup title={t("saved_searches")}>
      {data.map((s) => <div key={s.id} className="k-con-menu"><SideRow href={s.href} icon="buscar" here={window.location.hash === s.href}>{s.name}</SideRow><MenuButton label={`${t("more")}, ${s.name}`} items={items(s)} /></div>)}
    </SideGroup>
  );
}

// Everything the papers divide into, with how many there are of each.
export default function PapersSide({ here, kind = "", tag = "" }) {
  const { t, dash } = useApp();
  const n = dash?.counts || {};
  const len = (rows) => (dash ? (rows || []).length : null);
  const kinds = dash?.facets?.kinds || [];
  const tags = dash?.facets?.tags || [];
  return (
    <>
      <SideGroup title={t("nav_deadlines")}>
        <SideRow href="#/" here={here === "pending"} n={n.deadlines_open}>{t("v_pending")}</SideRow>
        <SideRow href="#/?ver=vencidos" here={here === "vencidos"} n={n.overdue} alert>{t("g_overdue")}</SideRow>
        <SideRow href="#/?ver=semana" here={here === "semana"} n={len(dash?.week)}>{t("g_week")}</SideRow>
        <SideRow href="#/?ver=mes" here={here === "mes"} n={len(dash?.month)}>{t("g_month")}</SideRow>
        <SideRow href="#/?ver=despues" here={here === "despues"} n={len(dash?.later)}>{t("g_later")}</SideRow>
        <SideRow href="#/?ver=cerrados" here={here === "cerrados"}>{t("v_closed")}</SideRow>
      </SideGroup>
      <SideGroup title={t("nav_papers")}>
        <SideRow href="#/documentos" here={here === "docs" && !kind && !tag} n={n.documents}>{t("all")}</SideRow>
        <SideRow href="#/revision" here={here === "review"} n={dash ? (n.review || 0) + (n.mails_review || 0) : null}>{t("needs_review")}</SideRow>
        <SideRow href="#/escritos" here={here === "letters"} n={n.letters}>{t("letters")}</SideRow>
        <SideRow href="#/documentos?state=archived" here={here === "archived"} n={n.archived}>{t("v_archived")}</SideRow>
      </SideGroup>
      {kinds.length > 1 && <SideGroup title={t("kind")}>{kinds.map((k) => <SideRow key={k.kind} href={docsHref({ kind: k.kind })} here={here === "docs" && kind === k.kind} n={k.n}>{t(`kind_${k.kind}`)}</SideRow>)}</SideGroup>}
      {tags.length > 0 && <SideGroup title={t("tags")}>{tags.map((x) => <SideRow key={x.tag} href={docsHref({ tag: x.tag })} here={here === "docs" && tag.toLowerCase() === x.tag.toLowerCase()} n={x.n}>{x.tag}</SideRow>)}</SideGroup>}
      <Saved />
      <SideGroup title={t("family_group")}>
        <SideRow href="#/documentos?familia=1" here={here === "fam_search"}>{t("fam_search")}</SideRow>
        <SideRow href="#/documentos?entregas=1" here={here === "deliveries"}>{t("deliveries")}</SideRow>
      </SideGroup>
    </>
  );
}
