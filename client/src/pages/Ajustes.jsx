import React, { useEffect, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import Frame, { SideGroup, SideRow } from "../components/Frame.jsx";
import { Icon16 } from "../components/kit.jsx";
import { Busy, Chip, ErrorBox, Field, Rel, Section, Switch, useBusy, useLoad } from "../components/ui.jsx";
import { duration, rel, shortClock } from "../format.js";
import { CHANNELS, DEADLINE_KINDS, REGIONS, SEVERITIES } from "../meta.js";

const CHANNEL_SECRETS = {
  telegram: [
    { name: "TELEGRAM_TOKEN", label: "telegram_token", secret: true },
    { name: "TELEGRAM_CHAT_ID", label: "telegram_chat_id" },
  ],
  ntfy: [
    { name: "NTFY_TOPIC", label: "ntfy_topic", secret: true },
    { name: "NTFY_TOKEN", label: "ntfy_token", secret: true },
  ],
  email: [
    { name: "SMTP_HOST", label: "smtp_host", placeholder: "smtp.ejemplo.com" },
    { name: "SMTP_PORT", label: "smtp_port", placeholder: "587" },
    { name: "SMTP_USER", label: "smtp_user", secret: true },
    { name: "SMTP_PASSWORD", label: "smtp_password", secret: true },
    { name: "SMTP_FROM", label: "smtp_from" },
    { name: "SMTP_TO", label: "smtp_to" },
  ],
};

// A group of settings with one Save button. fields: [{ key, type: text|number|switch|select, label, hint, options:[[value,label]] }]
function SettingsForm({ fields, settings, onSaved, children }) {
  const { t, notify } = useApp();
  const [busy, run] = useBusy();
  const original = (f) => settings[f.key] ?? "";
  const [draft, setDraft] = useState(() => Object.fromEntries(fields.map((f) => [f.key, original(f)])));
  useEffect(() => setDraft(Object.fromEntries(fields.map((f) => [f.key, original(f)]))), [settings]); // eslint-disable-line react-hooks/exhaustive-deps
  const dirty = fields.filter((f) => String(draft[f.key]) !== String(original(f)));
  const set = (key, value) => setDraft((d) => ({ ...d, [key]: value }));
  const save = (e) => {
    e.preventDefault();
    if (!dirty.length) return;
    run("save", async () => {
      await api.call("settings_set", { values: Object.fromEntries(dirty.map((f) => [f.key, String(draft[f.key])])) });
      notify(t("saved"));
      await onSaved();
    });
  };
  return (
    <form className="space-y-3" onSubmit={save} noValidate>
      <div className="k-campos">
        {fields.map((f) => (
          <div key={f.key} >
            {f.type === "switch" ? (
              <Field label={f.label} hint={f.hint}><Switch checked={draft[f.key] === "1"} onChange={(v) => set(f.key, v ? "1" : "0")} label={f.label} /></Field>
            ) : (
              <Field label={f.label} hint={f.hint}>
                {f.type === "select" ? (
                  <select className="h-sel" value={draft[f.key]} onChange={(e) => set(f.key, e.target.value)}>
                    {f.options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                  </select>
                ) : f.type === "lines" ? (
                  <textarea className="h-campo" rows={2} value={draft[f.key]} onChange={(e) => set(f.key, e.target.value)} />
                ) : (
                  <input className="h-campo" type={f.type === "number" ? "number" : "text"} min={f.type === "number" ? 0 : undefined} value={draft[f.key]} onChange={(e) => set(f.key, e.target.value)} placeholder={f.placeholder || ""} />
                )}
              </Field>
            )}
          </div>
        ))}
      </div>
      {children}
      <Busy type="submit" className="h-btn" busy={busy.save} disabled={!dirty.length}>{t("save")}</Busy>
    </form>
  );
}

// Write-only credentials: the backend only says whether each is set, where from and a masked value.
function SecretsForm({ fields, secrets, onSaved, extra }) {
  const { t, notify, confirm } = useApp();
  const [busy, run] = useBusy();
  const [draft, setDraft] = useState({});
  const dirty = fields.filter((f) => (draft[f.name] || "") !== "");
  const set = (name, value) => setDraft((d) => ({ ...d, [name]: value }));
  const save = (e) => {
    e.preventDefault();
    if (!dirty.length) return;
    run("save", async () => {
      for (const f of dirty) await api.call("secret_set", { name: f.name, value: draft[f.name].trim() });
      notify(t("secrets_saved"));
      setDraft({});
      await onSaved();
    });
  };
  const remove = async (f) => {
    const ok = await confirm({ title: t("remove_secret"), message: t("remove_secret_msg", { name: t(f.label) }), confirmLabel: t("remove") });
    if (!ok) return;
    run(`rm-${f.name}`, async () => {
      await api.call("secret_set", { name: f.name, value: "" });
      notify(t("secret_removed"));
      await onSaved();
    });
  };
  return (
    <form className="space-y-3" onSubmit={save} noValidate autoComplete="off">
      <div className="k-campos">
        {fields.map((f) => {
          const s = secrets[f.name] || {};
          return (
            <div key={f.name} className="space-y-1">
              <Field label={t(f.label)}>
                <input className="h-campo" type={f.secret ? "password" : "text"} autoComplete="new-password" value={draft[f.name] || ""} onChange={(e) => set(f.name, e.target.value)}
                  placeholder={s.configured ? `${t("configured")}${s.value ? ` ${s.value}` : ""}` : f.placeholder || ""} />
              </Field>
              <div className="flex flex-wrap items-center gap-1.5">
                <Chip className={s.configured ? "h-ins-ok" : "h-ins-on"}>{s.configured ? t("configured") : t("not_configured")}</Chip>
                {s.configured && s.source && <Chip title={t("secret_source")}>{s.source}</Chip>}
                {s.configured && s.source === "settings" && <button type="button" className="k-link text-[11.5px]" onClick={() => remove(f)}>{t("remove")}</button>}
              </div>
            </div>
          );
        })}
      </div>
      {extra}
      <Busy type="submit" className="h-btn" busy={busy.save} disabled={!dirty.length}>{t("save")}</Busy>
    </form>
  );
}

function ChannelCard({ channel, info, secrets, settings, onChanged }) {
  const { t, notify, toastError } = useApp();
  const [busy, run] = useBusy();
  const [result, setResult] = useState(null);
  const setSetting = (key, value) => run(key, async () => {
    await api.call("settings_set", { values: { [key]: value } });
    notify(t("saved"));
    await onChanged();
  });
  const enabled = settings[`notify.${channel}.enabled`] === "1";
  const severity = settings[`notify.${channel}.min_severity`] || "low";
  const test = () => run("test", async () => setResult(await api.call("notify_test", { channel })));
  const findChat = () => run("chat", async () => {
    const r = await api.call("telegram_find_chat_id");
    if (r.ok) { notify(t("chat_found", { id: r.chat_id })); await onChanged(); } else toastError(new Error(r.error || t("chat_not_found")));
  });
  const fields = CHANNEL_SECRETS[channel];
  return (
    <article className="space-y-3" aria-label={t(`ch_${channel}`)}>
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="h-crece" title={t(`ch_${channel}_hint`)}>{t(`ch_${channel}`)}</h3>
        <Chip className={info?.configured ? "h-ins-ok" : "h-ins-on"}>{info?.configured ? t("configured") : t("not_configured")}</Chip>
        <label className="ml-auto inline-flex items-center gap-2">
          <span className="h-sub">{enabled ? t("enabled") : t("disabled")}</span>
          <Switch checked={enabled} disabled={busy[`notify.${channel}.enabled`]} onChange={(v) => setSetting(`notify.${channel}.enabled`, v ? "1" : "0")} label={`${t("enabled")}: ${t(`ch_${channel}`)}`} />
        </label>
      </div>
      {info?.detail && !info.configured && <p className="h-sub" style={{ overflowWrap: "anywhere" }}>{info.detail}</p>}
      <div className="flex flex-wrap items-end gap-3">
        <label className="block">
          <span className="k-et">{t("min_severity")}</span>
          <select className="h-sel" style={{ width: "auto" }} value={severity} onChange={(e) => setSetting(`notify.${channel}.min_severity`, e.target.value)}>
            {SEVERITIES.map((s) => <option key={s} value={s}>{t(`sev_${s}`)}</option>)}
          </select>
        </label>
        <Busy className="h-btn" busy={busy.test} onClick={test}>{t("test")}</Busy>
        {channel === "telegram" && <Busy className="h-btn" busy={busy.chat} onClick={findChat}>{t("find_chat")}</Busy>}
        {result && <span className={`chip ${result.ok ? "h-ins-ok" : "h-ins-x"}`} role="status" style={{ whiteSpace: "normal" }}>{result.ok ? t("test_ok") : `${t("test_failed")}: ${result.error || ""}`}</span>}
      </div>
      {channel === "telegram" && <p className="h-sub">{t("telegram_help")}</p>}
      {channel === "ntfy" && (
        <SettingsForm fields={[{ key: "notify.ntfy.server", type: "text", label: t("ntfy_server"), placeholder: "https://ntfy.sh" }]} settings={settings} onSaved={onChanged} />
      )}
      {channel === "email" && (
        <Field label={t("email_backend")} hint={t("email_backend_hint")}>
          <select className="h-sel" style={{ maxWidth: 320 }} value={settings["notify.email.backend"] || "auto"} onChange={(e) => setSetting("notify.email.backend", e.target.value)}>
            {["auto", "faustus", "smtp"].map((b) => <option key={b} value={b}>{t(`backend_${b}`)}</option>)}
          </select>
        </Field>
      )}
      {fields && (
        <details open={!info?.configured}>
          <summary className="font-semibold">{t("credentials")}</summary>
          <div className="mt-2"><SecretsForm fields={fields} secrets={secrets} onSaved={onChanged} /></div>
        </details>
      )}
    </article>
  );
}


function Folders({ status, onChanged }) {
  const { t, lang, notify, confirm, changed } = useApp();
  const [busy, run] = useBusy();
  const [path, setPath] = useState("");
  const folders = status?.folders || [];
  const add = (e) => {
    e.preventDefault();
    if (!path.trim()) return;
    run("add", async () => { await api.call("folder_add", { path: path.trim() }); setPath(""); notify(t("folder_added")); await onChanged(); });
  };
  const remove = async (f) => {
    const ok = await confirm({ title: t("folder_remove"), message: t("folder_remove_msg", { path: f.path }), confirmLabel: t("remove") });
    if (!ok) return;
    run(`rm-${f.path}`, async () => { await api.call("folder_remove", { path: f.path }); notify(t("folder_removed")); await onChanged(); });
  };
  const scan = () => run("scan", async () => {
    const r = await api.call("folder_scan");
    notify(t("folder_scan_result", { n: r.new_documents ?? 0 }) + (r.errors?.length ? `, ${r.errors.length} ${t("errors")}` : ""));
    changed();
    await onChanged();
  });
  return (
    <div className="space-y-3">
      <p className="h-sub">{t("folders_help")}</p>
      <ul className="m-0 list-none space-y-1.5 p-0">
        {folders.map((f) => (
          <li key={f.path} className="flex flex-wrap items-center gap-2">
            <Icon16 n="carpeta" />
            <span className="k-mono min-w-0 flex-1">{f.path}</span>
            {f.inbox && <Chip className="">{t("inbox")}</Chip>}
            {!f.exists && <Chip className="h-ins-x">{t("folder_missing")}</Chip>}
            {!f.inbox && <Busy className="h-btn" busy={busy[`rm-${f.path}`]} onClick={() => remove(f)}>{t("remove")}</Busy>}
          </li>
        ))}
      </ul>
      <form className="flex flex-wrap items-end gap-2" onSubmit={add} noValidate>
        <Field label={t("folder_path")} className="min-w-[260px] flex-1"><input className="h-campo" value={path} onChange={(e) => setPath(e.target.value)} placeholder={t("folder_ph")} /></Field>
        <Busy type="submit" className="h-btn h-btn-1" busy={busy.add} disabled={!path.trim()}>{t("folder_add")}</Busy>
        <Busy type="button" className="h-btn" busy={busy.scan} onClick={scan}>{t("scan_folders")}</Busy>
      </form>
      {status?.last_folder_scan_ts && <p className="k-t3">{t("last_scan")}: {rel(status.last_folder_scan_ts, lang)}</p>}
    </div>
  );
}

function useMailScan(onDone) {
  const { t, notify, toastError, changed } = useApp();
  const [busy, run] = useBusy();
  const scan = (args = {}) => run("scan", async () => {
    const r = await api.call("mail_scan", args);
    if (!r || r.ok === false) toastError(new Error((r && r.error) || t("scan_failed")));
    else notify([t("scan_result", { n: r.messages ?? 0, d: r.documents_created ?? 0 }), r.maybe ? t("scan_maybe", { n: r.maybe }) : ""].filter(Boolean).join(". "));
    changed();
    await onDone?.(r);
  });
  return [busy.scan, scan];
}

function MailBox({ status, settings, reload }) {
  const { t, lang } = useApp();
  const [days, setDays] = useState("");
  const [scanning, scan] = useMailScan(reload);
  const m = status?.mail || {};
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <Chip className="">{t("mail_reading_from")}: {t(`mail_src_${m.source || "faustus"}`)}</Chip>
        {m.source !== "hub" && <Chip className={m.faustus_dir ? "h-ins-ok" : "h-ins-on"}>{m.faustus_dir ? t("faustus_found") : t("faustus_not_found")}</Chip>}
        {m.last_scan_ts ? <span className="h-sub">{t("last_scan")}: {shortClock(m.last_scan_ts, lang)}</span> : <span className="h-sub">{t("never_scanned")}</span>}
        {m.last_error && <Chip className="h-ins-x" title={m.last_error}>{m.last_error.slice(0, 80)}</Chip>}
      </div>
      <SettingsForm settings={settings} onSaved={reload} fields={[
        { key: "mail.enabled", type: "switch", label: t("mail_enabled"), wide: true },
        { key: "mail.source", type: "select", label: t("mail_source"), options: ["auto", "hub", "faustus"].map((v) => [v, t(`mail_src_${v}`)]), wide: true },
        { key: "mail.faustus_dir", type: "text", label: t("faustus_folder"), wide: true },
        { key: "mail.faustus_owner", type: "text", label: t("faustus_owner"), hint: t("faustus_owner_hint") },
        { key: "mail.interval_min", type: "number", label: t("mail_interval"), hint: t("minutes") },
        { key: "mail.window_days", type: "number", label: t("mail_window"), },
        { key: "mail.first_days", type: "number", label: t("mail_first"), },
        { key: "folders.interval_min", type: "number", label: t("folders_interval"), hint: t("minutes") },
      ]} />
      <div className="flex flex-wrap items-end gap-2">
        <Busy className="h-btn" busy={scanning} onClick={() => scan({})}>{t("read_mail_now")}</Busy>
        <Field label={t("search_back")} className="w-36"><input className="h-campo" type="number" min="1" max="730" value={days} onChange={(e) => setDays(e.target.value)} placeholder="90" /></Field>
        <Busy className="h-btn" busy={scanning} disabled={!days} onClick={() => scan({ since_days: Number(days) })}>{t("search_back_go")}</Busy>
      </div>
    </div>
  );
}

function Reminders({ settings, reload }) {
  const { t } = useApp();
  const kindFields = DEADLINE_KINDS.map((k) => ({ key: `remind.${k}`, type: "text", label: t(`dk_${k}`), placeholder: "30, 7, 0" }));
  return (
    <div className="space-y-3">
      <p className="h-sub">{t("reminders_help")}</p>
      <SettingsForm settings={settings} onSaved={reload} fields={kindFields} />
      
      <SettingsForm settings={settings} onSaved={reload} fields={[
        { key: "notify.night_from", type: "number", label: t("night_from"), hint: t("night_hint") },
        { key: "notify.night_to", type: "number", label: t("night_to"), hint: t("night_hint") },
        { key: "notify.night_high", type: "switch", label: t("night_high"), hint: t("night_high_hint"), wide: true },
      ]} />
    </div>
  );
}

const Seg = ({ label, options, value, onPick, busy, hint, ...rest }) => (
  <Field as="div" label={label} hint={hint}>
    <span {...rest}><span className="h-seg" role="group" aria-label={label}>{options.map(([v, text, title]) => <button key={v} type="button" title={title} disabled={busy} aria-pressed={String(value) === String(v)} onClick={() => onPick(v)}>{text}</button>)}</span></span>
  </Field>
);

function Reading({ status, settings, reload }) {
  const { t, notify } = useApp();
  const [busy, run] = useBusy();
  const ocr = status?.ocr || {};
  const llm = status?.llm || {};
  const phileas = status?.phileas || {};
  const setOcr = (key, values) => run(key, async () => { await api.call("ocr_engine", values); notify(t("saved")); await reload(); });
  const sync = () => run("sync", async () => {
    const r = await api.call("phileas_sync");
    if (r.ok) notify(t("phileas_synced", { n: r.created ?? 0, l: r.linked ?? 0 })); else notify(r.error || r.reason || t("phileas_failed"), "error");
    await reload();
  });
  const ready = Object.entries(ocr.backends || {}).filter(([, b]) => b.available).map(([name]) => name);
  return (
    <>
      <Section id="sec-ocr" title={t("ocr_section")}>
        <Seg data-testid="ocr-engine" label={t("ocr_engine")} busy={busy.engine} value={ocr.engine} onPick={(engine) => setOcr("engine", { engine })}
          options={["auto", "indra", "current"].map((e) => [e, t(`ocr_engine_${e}`), t(`ocr_engine_${e}_hint`)])} hint={ocr.available ? t("ocr_ready", { list: ready.join(", ") }) : t("ocr_help")} />
        {ocr.report?.used && <div className="h-dato"><span>{t("ocr_last")}</span><span data-testid="ocr-report" className="wrap-anywhere">{ocr.report.used}{ocr.report.fallback ? `. ${t("ocr_report_fallback", { why: ocr.report.reason })}` : ""}</span></div>}
        <Seg data-testid="ocr-device" label={t("ocr_device")} busy={busy.device} value={ocr.device_setting || "cpu"} onPick={(device) => setOcr("device", { device })} options={["cpu", "gpu"].map((d) => [d, t(`ocr_device_${d}`), t("ocr_device_hint")])} hint={ocr.device_note} />
        <Seg label={t("ocr_workers")} busy={busy.workers} value={ocr.workers ?? 4} onPick={(workers) => setOcr("workers", { workers })} options={[0, 2, 4, 8].map((n) => [n, n === 0 ? t("ocr_workers_none") : n, t("ocr_device_hint")])} />
      </Section>
      <Section id="sec-rules" title={t("rules_section")}>
        <SettingsForm settings={settings} onSaved={reload} fields={[
          { key: "extract.llm", type: "select", label: t("model_mode"), hint: llm.mode === "off" ? "" : llm.available?.ok ? t("model_ready") : llm.available?.detail || t("model_unavailable"), options: [["auto", t("model_auto")], ["off", t("off")]] },
          { key: "warranty.years", type: "number", label: t("warranty_default"), hint: t("warranty_default_hint") },
          { key: "warranty.least", type: "number", label: t("warranty_least"), hint: t("warranty_least_hint") },
          { key: "calendar.region", type: "select", label: t("region"), hint: t("region_hint"), options: REGIONS.map((r) => [r, t(`region_${r || "none"}`)]) },
          { key: "calendar.extra_holidays", type: "text", label: t("extra_holidays"), placeholder: "2026-12-24, 2026-12-31" },
          { key: "prices.alert_pct", type: "number", label: t("price_alert"), hint: t("price_alert_hint") },
          { key: "prices.bills", type: "switch", label: t("price_bills") },
        ]} />
      </Section>
      <Section id="sec-links" title={t("links_section")} actions={<Busy className="h-btn h-btn-s" busy={busy.sync} onClick={sync}>{t("phileas_sync")}</Busy>}>
        {phileas.last_error && <p className="h-error">{phileas.last_error}</p>}
        <SettingsForm settings={settings} onSaved={reload} fields={[
          { key: "links.phileas", type: "switch", label: t("phileas_enabled"), hint: t("phileas_help") },
          { key: "links.ledger", type: "switch", label: t("ledger_enabled"), hint: t("ledger_help") },
          { key: "minutes.me", type: "text", label: t("minutes_me"), hint: t("minutes_me_hint") },
        ]} />
      </Section>
    </>
  );
}

function Runs() {
  const { t, notify } = useApp();
  const [busy, run] = useBusy();
  const { data, error, reload } = useLoad(() => api.call("runs_list", { limit: 30 }), []);
  const runs = data?.runs || [];
  const housekeeping = () => run("hk", async () => { await api.call("housekeeping_run"); notify(t("housekeeping_done")); await reload(); });
  return (
    <Section id="sec-runs" title={t("runs_title")} actions={<><button type="button" className="h-btn" onClick={reload}>{t("reload")}</button><Busy className="h-btn" busy={busy.hk} onClick={housekeeping} title={t("housekeeping_hint")}>{t("housekeeping")}</Busy></>}>
      <ErrorBox error={error} />
      {runs.length === 0 ? <div className="h-vacio">{t("runs_empty")}</div> : (
        <div className="overflow-x-auto">
          <table className="h-tabla k-suelta">
            <thead><tr><th>{t("time")}</th><th>{t("kind")}</th><th>{t("result")}</th><th className="h-num">{t("duration")}</th><th>{t("detail")}</th></tr></thead>
            <tbody>
              {runs.map((r) => (
                <tr key={r.id}>
                  <td className="whitespace-nowrap"><Rel ts={r.ts} /></td>
                  <td>{t(`run_${r.kind}`) === `run_${r.kind}` ? r.kind : t(`run_${r.kind}`)}{r.ref ? <span className="h-sub k-mono"> {r.ref}</span> : null}</td>
                  <td><Chip className={r.ok ? "h-ins-ok" : "h-ins-x"}>{r.ok ? t("ok") : t("failed")}</Chip></td>
                  <td className="h-num">{duration(r.duration_ms)}</td>
                  <td style={{ overflowWrap: "anywhere", minWidth: 180 }}>{r.detail}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Section>
  );
}

const PARTS = ["me", "folders", "mail", "reading", "reminders", "notify", "workshop", "general", "runs"];

export default function Ajustes({ query }) {
  const { t, lang, setLang, theme, setTheme, refreshDash } = useApp();
  const status = useLoad(() => api.call("kafka_status"), []);
  const notifyStatus = useLoad(() => api.call("notify_status"), []);
  const data = status.data;
  const part = PARTS.includes(query.get("s")) ? query.get("s") : "me";
  const [channel, setChannel] = useState("hub");
  const reload = async () => { await Promise.all([status.reload(), notifyStatus.reload()]); refreshDash(); };
  const settings = data?.settings || {};
  const channels = notifyStatus.data?.channels || data?.channels || {};
  const title = part === "runs" ? t("runs_title") : t(`set_${part}`);
  const seg = (label, options, value, set) => <div className="h-dato"><span>{label}</span><div><div className="h-seg" role="group" aria-label={label}>{options.map(([v, text]) => <button key={v} type="button" aria-pressed={value === v} onClick={() => set(v)}>{text}</button>)}</div></div></div>;
  return (
    <Frame title={t("nav_settings")} side={<SideGroup title={t("nav_settings")}>{PARTS.map((p) => <SideRow key={p} href={`#/ajustes?s=${p}`} here={p === part}>{p === "runs" ? t("runs_title") : t(`set_${p}`)}</SideRow>)}</SideGroup>}>
      <div className="k-hoja k-ancho">
        <h1>{title}</h1>
        {status.error && <ErrorBox error={status.error} />}
        {!data ? !status.error && <i className="h-esq block" aria-busy="true" style={{ width: "50%" }} /> : <>
          {part === "me" && <SettingsForm settings={settings} onSaved={reload} fields={[["name", "your_name"], ["id", "your_id"], ["address", "address"], ["email", "email"], ["phone", "phone"]].map(([k, label]) => ({ key: `me.${k}`, type: k === "address" ? "lines" : "text", label: t(label) }))} />}
          {part === "folders" && <Folders status={data} onChanged={reload} />}
          {part === "mail" && <MailBox status={data} settings={settings} reload={reload} />}
          {part === "reading" && <Reading status={data} settings={settings} reload={reload} />}
          {part === "reminders" && <Reminders settings={settings} reload={reload} />}
          {part === "workshop" && <SettingsForm settings={settings} onSaved={reload} fields={[
            { key: "workshop.dir", type: "text", label: t("tl_workshop_dir"), hint: t("tl_workshop_dir_hint") },
            { key: "printcraft.cli", type: "text", label: t("printcraft_cli"), hint: t("printcraft_cli_hint") },
          ]} />}
          {part === "notify" && <>
            <SettingsForm settings={settings} onSaved={reload} fields={[
              { key: "notify.via", type: "select", label: t("notify_via"), hint: data.notify?.effective === "hub" ? t("via_now_hub") : t("via_now_own"), options: ["auto", "hub", "own"].map((v) => [v, t(`via_${v}`)]) },
            ]} />
            <ErrorBox error={notifyStatus.error} />
            <div className="h-tabs" role="tablist" aria-label={t("set_notify")}>{CHANNELS.map((c) => <button key={c} type="button" role="tab" aria-selected={c === channel} onClick={() => setChannel(c)}>{t(`ch_${c}`)}</button>)}</div>
            <ChannelCard key={channel} channel={channel} info={channels[channel]} secrets={data.secrets || {}} settings={settings} onChanged={reload} />
          </>}
          {part === "general" && <>
            {seg(t("language_label"), [["es", "Español"], ["en", "English"]], lang, setLang)}
            {seg(t("theme"), [["dark", t("theme_dark")], ["light", t("theme_light")]], theme, setTheme)}
            <SettingsForm settings={settings} onSaved={reload} fields={[{ key: "scheduler.paused", type: "switch", label: t("scheduler_paused"), hint: t("scheduler_paused_hint") }]} />
          </>}
          {part === "runs" && <Runs />}
        </>}
      </div>
    </Frame>
  );
}
