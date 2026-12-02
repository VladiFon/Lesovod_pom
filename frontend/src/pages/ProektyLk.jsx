import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, API_BASE_URL } from "../api/client.js";
import { useToast } from "../components/Toast.jsx";
import AuthImage from "../components/AuthImage.jsx";
import Modal from "../components/Modal.jsx";
import { openScreen } from "../nav.js";

/**
 * ┬лЁЯУР ╨Я╤А╨╛╨╡╨║╤В╤Л┬╗ (╨Т╨╗╨░╨┤, 12.11.2026) тАФ ╨┐╤А╨╛╨╡╨║╤В╤Л ╨╗╨╡╤Б╨╜╤Л╤Е ╨║╤Г╨╗╤М╤В╤Г╤А, ╨┐╤А╨╕╨╗. 5 ╨║
 * ╨Я╨╛╨╗╨╛╨╢╨╡╨╜╨╕╤О ╨╛ ╨┐╨╛╤А╤П╨┤╨║╨╡ ╨Ы╨Т ╨╕ ╨Ы╨а. ╨Я╤А╨╛╨╡╨║╤В╤Л ╤Б╨╛╤Б╤В╨░╨▓╨╗╤П╤О╤В╤Б╤П ╨▓ ╨Р╨а╨Ь ╨Ы╨Т ╨╕ ╤Б╨╛╤Е╤А╨░╨╜╤П╤О╤В╤Б╤П
 * ╨▓ Word (.doc) тАФ ╨╖╨┤╨╡╤Б╤М ╨╛╨╜╨╕ ╨╖╨░╨│╤А╤Г╨╢╨░╤О╤В╤Б╤П ╨┐╨░╤З╨║╨╛╨╣ (╨┐╤А╨╡╨┤╨┐╤А╨╛╤Б╨╝╨╛╤В╤А тЖТ ┬л╨Ч╨░╨╜╨╡╤Б╤В╨╕┬╗,
 * ╨┐╨╛╨▓╤В╨╛╤А╨╜╨░╤П ╨╖╨░╨│╤А╤Г╨╖╨║╨░ ╨▒╨╡╨╖ ╨┤╤Г╨▒╨╗╨╡╨╣), ╨┐╤А╨╕╨▓╤П╨╖╤Л╨▓╨░╤О╤В╤Б╤П ╨║ ╨┤╨╡╨╗╤П╨╜╨║╨╡ ╨╕ ╨┐╤А╨╛╨▓╨╡╤А╤П╤О╤В╤Б╤П ╨┐╨╛
 * ╨╜╨╛╤А╨╝╨░╨╝ (╨│╤Г╤Б╤В╨╛╤В╨░ ╨┐╨╛ ╨в╨Ы╨г, ╤А╨░╨╖╨╝╨╡╤Й╨╡╨╜╨╕╨╡ ╨┐╨╛ ╨в╨Ъ╨Я 667). ╨Ш╤Б╤Е╨╛╨┤╨╜╤Л╨╣ ╤Д╨░╨╣╨╗ ╨╕ ╨┐╨╗╨░╨╜
 * ╤Г╤З╨░╤Б╤В╨║╨░ ╤Е╤А╨░╨╜╤П╤В╤Б╤П ╨▓ ╨▒╨░╨╖╨╡ тАФ ╨┐╨╡╤А╨╡╨┐╨╡╤З╨░╤В╨░╤В╤М, ╨╡╤Б╨╗╨╕ ╨▒╤Г╨╝╨░╨│╨░ ╨┐╨╛╤В╨╡╤А╤П╨╡╤В╤Б╤П.
 * ╨б╨╡╤А╨▓╨╡╤А: routers/lk_proekty.py, ╨╗╨╛╨│╨╕╨║╨░ тАФ app/lk_proekt.py.
 */

const C = { pine: "var(--color-pine)", line: "var(--color-border)", muted: "var(--color-muted-2)", sun: "var(--c-gold-soft)", danger: "var(--color-error)", ok: "var(--color-mint-soft)" };
const btn = { background: C.pine, color: "#fff", borderRadius: 8, padding: "8px 14px", fontWeight: 700, fontSize: 13 };
const btn2 = { border: `1px solid ${C.line}`, background: "var(--color-surface)", borderRadius: 8, padding: "6px 10px", fontSize: 13 };
const karta = { background: "var(--color-surface)", border: `1px solid ${C.line}`, borderRadius: 12, padding: 14 };
const STATUSY = [
  ["proekt", "╨Я╤А╨╛╨╡╨║╤В"],
  ["utverzhden", "╨г╤В╨▓╨╡╤А╨╢╨┤╤С╨╜"],
  ["posazhen", "╨Я╨╛╤Б╨░╨╢╨╡╨╜╨╛"],
  ["prinyat", "╨Я╤А╨╕╨╜╤П╤В (╤В╨╡╤Е╨┐╤А╨╕╤С╨╝╨║╨░)"],
  ["otmenen", "╨Ю╤В╨╝╨╡╨╜╤С╨╜"],
];
const statusTekst = Object.fromEntries(STATUSY);
const tys = (n) => (n == null ? "тАФ" : Math.round(n).toLocaleString("ru-RU"));

async function skachat(path, imya) {
  const token = localStorage.getItem("lesovod_token");
  const res = await fetch(`${API_BASE_URL}${path}`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  if (!res.ok) throw new Error(`╨Ю╤И╨╕╨▒╨║╨░ ╤Б╨╡╤А╨▓╨╡╤А╨░ (${res.status})`);
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = imya;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

function Proverki({ spisok }) {
  if (!spisok || spisok.length === 0) return null;
  return (
    <ul className="flex flex-col gap-1 text-sm">
      {spisok.map((x, i) => (
        <li key={i} style={{ color: x.uroven === "oshibka" ? C.danger : x.uroven === "ok" ? C.pine : "var(--color-ink)" }}>
          {x.uroven === "oshibka" ? "тЫФ " : x.uroven === "ok" ? "тЬЕ " : "тЪа "}
          {x.tekst}
        </li>
      ))}
    </ul>
  );
}

const shema = (porody) =>
  (porody || []).map((x) => `${x.poroda} ${x.mezhduryade}├Ч${x.shag}`).filter((v, i, a) => a.indexOf(v) === i).join(", ");

export default function ProektyLk() {
  const toast = useToast();
  const [spisok, setSpisok] = useState(null);
  const [god, setGod] = useState("");
  const [status, setStatus] = useState("");
  const [vybran, setVybran] = useState(null);
  const [importOpen, setImportOpen] = useState(false);
  const [potr, setPotr] = useState(null);
  const oshibka = (title) => (e) => toast.show({ tone: "danger", title, description: e.message });

  const load = useCallback(async () => {
    try {
      setSpisok(await api.get("/lk-proekty", { god: god || undefined, status: status || undefined }));
    } catch (e) {
      oshibka("╨Я╤А╨╛╨╡╨║╤В╤Л ╨╜╨╡ ╨╖╨░╨│╤А╤Г╨╖╨╕╨╗╨╕╤Б╤М")(e);
      setSpisok([]);
    }
  }, [god, status]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { load(); }, [load]);

  const gody = useMemo(() => {
    const s = new Set((spisok || []).map((x) => x.god).filter(Boolean));
    const t = new Date().getFullYear();
    [t, t + 1].forEach((g) => s.add(g));
    return [...s].sort((a, b) => b - a);
  }, [spisok]);

  useEffect(() => {
    api.get("/lk-proekty/potrebnost", { god: god || undefined }).then(setPotr).catch(() => setPotr(null));
  }, [god, spisok]);

  const itog = useMemo(() => {
    const s = (spisok || []).filter((x) => x.status !== "otmenen");
    return { n: s.length, ga: s.reduce((a, x) => a + (x.ploshad || 0), 0), sht: s.reduce((a, x) => a + (x.vsego || 0), 0) };
  }, [spisok]);

  return (
    <div className="p-[18px] flex flex-col gap-[14px]">
      <div style={karta} className="flex flex-wrap items-center gap-3">
        <button style={btn} onClick={() => setImportOpen(true)}>тмЖ ╨Ч╨░╨│╤А╤Г╨╖╨╕╤В╤М ╨┐╤А╨╛╨╡╨║╤В╤Л ╨╕╨╖ ╨Р╨а╨Ь ╨Ы╨Т</button>
        <select value={god} onChange={(e) => setGod(e.target.value)} className="border border-border rounded-[8px] px-2 h-9">
          <option value="">╨Т╤Б╨╡ ╨│╨╛╨┤╤Л</option>
          {gody.map((g) => <option key={g} value={g}>{g}</option>)}
        </select>
        <select value={status} onChange={(e) => setStatus(e.target.value)} className="border border-border rounded-[8px] px-2 h-9">
          <option value="">╨Т╤Б╨╡ ╤Б╤В╨░╤В╤Г╤Б╤Л</option>
          {STATUSY.map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <span className="text-sm" style={{ color: C.muted }}>
          {itog.n} ╨┐╤А╨╛╨╡╨║╤В(╨╛╨▓) ┬╖ {itog.ga.toFixed(1)} ╨│╨░ ┬╖ {tys(itog.sht)} ╤И╤В. ╨┐╨╛╤Б╨░╨┤╨╛╤З╨╜╨╛╨│╨╛ ╨╝╨░╤В╨╡╤А╨╕╨░╨╗╨░
        </span>
      </div>

      <div className="flex flex-wrap gap-[14px] items-start">
        <div style={{ ...karta, flex: "2 1 560px", padding: 0, overflowX: "auto" }}>
          {spisok === null ? (
            <div className="p-5 text-sm" style={{ color: C.muted }}>╨Ч╨░╨│╤А╤Г╨╖╨║╨░тАж</div>
          ) : spisok.length === 0 ? (
            <div className="p-6 text-sm" style={{ color: C.muted }}>
              ╨Я╤А╨╛╨╡╨║╤В╨╛╨▓ ╨┐╨╛╨║╨░ ╨╜╨╡╤В. ╨Э╨░╨╢╨╝╨╕╤В╨╡ ┬лтмЖ ╨Ч╨░╨│╤А╤Г╨╖╨╕╤В╤М ╨┐╤А╨╛╨╡╨║╤В╤Л ╨╕╨╖ ╨Р╨а╨Ь ╨Ы╨Т┬╗ ╨╕ ╨▓╤Л╨▒╨╡╤А╨╕╤В╨╡ ╤Д╨░╨╣╨╗╤Л ╨┐╤А╨╛╨╡╨║╤В╨╛╨▓ (.doc ╨╕╨╗╨╕ .docx) тАФ ╨╝╨╛╨╢╨╜╨╛ ╤Б╤А╨░╨╖╤Г ╨┐╨░╤З╨║╨╛╨╣.
            </div>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left" style={{ color: C.muted, borderBottom: `1px solid ${C.line}` }}>
                  {["╨б╨╡╨╖╨╛╨╜", "╨Ъ╨▓.", "╨Т╤Л╨┤╨╡╨╗╤Л", "╨У╨░", "╨в╨Ы╨г", "╨б╤Е╨╡╨╝╨░ ╤Б╨╝╨╡╤И╨╡╨╜╨╕╤П", "╨а╨░╨╖╨╝╨╡╤Й╨╡╨╜╨╕╨╡", "╤И╤В./╨│╨░", "╨Т╤Б╨╡╨│╨╛", "╨Ф╨╡╨╗╤П╨╜╨║╨░", "╨б╤В╨░╤В╤Г╤Б", ""].map((h) => (
                    <th key={h} className="px-2 py-2 font-semibold whitespace-nowrap">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {spisok.map((x) => (
                  <tr
                    key={x.id}
                    onClick={() => setVybran(x.id)}
                    className="cursor-pointer hover:bg-hover"
                    style={{ borderBottom: `1px solid ${C.line}`, background: vybran === x.id ? C.ok : undefined }}
                  >
                    <td className="px-2 py-2 whitespace-nowrap">{x.sezon} {x.god}</td>
                    <td className="px-2 py-2 font-bold">{x.kvartal}</td>
                    <td className="px-2 py-2">{x.vydely}</td>
                    <td className="px-2 py-2">{x.ploshad}</td>
                    <td className="px-2 py-2 whitespace-nowrap">{x.tlu}</td>
                    <td className="px-2 py-2">{x.shema_smesheniya}</td>
                    <td className="px-2 py-2 whitespace-nowrap">{shema(x.porody)}</td>
                    <td className="px-2 py-2">{tys(x.na_ga)}</td>
                    <td className="px-2 py-2">{tys(x.vsego)}</td>
                    <td className="px-2 py-2">{x.delyanka || <span style={{ color: C.muted }}>╨╜╨╡ ╨╜╨░╨╣╨┤╨╡╨╜╨░</span>}</td>
                    <td className="px-2 py-2 whitespace-nowrap">{x.status_tekst}</td>
                    <td className="px-2 py-2" title={(x.proverki || []).map((p) => p.tekst).join("\n")}>
                      {(x.proverki || []).some((p) => p.uroven === "oshibka") ? "тЫФ" : (x.proverki || []).length ? "тЪа" : ""}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div style={{ ...karta, flex: "1 1 280px" }}>
          <div className="font-bold mb-2">ЁЯМ▒ ╨Я╨╛╤Б╨░╨┤╨╛╤З╨╜╤Л╨╣ ╨╝╨░╤В╨╡╤А╨╕╨░╨╗{god ? ` ╨╜╨░ ${god}` : ""}</div>
          {!potr || potr.stroki.length === 0 ? (
            <div className="text-sm" style={{ color: C.muted }}>╨Я╨╛╤Б╤З╨╕╤В╨░╨╡╤В╤Б╤П ╨┐╨╛ ╨╖╨░╨│╤А╤Г╨╢╨╡╨╜╨╜╤Л╨╝ ╨┐╤А╨╛╨╡╨║╤В╨░╨╝.</div>
          ) : (
            <table className="w-full text-sm">
              <tbody>
                {potr.stroki.map((s, i) => (
                  <tr key={i} style={{ borderBottom: `1px solid ${C.line}` }}>
                    <td className="py-1 font-bold">{s.poroda}</td>
                    <td className="py-1">{s.material || "тАФ"}</td>
                    <td className="py-1 text-right">{tys(s.sht)} ╤И╤В.</td>
                  </tr>
                ))}
                <tr>
                  <td className="py-1 font-bold" colSpan={2}>╨Т╤Б╨╡╨│╨╛</td>
                  <td className="py-1 text-right font-bold">{tys(potr.vsego_sht)} ╤И╤В.</td>
                </tr>
              </tbody>
            </table>
          )}
          <div className="text-xs mt-2" style={{ color: C.muted }}>╨С╨╡╨╖ ╨╛╤В╨╝╨╡╨╜╤С╨╜╨╜╤Л╤Е ╨┐╤А╨╛╨╡╨║╤В╨╛╨▓. ╨н╤В╨╛ ╨╕ ╨╡╤Б╤В╤М ╨╖╨░╤П╨▓╨║╨░ ╨▓ ╨┐╨╕╤В╨╛╨╝╨╜╨╕╨║.</div>
        </div>
      </div>

      {vybran && <Kartochka key={vybran} pid={vybran} onChanged={load} onClose={() => setVybran(null)} />}
      {importOpen && <ImportModal onClose={() => setImportOpen(false)} onDone={() => { setImportOpen(false); load(); }} />}
    </div>
  );
}

function Pole({ n, label, value }) {
  if (value == null || value === "") return null;
  return (
    <div className="text-sm py-1" style={{ borderBottom: `1px dashed ${C.line}` }}>
      <span style={{ color: C.muted }}>{n ? `${n}. ` : ""}{label}: </span>
      <span>{value}</span>
    </div>
  );
}

function Kartochka({ pid, onChanged, onClose }) {
  const toast = useToast();
  const [p, setP] = useState(null);
  const oshibka = (title) => (e) => toast.show({ tone: "danger", title, description: e.message });
  const load = useCallback(() => api.get(`/lk-proekty/${pid}`).then(setP).catch(oshibka("╨Я╤А╨╛╨╡╨║╤В ╨╜╨╡ ╨╛╤В╨║╤А╤Л╨╗╤Б╤П")), [pid]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { load(); }, [load]);
  if (!p) return <div style={karta} className="text-sm">╨Ч╨░╨│╤А╤Г╨╖╨║╨░тАж</div>;
  const f = p.polya || {};
  const smenitStatus = async (s) => {
    try {
      setP(await api.put(`/lk-proekty/${pid}`, { status: s }));
      onChanged();
    } catch (e) { oshibka("╨б╤В╨░╤В╤Г╤Б ╨╜╨╡ ╤Б╨╝╨╡╨╜╨╕╨╗╤Б╤П")(e); }
  };
  const udalit = async () => {
    if (!window.confirm("╨г╨┤╨░╨╗╨╕╤В╤М ╨┐╤А╨╛╨╡╨║╤В ╨╕╨╖ ╨▒╨░╨╖╤Л? ╨д╨░╨╣╨╗ ╨▓ ╨Р╨а╨Ь ╨Ы╨Т ╨╛╤Б╤В╨░╨╜╨╡╤В╤Б╤П.")) return;
    try {
      await api.delete(`/lk-proekty/${pid}`);
      onChanged();
      onClose();
    } catch (e) { oshibka("╨Э╨╡ ╤Г╨┤╨░╨╗╨╕╨╗╨╛╤Б╤М")(e); }
  };
  const d = p.dopuski || {};
  return (
    <div style={karta} className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-3">
        <div className="text-lg font-bold">
          ╨Я╤А╨╛╨╡╨║╤В ╨╜╨░ {p.sezon} {p.god} ┬╖ ╨║╨▓. {p.kvartal} ╨▓╤Л╨┤. {p.vydely} ┬╖ {p.ploshad} ╨│╨░
        </div>
        <select value={p.status} onChange={(e) => smenitStatus(e.target.value)} className="border border-border rounded-[8px] px-2 h-9">
          {STATUSY.map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        {p.est_fail && (
          <button style={btn2} onClick={() => skachat(`/lk-proekty/${pid}/fail`, p.fail_imya || `proekt_${pid}.doc`).catch(oshibka("╨д╨░╨╣╨╗ ╨╜╨╡ ╤Б╨║╨░╤З╨░╨╗╤Б╤П"))}>
            ЁЯЦи ╨Ш╤Б╤Е╨╛╨┤╨╜╤Л╨╣ ╤Д╨░╨╣╨╗ ╨╕╨╖ ╨Р╨а╨Ь
          </button>
        )}
        {p.delyanka_id && (
          <button style={btn2} onClick={() => openScreen("plots", { d: p.delyanka_id })}>╨Ф╨╡╨╗╤П╨╜╨║╨░: {p.delyanka}</button>
        )}
        <button style={{ ...btn2, color: C.danger }} onClick={udalit}>╨г╨┤╨░╨╗╨╕╤В╤М</button>
        <button style={btn2} onClick={onClose} className="ml-auto">тЬХ</button>
      </div>
      <div className="text-sm" style={{ color: C.muted }}>{p.lesnichestvo} ┬╖ {p.leshoz || f.leshoz || ""} ┬╖ ╤Б╤В╨░╤В╤Г╤Б: {statusTekst[p.status]}</div>

      <div className="flex flex-wrap gap-4 items-start">
        {p.est_plan && (
          <div style={{ flex: "1 1 320px", maxWidth: 520 }}>
            <AuthImage path={`/lk-proekty/${pid}/plan`} caption={`╨Я╨╗╨░╨╜ ╤Г╤З╨░╤Б╤В╨║╨░ ╨Ь 1:10 000${f.plan_tekst ? ` ┬╖ ${f.plan_tekst}` : ""}`} />
          </div>
        )}
        <div style={{ flex: "1 1 320px" }} className="flex flex-col gap-2">
          <div className="font-bold">╨Я╤А╨╛╨▓╨╡╤А╨║╨░ ╨┐╨╛ ╨╜╨╛╤А╨╝╨░╨╝</div>
          <Proverki spisok={p.proverki} />
          {d.gustota_min && (
            <div className="text-sm p-2 rounded-[8px]" style={{ background: C.sun }}>
              <b>╨з╤В╨╛ ╨┐╤А╨╕╨╝╤Г╤В ╨╜╨░ ╤В╨╡╤Е╨┐╤А╨╕╤С╨╝╨║╨╡ (╨┐.56):</b> ╨│╤Г╤Б╤В╨╛╤В╨░ ╨╛╤В {tys(d.gustota_min)} ╨┤╨╛ {tys(d.gustota_max)} ╤И╤В./╨│╨░
              {d.mezhduryade_min ? `, ╨╝╨╡╨╢╨┤╤Г╤А╤П╨┤╤М╨╡ ${d.mezhduryade_min}тАУ${d.mezhduryade_max} ╨╝` : ""}; ╤Б╨┐╨╛╤Б╨╛╨▒ ╨╛╨▒╤А╨░╨▒╨╛╤В╨║╨╕ ╨┐╨╛╤З╨▓╤Л тАФ ╨║╨░╨║ ╨▓ ╨┐╤А╨╛╨╡╨║╤В╨╡.
            </div>
          )}
        </div>
      </div>

      <div>
        <div className="font-bold mb-1">╨Я╨╛╤Б╨░╨┤╨║╨░ ╨┐╨╛ ╨┐╨╛╤А╨╛╨┤╨░╨╝ (╨┐.14тАУ17)</div>
        <table className="text-sm">
          <thead>
            <tr style={{ color: C.muted }} className="text-left">
              {["╨Я╨╛╤А╨╛╨┤╨░", "╨а╤П╨┤╨╛╨▓", "╨Ь╨╡╨╢╨┤╤Г╤А╤П╨┤╤М╨╡ ├Ч ╤И╨░╨│, ╨╝", "╤И╤В./╨│╨░", "╨Т╤Б╨╡╨│╨╛, ╤И╤В.", "╨Ь╨░╤В╨╡╤А╨╕╨░╨╗"].map((h) => <th key={h} className="pr-4 py-1">{h}</th>)}
            </tr>
          </thead>
          <tbody>
            {(f.porody || []).map((x, i) => (
              <tr key={i}>
                <td className="pr-4 py-1 font-bold">{x.poroda}</td>
                <td className="pr-4 py-1">{x.ryadov ?? "тАФ"}</td>
                <td className="pr-4 py-1">{x.mezhduryade} ├Ч {x.shag}</td>
                <td className="pr-4 py-1">{tys(x.na_ga)}</td>
                <td className="pr-4 py-1">{tys(x.vsego)}</td>
                <td className="pr-4 py-1">{x.material}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="grid gap-x-6" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))" }}>
        <Pole n="2" label="╨Ъ╨░╤В╨╡╨│╨╛╤А╨╕╤П ╨┐╨╗╨╛╤Й╨░╨┤╨╕" value={f.kategoriya_t} />
        <Pole n="3" label="╨а╨╡╨╗╤М╨╡╤Д" value={f.relef} />
        <Pole n="4" label="╨Я╨╛╤З╨▓╨░" value={f.pochva} />
        <Pole n="5" label="╨Я╨╛╨║╤А╨╛╨▓" value={f.pokrov} />
        <Pole n="6" label="╨в╨╕╨┐ ╨╗╨╡╤Б╨░ / ╨в╨Ы╨г" value={f.tip_tlu_t} />
        <Pole n="7" label="╨Х╤Б╤В╨╡╤Б╤В╨▓╨╡╨╜╨╜╨╛╨╡ ╨▓╨╛╨╖╨╛╨▒╨╜╨╛╨▓╨╗╨╡╨╜╨╕╨╡" value={f.estestv} />
        <Pole n="8" label="╨Ы╨╡╤Б╨╛╨┐╨░╤В╨╛╨╗╨╛╨│╨╕╤П" value={f.lesopatologiya} />
        <Pole n="9" label="╨Ю╨▒╤А╨░╨▒╨╛╤В╨║╨░ ╨┐╨╛╤З╨▓╤Л" value={f.obrabotka} />
        <Pole n="10" label="╨а╨░╨╖╨╝╨╡╤Й╨╡╨╜╨╕╨╡ ╨▒╨╛╤А╨╛╨╖╨┤" value={f.razmeshchenie} />
        <Pole n="11" label="╨а╨╡╨║╨╛╨╜╤Б╤В╤А╤Г╨╕╤А╤Г╨╡╨╝╨╛╨╡ ╨╜╨░╤Б╨░╨╢╨┤╨╡╨╜╨╕╨╡" value={f.rekonstr_sostav} />
        <Pole n="12" label="╨б╨┐╨╛╤Б╨╛╨▒ ╤А╨╡╨║╨╛╨╜╤Б╤В╤А╤Г╨║╤Ж╨╕╨╕" value={f.rekonstr_sposob} />
        <Pole n="13" label="╨Ь╨╡╤В╨╛╨┤ ╨╕ ╤Б╨┐╨╛╤Б╨╛╨▒" value={f.metod} />
        <Pole n="15" label="╨б╤Е╨╡╨╝╨░ ╤Б╨╝╨╡╤И╨╡╨╜╨╕╤П" value={f.shema_smesheniya} />
        <Pole n="16" label="╨У╨╗╨░╨▓╨╜╨░╤П ╨┐╨╛╤А╨╛╨┤╨░" value={f.glavnaya_poroda} />
        <Pole n="18" label="╨Я╨╛╨┤╨│╨╛╤В╨╛╨▓╨║╨░" value={f.podgotovka} />
        <Pole n="19" label="╨г╤Е╨╛╨┤╤Л ╨┐╨╛ ╨│╨╛╨┤╨░╨╝" value={(f.uhody || []).map((u) => `${u.god} тАФ ${u.kolichestvo}`).join("; ") || f.uhody_t} />
        <Pole n="20" label="╨Я╤А╨╛╤В╨╕╨▓╨╛╨┐╨╛╨╢╨░╤А╨╜╤Л╨╡" value={f.protivopozhar} />
        <Pole n="21" label="╨У╨╛╨┤ ╨┐╨╡╤А╨╡╨▓╨╛╨┤╨░" value={f.god_perevoda} />
        <Pole n="22" label="╨Я╨╛╤В╤А╨╡╨▒╨╜╨╛╤Б╤В╤М" value={f.potrebnost?.posadka_tys ? `${f.potrebnost.posadka_tys_ga} ╤В╤Л╤Б. ╤И╤В./╨│╨░, ${f.potrebnost.posadka_tys} ╤В╤Л╤Б. ╤И╤В. ╨▓╤Б╨╡╨│╨╛` : ""} />
        <Pole label="╨б╨╛╤Б╤В╨░╨▓╨╕╨╗" value={[f.sostavil, f.data_sostavleniya].filter(Boolean).join(", ")} />
        <Pole label="╨б╨╛╨│╨╗╨░╤Б╨╛╨▓╨░╨╗" value={[f.soglasoval, f.data_soglasovaniya].filter(Boolean).join(", ")} />
        <Pole n="23" label="╨Ш╨╖╨╝╨╡╨╜╨╡╨╜╨╕╤П" value={f.izmeneniya} />
      </div>
      <div className="text-xs" style={{ color: C.muted }}>╨д╨░╨╣╨╗: {p.fail_imya || "тАФ"} ┬╖ ╨╖╨░╨│╤А╤Г╨╢╨╡╨╜ {p.created_at}{p.updated_at && p.updated_at !== p.created_at ? `, ╨╛╨▒╨╜╨╛╨▓╨╗╤С╨╜ ${p.updated_at}` : ""}</div>
    </div>
  );
}

function ImportModal({ onClose, onDone }) {
  const toast = useToast();
  const vvod = useRef(null);
  const [faily, setFaily] = useState([]);
  const [plan, setPlan] = useState(null);
  const [propustit, setPropustit] = useState({});
  const [idet, setIdet] = useState(false);
  const fd = (extra) => {
    const x = new FormData();
    faily.forEach((f) => x.append("files", f));
    Object.entries(extra || {}).forEach(([k, v]) => x.append(k, v));
    return x;
  };
  const vybrat = async (spisok) => {
    const arr = [...spisok];
    setFaily(arr);
    setPlan(null);
    if (!arr.length) return;
    setIdet(true);
    try {
      const x = new FormData();
      arr.forEach((f) => x.append("files", f));
      const pl = await api.upload("/lk-proekty/import/preview", x);
      setPlan(pl);
      setPropustit(Object.fromEntries(pl.stroki.filter((s) => s.deystvie === "propustit").map((s) => [s.fail, true])));
    } catch (e) {
      toast.show({ tone: "danger", title: "╨д╨░╨╣╨╗╤Л ╨╜╨╡ ╤А╨░╨╖╨╛╨▒╤А╨░╨╗╨╕╤Б╤М", description: e.message });
    } finally { setIdet(false); }
  };
  const zanesti = async () => {
    setIdet(true);
    try {
      const r = await api.upload("/lk-proekty/import/apply", fd({ propustit: JSON.stringify(Object.keys(propustit).filter((k) => propustit[k])) }));
      toast.show({ tone: "success", title: `╨Ч╨░╨╜╨╡╤Б╨╡╨╜╨╛: ╨╜╨╛╨▓╤Л╤Е ${r.sozdano.length}, ╨╛╨▒╨╜╨╛╨▓╨╗╨╡╨╜╨╛ ${r.obnovleno.length}` });
      onDone();
    } catch (e) {
      toast.show({ tone: "danger", title: "╨Э╨╡ ╨╖╨░╨╜╨╡╤Б╨╗╨╛╤Б╤М", description: e.message });
    } finally { setIdet(false); }
  };
  const DEYSTVIE = { novyy: "╨╜╨╛╨▓╤Л╨╣", obnovit: "╨╛╨▒╨╜╨╛╨▓╨╕╤В╤М (╤Г╨╢╨╡ ╨╡╤Б╤В╤М)", propustit: "╤Г╨╢╨╡ ╨╡╤Б╤В╤М, ╨╜╨╡ ╤В╤А╨╛╨│╨░╨╡╨╝" };
  return (
    <Modal open onClose={onClose} title="╨Ч╨░╨│╤А╤Г╨╖╨╕╤В╤М ╨┐╤А╨╛╨╡╨║╤В╤Л ╨╕╨╖ ╨Р╨а╨Ь ╨Ы╨Т" size="xl">
      <div className="flex flex-col gap-3">
        <div className="text-sm" style={{ color: C.muted }}>
          ╨Т╤Л╨▒╨╡╤А╨╕╤В╨╡ ╤Д╨░╨╣╨╗╤Л ╨┐╤А╨╛╨╡╨║╤В╨╛╨▓ ╨╕╨╖ ╨Р╨а╨Ь ╨Ы╨Т (.doc ╨╕╨╗╨╕ .docx) тАФ ╨╝╨╛╨╢╨╜╨╛ ╤Б╤А╨░╨╖╤Г ╨╜╨╡╤Б╨║╨╛╨╗╤М╨║╨╛. ╨б╨╜╨░╤З╨░╨╗╨░ ╨┐╨╛╨║╨░╨╢╤Г, ╤З╤В╨╛ ╨▓ ╨╜╨╕╤Е, ╨┐╨╛╤В╨╛╨╝ ┬л╨Ч╨░╨╜╨╡╤Б╤В╨╕┬╗.
          ╨Я╨╛╨▓╤В╨╛╤А╨╜╨░╤П ╨╖╨░╨│╤А╤Г╨╖╨║╨░ ╤В╨╛╨│╨╛ ╨╢╨╡ ╨┐╤А╨╛╨╡╨║╤В╨░ ╨╜╨╡ ╤Б╨╛╨╖╨┤╨░╤С╤В ╨┤╤Г╨▒╨╗╤М тАФ ╨╛╨▒╨╜╨╛╨▓╨╕╤В, ╨┐╨╛╨║╨░ ╨┐╤А╨╛╨╡╨║╤В ╨╜╨╡ ╨┐╨╛╤Б╨░╨╢╨╡╨╜.
        </div>
        <div>
          <input ref={vvod} type="file" multiple accept=".doc,.docx" className="hidden" onChange={(e) => vybrat(e.target.files)} />
          <button style={btn2} onClick={() => vvod.current?.click()}>ЁЯУВ ╨Т╤Л╨▒╤А╨░╤В╤М ╤Д╨░╨╣╨╗╤ЛтАж</button>
          {faily.length > 0 && <span className="text-sm ml-2">{faily.length} ╤Д╨░╨╣╨╗(╨╛╨▓)</span>}
          {idet && <span className="text-sm ml-2" style={{ color: C.muted }}>╤А╨░╨╖╨▒╨╕╤А╨░╤ОтАж</span>}
        </div>
        {plan && (
          <>
            <div className="text-sm">
              ╨Э╨╛╨▓╤Л╤Е: <b>{plan.itog.novyh}</b> ┬╖ ╨╛╨▒╨╜╨╛╨▓╨╕╤В╤М: <b>{plan.itog.obnovit}</b> ┬╖ ╤Г╨╢╨╡ ╨╡╤Б╤В╤М: <b>{plan.itog.propustit}</b>
              {plan.itog.bez_delyanki ? <> ┬╖ ╨▒╨╡╨╖ ╨┤╨╡╨╗╤П╨╜╨║╨╕: <b>{plan.itog.bez_delyanki}</b></> : null}
              {plan.itog.oshibok ? <> ┬╖ <span style={{ color: C.danger }}>╨╜╨╡ ╤А╨░╨╖╨╛╨▒╤А╨░╨╗╨╕╤Б╤М: <b>{plan.itog.oshibok}</b></span></> : null}
            </div>
            <div style={{ overflowX: "auto", maxHeight: "55vh" }}>
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-left" style={{ color: C.muted }}>
                    {["╨Ч╨░╨╜╨╡╤Б╤В╨╕", "╨д╨░╨╣╨╗", "╨б╨╡╨╖╨╛╨╜", "╨Ъ╨▓./╨▓╤Л╨┤.", "╨У╨░", "╨в╨Ы╨г", "╨б╤Е╨╡╨╝╨░", "╤И╤В./╨│╨░", "╨Ф╨╡╨╗╤П╨╜╨║╨░", "╨Я╤А╨╛╨▓╨╡╤А╨║╨╕"].map((h) => <th key={h} className="px-2 py-1">{h}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {plan.stroki.map((s) => (
                    <tr key={s.fail} style={{ borderTop: `1px solid ${C.line}`, verticalAlign: "top" }}>
                      {s.oshibka ? (
                        <>
                          <td className="px-2 py-1">тАФ</td>
                          <td className="px-2 py-1">{s.fail}</td>
                          <td className="px-2 py-1" colSpan={8} style={{ color: C.danger }}>{s.oshibka}</td>
                        </>
                      ) : (
                        <>
                          <td className="px-2 py-1">
                            <label className="flex items-center gap-1 whitespace-nowrap">
                              <input type="checkbox" checked={!propustit[s.fail]} onChange={(e) => setPropustit({ ...propustit, [s.fail]: !e.target.checked })} />
                              {DEYSTVIE[s.deystvie]}
                            </label>
                          </td>
                          <td className="px-2 py-1">{s.fail}</td>
                          <td className="px-2 py-1 whitespace-nowrap">{s.proekt.sezon} {s.proekt.god}</td>
                          <td className="px-2 py-1 whitespace-nowrap">╨║╨▓.{s.proekt.kvartal} ╨▓.{s.proekt.vydely}</td>
                          <td className="px-2 py-1">{s.proekt.ploshad}</td>
                          <td className="px-2 py-1">{s.proekt.tlu}</td>
                          <td className="px-2 py-1">{s.proekt.shema_smesheniya}</td>
                          <td className="px-2 py-1">{tys(s.proekt.na_ga)}</td>
                          <td className="px-2 py-1">
                            {s.delyanka ? (
                              <>
                                {s.delyanka.nazvanie}
                                {s.delyanka.akt ? <span style={{ color: C.muted }}> ┬╖ ╨░╨║╤В {s.delyanka.akt}</span> : null}
                                {s.delyanka.drugie?.length ? <div className="text-xs" style={{ color: C.muted }}>╨╡╤Б╤В╤М ╨╡╤Й╤С {s.delyanka.drugie.length} (╨┤╤Г╨▒╨╗╤М?) тАФ ╨▓╨╖╤П╨╗ ╤Б ╨░╨║╤В╨╛╨╝</div> : null}
                              </>
                            ) : <span style={{ color: C.muted }}>╨╜╨╡ ╨╜╨░╨╣╨┤╨╡╨╜╨░</span>}
                          </td>
                          <td className="px-2 py-1"><Proverki spisok={s.proverki.filter((x) => x.uroven !== "ok")} /></td>
                        </>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="flex gap-2 justify-end">
              <button style={btn2} onClick={onClose}>╨Ю╤В╨╝╨╡╨╜╨░</button>
              <button style={btn} disabled={idet} onClick={zanesti}>╨Ч╨░╨╜╨╡╤Б╤В╨╕</button>
            </div>
          </>
        )}
      </div>
    </Modal>
  );
}
