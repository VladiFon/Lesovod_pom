import React, { useCallback, useEffect, useMemo, useState } from "react";
import { api, API_BASE_URL } from "../api/client.js";
import { useToast } from "../components/Toast.jsx";
import { useScreenParam } from "../nav.js";

/**
 * «📗 Книга ЛВ и ЛР» (Влад, 09.11.2026) — книга учёта площадей
 * лесовосстановления и лесоразведения, прил. 6 к Положению о порядке ЛВ и ЛР.
 * Бумажная книга ведётся ручкой, распечатку можно вклеивать: слева часть 1
 * (графы 1–19), справа часть 2 (графы 20–29), 19 строк по 6 мм на развороте.
 * Здесь — электронная копия: очередь «что вписать», книга по разворотам и
 * печать вклейки по точным размерам. Сервер: routers/kniga_lvlr.py.
 */

const C = { pine: "var(--color-pine)", line: "var(--color-border)", muted: "var(--color-muted-2)", moss: "var(--color-mint-soft)", sun: "var(--c-gold-soft)", sunLine: "var(--c-gold-line)", danger: "var(--color-error)", avto: "#eef4fb" };
const CHAST_1 = Array.from({ length: 19 }, (_, i) => i + 1);
const CHAST_2 = Array.from({ length: 10 }, (_, i) => i + 20);
const inp = "border border-border rounded-[8px] px-2 h-9";
const btn = { background: C.pine, color: "#fff", borderRadius: 8, padding: "7px 12px", fontWeight: 700, fontSize: 13 };
const btn2 = { border: `1px solid ${C.line}`, background: "var(--color-surface)", borderRadius: 8, padding: "6px 10px", fontSize: 13 };
const karta = { background: "var(--color-surface)", border: `1px solid ${C.line}`, borderRadius: 12, padding: 12 };

async function skachat(path, imya) {
  const token = localStorage.getItem("lesovod_token");
  const res = await fetch(`${API_BASE_URL}${path}`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  if (!res.ok) throw new Error(`Ошибка сервера (${res.status})`);
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = imya;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

const adres = (z) => (z.razvorot ? `разв. ${z.razvorot}, стр. ${z.stroka}` : "до начала учёта в программе");

export default function KnigaLvlr() {
  const toast = useToast();
  const [tabParam, setTabState] = useScreenParam("formy", "kt");
  const tab = tabParam || "vpisat";
  const [kniga, setKniga] = useState(null);
  const [vpisat, setVpisat] = useState(null);
  const [vseRubki, setVseRubki] = useState(false);
  const [red, setRed] = useState(null); // строка в редакторе

  const oshibka = (title) => (e) => toast.show({ tone: "danger", title, description: e.message });

  const load = useCallback(async () => {
    try {
      const [k, v] = await Promise.all([api.get("/kniga-lvlr"), api.get("/kniga-lvlr/chto-vpisat", { vse_rubki: vseRubki })]);
      setKniga(k);
      setVpisat(v);
    } catch (e) {
      oshibka("Книга не загрузилась")(e);
    }
  }, [vseRubki]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { load(); }, [load]);

  if (!kniga || !vpisat) return <div style={{ padding: 24, color: C.muted }}>Открываю книгу…</div>;

  const TABS = [
    ["vpisat", `📝 Что вписать${vpisat.novye.length + vpisat.dopisat.length + vpisat.na_bumagu.length ? ` (${vpisat.novye.length + vpisat.dopisat.length + vpisat.na_bumagu.length})` : ""}`],
    ["kniga", `📗 Книга (${kniga.zapisi.length})`],
    ["pechat", "🖨 Печать и настройки"],
  ];

  return (
    <div style={{ padding: "16px 18px 40px", display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="flex flex-wrap" style={{ gap: 6 }}>
        {TABS.map(([k, l]) => (
          <button key={k} type="button" onClick={() => setTabState(k)}
            style={{ ...btn2, fontWeight: tab === k ? 700 : 400, background: tab === k ? C.moss : "var(--color-surface)", borderColor: tab === k ? C.pine : C.line }}>{l}</button>
        ))}
      </div>
      {tab === "vpisat" && <ChtoVpisat d={vpisat} kniga={kniga} vseRubki={vseRubki} setVseRubki={setVseRubki} reload={load} oshibka={oshibka} otkryt={setRed} />}
      {tab === "kniga" && <Kniga kniga={kniga} otkryt={setRed} />}
      {tab === "pechat" && <Pechat kniga={kniga} reload={load} oshibka={oshibka} toast={toast} />}
      {red && <Redaktor z={red} kniga={kniga} zakryt={() => setRed(null)} reload={load} oshibka={oshibka} />}
    </div>
  );
}

/* ------------------------------------------------------------------ */
function Grafy({ grafy, nazvaniya }) {
  const kl = Object.keys(grafy || {}).map(Number).sort((a, b) => a - b);
  if (!kl.length) return <span style={{ color: C.muted }}>пока пусто</span>;
  return (
    <span style={{ fontSize: 12, color: C.muted }}>
      {kl.map((k, i) => <span key={k} title={nazvaniya[k]}>{i > 0 && " · "}<b style={{ color: "#333" }}>гр.{k}</b> {grafy[k]}</span>)}
    </span>
  );
}

function ChtoVpisat({ d, kniga, vseRubki, setVseRubki, reload, oshibka, otkryt }) {
  const [zanyat, setZanyat] = useState(false);
  const raz = async (fn, title) => {
    setZanyat(true);
    try { await fn(); await reload(); } catch (e) { oshibka(title)(e); } finally { setZanyat(false); }
  };
  const vnesti = (x) => raz(() => api.post("/kniga-lvlr", x.tip === "delyanka"
    ? { delyanka_id: x.delyanka_id }
    : { uchastok_id: x.uchastok_id, vid: x.tip === "spisanie" ? "spisanie" : null }), "Не внеслось");
  const dopisat = (spisok) => raz(async () => {
    const po = {};
    spisok.forEach((x) => { (po[x.id] = po[x.id] || {})[x.grafa] = x.znachenie || x.seychas; });
    for (const [id, grafy] of Object.entries(po)) await api.put(`/kniga-lvlr/${id}`, { grafy });
  }, "Не дописалось");
  const mesto = (did, flag) => raz(() => api.put(`/kniga-lvlr/delyanka/${did}`, { flag }), "Не отметилось");
  const vpisal = (z, grafy) => raz(() => api.post(`/kniga-lvlr/${z.id}/na-bumage`, { grafy: grafy || null }), "Не отметилось");
  const vkladysh = (x) => {
    const z = kniga.zapisi.find((q) => q.id === x.id);
    const po = x.stroka + (z?.strok || 1) - 1;
    skachat(`/kniga-lvlr/vkleyka.docx?razvorot=${x.razvorot}&s=${x.stroka}&po=${po}&ids=${x.id}`, `vkleyka_${x.nomer}.docx`).catch(oshibka("Вкладыш не скачался"));
  };
  const pusto = !d.novye.length && !d.dopisat.length && !d.rashozhdeniya.length && !d.na_bumagu.length;

  return (
    <>
            <div style={{ ...karta, background: C.moss, borderColor: "#cfe5d3", fontSize: 13 }}>
        ????????? ? ? ????? ? <b>{d.sleduyushchiy_nomer}</b>. ??? ?????? ??????? ?? ?????????-?????????:
        ??? ??????? ? ??? ????????????? ?????? (???? ????), ????? ???/???????; ??? ???????? ?? ? ???? ????/???????????.
        ?????? ??????/???????? ?????? {d.s_goda} ???? ?????? ?????????? ?? ?????.
      </div>
      {d.skryto_po_godu?.length > 0 && (
        <div style={{ ...karta, background: C.sun, borderColor: C.sunLine, fontSize: 13 }}>
          <b>?????? ?? ????: {d.skryto_po_godu.length}</b>
          <div style={{ fontSize: 12, color: C.muted, marginTop: 4 }}>
            ??? ?????? ?? ?????? ? ???????????, ?????? ??? ?? ??? ?????? ????????? ??????? ? ???????? ? ????? ({d.s_goda}).
            ??? ??????? 2025 ???? ????????? ? ?????????? ??? 2025 ??? ?????? ? ????? ??? ???????? ?????.
          </div>
          {d.skryto_po_godu.slice(0, 8).map((x) => (
            <div key={`${x.tip}-${x.id}`} style={{ marginTop: 4 }}>
              ? {x.mesto || `#${x.id}`} ? {x.bilet || ""}{x.god ? ` (??? ${x.god})` : ""}
            </div>
          ))}
          {d.skryto_po_godu.length > 8 && <div style={{ color: C.muted, marginTop: 4 }}>? ? ??? {d.skryto_po_godu.length - 8}</div>}
        </div>
      )}
      {pusto && <div style={{ ...karta, textAlign: "center", color: C.muted }}>?????? ?????? ?????????. ???? ??????? ?? ????????? ? ????????? ?????/???? ??????, ????????? ?? ????? ? ??? ?????.</div>}

      {d.chuzhie?.length > 0 && (
        <details style={{ ...karta, fontSize: 13 }}>
          <summary style={{ cursor: "pointer" }}>🚫 Чужие делянки и участки — не в книгу ({d.chuzhie.length}). Своё: <b>{d.svoe.lesnichestvo || "лесничество не задано"}</b>{d.svoe.leshoz ? `, ${d.svoe.leshoz}` : ""} (меняется в «Печать и настройки»)</summary>
          {d.chuzhie.map((x) => (
            <div key={`${x.tip}${x.id}`} className="flex items-center" style={{ color: C.muted, paddingTop: 4, gap: 8 }}>
              <span>{x.tip === "delyanka" ? "🪓" : "🥀"} {x.mesto} — {x.vruchnuyu ? "помечена чужой вручную" : x.gde || "?"}</span>
              {x.tip === "delyanka" && <button type="button" disabled={zanyat} onClick={() => mesto(x.id, x.vruchnuyu ? "" : "svoya")} style={{ ...btn2, fontSize: 12, padding: "2px 8px" }}>{x.vruchnuyu ? "↩ не чужая" : "это наша"}</button>}
            </div>
          ))}
        </details>
      )}

      {(d.novye.length > 0 || vseRubki) && (
        <div style={karta}>
          <div className="flex flex-wrap items-center" style={{ gap: 10, marginBottom: 8 }}>
            <b>Новые строки ({d.novye.length})</b>
            <label style={{ fontSize: 12, color: C.muted }}><input type="checkbox" checked={vseRubki} onChange={(e) => setVseRubki(e.target.checked)} /> показать и выборочные рубки / рубки ухода</label>
          </div>
          {d.novye.map((x) => (
            <div key={`${x.tip}${x.delyanka_id || ""}${x.uchastok_id || ""}`} className="flex items-start" style={{ gap: 10, padding: "8px 0", borderTop: `1px solid ${C.line}` }}>
              <span style={{ fontSize: 20 }}>{x.tip === "delyanka" ? "🪓" : "🥀"}</span>
              <div style={{ flex: 1, minWidth: 0, fontSize: 13 }}>
                <div><b>{x.mesto || "без места"}</b>
                  <span style={{ color: C.muted }}>{x.tip === "delyanka"
                    ? ` · билет ${x.bilet || ""}${x.akt_data ? ` · акт от ${x.akt_data}` : " · без акта (гр. 10 допишется после освид.)"}${x.vid_rubki ? ` · ${x.vid_rubki}` : ""}${x.storonnyaya ? " · рубит сторонний" : ""}`
                    : ` · списанные лесные культуры${x.akt_data ? `, ${x.akt_data}` : ""}`}</span>
                  {x.vid_neizvesten && <span style={{ color: "#a06800", fontSize: 12 }}> · ⚠ вид рубки не определён — проверьте, что она не выборочная</span>}</div>
                <Grafy grafy={x.grafy} nazvaniya={kniga.nazvaniya} />
              </div>
              <div className="flex flex-col" style={{ gap: 4 }}>
                <button type="button" disabled={zanyat} onClick={() => vnesti(x)} style={btn}>Внести №{d.sleduyushchiy_nomer}</button>
                {x.tip === "delyanka" && <button type="button" disabled={zanyat} onClick={() => mesto(x.delyanka_id, "chuzhaya")} style={{ ...btn2, fontSize: 12 }} title="Делянка в другом лесничестве / лесхозе — в книгу не вносить">🚫 Чужая</button>}
              </div>
            </div>
          ))}
        </div>
      )}

            {d.dopisat.length > 0 && (
        <div style={karta}>
          <div className="flex flex-wrap items-center" style={{ gap: 10, marginBottom: 8 }}>
            <b>????????? ????? ??????, ??? ???????? ({d.dopisat.length})</b>
            <button type="button" disabled={zanyat} onClick={() => dopisat(d.dopisat)} style={btn2}>??????? ???</button>
          </div>
          <div style={{ fontSize: 12, color: C.muted, marginBottom: 6 }}>
            ??? ?????? ?????, ??????? ????? ????????? ????????? ?? ?????? ???????/????/????????. ????? ???? ?? ????????????????.
          </div>
          {d.dopisat.map((x) => (
            <div key={`${x.id}-${x.grafa}`} className="flex items-center" style={{ gap: 10, padding: "6px 0", borderTop: `1px solid ${C.line}`, fontSize: 13 }}>
              <span style={{ minWidth: 60, color: C.muted }}>?{x.nomer}</span>
              <span style={{ flex: 1 }}>
                <b>??.{x.grafa}</b> <span style={{ color: C.muted }}>({x.nazvanie})</span>: {x.znachenie}
                {x.taksaciya_versiya ? <span style={{ color: C.muted }}> ? ????????: {x.taksaciya_versiya}</span> : null}
              </span>
              <button type="button" disabled={zanyat} onClick={() => dopisat([x])} style={btn2}>???????</button>
            </div>
          ))}
        </div>
      )}

            {d.rashozhdeniya.length > 0 && (
        <div style={{ ...karta, background: C.sun, borderColor: C.sunLine }}>
          <b>? ??????? ????? ???? ??????????? ? ???????? ??????? ({d.rashozhdeniya.length})</b>
          <div style={{ fontSize: 12, color: C.muted, marginBottom: 6 }}>
            ????????, ?????????? ???????/?????? ????? ?????????? ??? ??? ????????. ?????? ????? ????????? ???? ?? ?????????????? ? ??????? ??.
            ??? ????? 8 ?????? ??? ???? ???? / ????: ??? ???? ??????? ?? ???????, ??? ? ?? ???????????? ?????? ???????? ??????.
          </div>
          {d.rashozhdeniya.map((x) => (
            <div key={`${x.id}-${x.grafa}`} className="flex items-center" style={{ gap: 10, padding: "6px 0", borderTop: `1px solid ${C.sunLine}`, fontSize: 13 }}>
              <span style={{ minWidth: 60 }}>?{x.nomer}</span>
              <span style={{ flex: 1 }}>
                <b>??.{x.grafa}</b>: ? ????? ?{x.v_knige}?, ?????? ?{x.seychas}?
                {x.taksaciya_versiya ? <span style={{ color: C.muted }}> ? ???????? ??????: {x.taksaciya_versiya}</span> : null}
              </span>
              <button type="button" disabled={zanyat} onClick={() => dopisat([x])} style={btn2}>????? ?????</button>
            </div>
          ))}
        </div>
      )}

      {d.na_bumagu.length > 0 && (
        <div style={karta}>
          <b>Перенести на бумагу ({d.na_bumagu.length})</b>
          <div style={{ fontSize: 12, color: C.muted, marginBottom: 6 }}>Впишите ручкой по адресу или распечатайте вкладыш (только эти строки, по размерам книги) и отметьте.</div>
          {d.na_bumagu.map((x) => (
            <div key={x.id} className="flex flex-wrap items-start" style={{ gap: 10, padding: "8px 0", borderTop: `1px solid ${C.line}`, fontSize: 13 }}>
              <div style={{ minWidth: 150 }}>
                <b>№{x.nomer}</b> <span style={{ color: C.muted }}>{x.mesto}</span><br />
                <span style={{ background: C.moss, borderRadius: 6, padding: "1px 6px" }}>📍 {adres(x)}</span>
              </div>
              <div style={{ flex: 1, minWidth: 220 }}>
                {x.vsya ? <span>вся строка, графы: {x.grafy.map((g) => g.grafa).join(", ")}</span>
                  : x.grafy.map((g) => <div key={g.grafa}><b>гр.{g.grafa}</b>: {g.znachenie || <i style={{ color: C.muted }}>очистить</i>}{g.bylo && <span style={{ color: C.muted }}> (было «{g.bylo}»)</span>}</div>)}
              </div>
              <div className="flex flex-wrap" style={{ gap: 6 }}>
                <button type="button" onClick={() => otkryt(kniga.zapisi.find((z) => z.id === x.id))} style={btn2}>✏️</button>
                {x.razvorot && <button type="button" onClick={() => vkladysh(x)} style={btn2}>🖨 Вкладыш</button>}
                <button type="button" disabled={zanyat} onClick={() => vpisal(x)} style={btn}>✍ Вписал / вклеил</button>
              </div>
            </div>
          ))}
        </div>
      )}
    </>
  );
}

/* ------------------------------------------------------------------ */
function Kniga({ kniga, otkryt }) {
  const zap = kniga.zapisi;
  const razvoroty = useMemo(() => [...new Set(zap.map((z) => z.razvorot).filter(Boolean))].sort((a, b) => a - b), [zap]);
  const [r, setR] = useState(() => razvoroty[razvoroty.length - 1] || kniga.nastroyki.nachalo_razvorot);
  const [chast, setChast] = useState(1);
  const [poisk, setPoisk] = useState("");
  const grafy = chast === 1 ? CHAST_1 : CHAST_2;
  const shiriny = chast === 1 ? kniga.nastroyki.shiriny_1 : kniga.nastroyki.shiriny_2;

  const naydeno = poisk.trim()
    ? zap.filter((z) => `${z.nomer} ${Object.values(z.grafy).join(" ")}`.toLowerCase().includes(poisk.trim().toLowerCase()))
    : null;
  const stroki = Array.from({ length: kniga.strok_na_razvorote }, () => null);
  zap.filter((z) => z.razvorot === r).forEach((z) => {
    stroki[z.stroka - 1] = z;
    for (let i = 1; i < (z.strok || 1); i += 1) if (z.stroka - 1 + i < stroki.length) stroki[z.stroka - 1 + i] = "prodolzhenie";
  });

  return (
    <>
      <div className="flex flex-wrap items-center" style={{ gap: 8 }}>
        <button type="button" style={btn2} onClick={() => setR(Math.max(1, r - 1))}>←</button>
        <b>Разворот {r}</b>
        <button type="button" style={btn2} onClick={() => setR(r + 1)}>→</button>
        <span style={{ width: 10 }} />
        {[1, 2].map((c) => (
          <button key={c} type="button" onClick={() => setChast(c)} style={{ ...btn2, fontWeight: chast === c ? 700 : 400, background: chast === c ? C.moss : "var(--color-surface)" }}>
            {c === 1 ? "Часть 1 · гр. 1–19 (слева)" : "Часть 2 · гр. 20–29 (справа)"}</button>
        ))}
        <input className={inp} style={{ marginLeft: "auto", minWidth: 200 }} placeholder="Поиск: 71/2, №850, Е…" value={poisk} onChange={(e) => setPoisk(e.target.value)} />
      </div>

      {naydeno ? (
        <div style={karta}>
          {naydeno.length === 0 ? <span style={{ color: C.muted }}>Ничего не нашлось</span> : naydeno.map((z) => (
            <div key={z.id} className="flex items-center" style={{ gap: 10, padding: "6px 0", borderTop: `1px solid ${C.line}`, fontSize: 13, cursor: "pointer" }} onClick={() => otkryt(z)}>
              <b style={{ minWidth: 50 }}>№{z.nomer}</b><span style={{ minWidth: 130, color: C.muted }}>{adres(z)}</span><Grafy grafy={z.grafy} nazvaniya={kniga.nazvaniya} />
            </div>
          ))}
        </div>
      ) : (
        <div style={{ ...karta, padding: 0, overflowX: "auto" }}>
          <table style={{ borderCollapse: "collapse", tableLayout: "fixed", fontSize: 11, minWidth: "100%" }}>
            <colgroup>
              <col style={{ width: 36 }} />
              {grafy.map((g, i) => <col key={g} style={{ width: Math.max(44, shiriny[i] * 34) }} />)}
            </colgroup>
            <thead>
              <tr>
                <th style={{ border: `1px solid ${C.line}`, background: "var(--c-muted-bg)", padding: 3 }}>стр.</th>
                {grafy.map((g) => <th key={g} title={kniga.nazvaniya[g]} style={{ border: `1px solid ${C.line}`, background: "var(--c-muted-bg)", padding: 3, cursor: "help" }}>{g}</th>)}
              </tr>
            </thead>
            <tbody>
              {stroki.map((z, i) => {
                if (z === "prodolzhenie") return null;
                const span = z?.strok || 1;
                return (
                  <tr key={i} style={{ height: 26 * span, cursor: z ? "pointer" : "default" }} onClick={() => z && otkryt(z)}>
                    <td style={{ border: `1px solid ${C.line}`, color: C.muted, textAlign: "center" }}>{i + 1}</td>
                    {grafy.map((g) => {
                      const v = z ? (g === 1 ? String(z.nomer) : (z.vid === "zamazana" && g === 2 ? "— замазана —" : z.grafy[g] || "")) : "";
                      const nado = z && g !== 1 && z.ne_na_bumage.includes(g);
                      return (
                        <td key={g} title={v ? `${kniga.nazvaniya[g]}: ${v}${nado ? " — ещё не на бумаге" : ""}` : kniga.nazvaniya[g]}
                          style={{ border: `1px solid ${C.line}`, padding: "1px 3px", textAlign: "center", overflow: "hidden", background: nado ? C.sun : undefined, fontWeight: g === 1 ? 700 : 400 }}>{v}</td>
                      );
                    })}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <div style={{ fontSize: 12, color: C.muted }}>Жёлтым — то, что ещё не перенесено в бумажную книгу. Наведите на номер графы — подсказка, что в ней. Клик по строке — правка.</div>
    </>
  );
}

/* ------------------------------------------------------------------ */
function Redaktor({ z, kniga, zakryt, reload, oshibka }) {
  const nazvaniya = kniga?.nazvaniya;
  const toast = useToast();
  const [grafy, setGrafy] = useState(() => ({ ...(z.grafy || {}) }));
  const [strok, setStrok] = useState(z.strok || 1);
  const [primechanie, setPrimechanie] = useState(z.primechanie || "");
  const [uchastokId, setUchastokId] = useState(z.uchastok_id ? String(z.uchastok_id) : "");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setGrafy({ ...(z.grafy || {}) });
    setStrok(z.strok || 1);
    setPrimechanie(z.primechanie || "");
    setUchastokId(z.uchastok_id ? String(z.uchastok_id) : "");
  }, [z.id]);

  const setG = (k, v) => setGrafy((p) => ({ ...p, [k]: v }));

  const sohranit = async (zakrytPosle = false) => {
    setBusy(true);
    try {
      const body = { grafy, strok: Number(strok) || 1, primechanie, uchastok_id: uchastokId ? Number(uchastokId) : null };
      const res = await api.put(`/kniga-lvlr/${z.id}`, body);
      toast.show({ tone: "success", title: `?????? ?${z.nomer} ?????????` });
      await reload?.();
      if (zakrytPosle) zakryt?.();
      return res;
    } catch (e) {
      (oshibka ? oshibka("?? ??????? ?????????") : (x) => toast.show({ tone: "error", title: String(x?.message || x) }))(e);
    } finally {
      setBusy(false);
    }
  };

  const naBumage = async (grafyList) => {
    setBusy(true);
    try {
      await api.post(`/kniga-lvlr/${z.id}/na-bumage`, { grafy: grafyList });
      toast.show({ tone: "success", title: "???????? ??? ???????????? ?? ??????" });
      await reload?.();
    } catch (e) {
      (oshibka ? oshibka("?? ??????? ????????") : (x) => toast.show({ tone: "error", title: String(x?.message || x) }))(e);
    } finally {
      setBusy(false);
    }
  };

  const pole = (k) => (
    <label key={k} style={{ fontSize: 12, color: C.muted }}>
      {k}. {(nazvaniya && nazvaniya[k]) || `????? ${k}`}
      <textarea value={grafy[k] || ""} onChange={(e) => setG(k, e.target.value)}
        rows={k === 2 || k === 7 || k === 13 ? 2 : 1}
        style={{ width: "100%", marginTop: 2, border: `1px solid ${C.line}`, borderRadius: 8, padding: "6px 8px", fontSize: 13, color: "#1d2b22", resize: "vertical" }} />
    </label>
  );

  return (
    <>
      <div style={{ ...karta, borderColor: "#b8d7bf" }}>
        <div className="flex items-center" style={{ gap: 10, marginBottom: 12, flexWrap: "wrap" }}>
          <b>?????? ?{z.nomer}</b>
          <span style={{ background: C.moss, borderRadius: 6, padding: "1px 6px", fontSize: 13 }}>?? {adres(z)}</span>
          {z.delyanka_id && <span style={{ fontSize: 12, color: C.muted }}>? ??????? #{z.delyanka_id}</span>}
          {z.uchastok_id && <span style={{ fontSize: 12, color: C.muted }}>? ??????? ?????? ??????? #{z.uchastok_id}</span>}
          {z.taksaciya_versiya && <span style={{ fontSize: 12, color: C.muted, background: "#f3f5f7", borderRadius: 6, padding: "1px 6px" }}>????????: {z.taksaciya_versiya}{z.taksaciya_aktivnaya ? " (????????)" : " (??????????)"}</span>}
          <button type="button" onClick={onZakryt} style={{ marginLeft: "auto", color: C.muted }}>?</button>
        </div>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(220px, 1fr))", gap: 8 }}>
          <div style={{ gridColumn: "1 / -1", fontWeight: 700, fontSize: 13 }}>????? 1 ? ???????, ???????, ?????? (????? ????????)</div>
          {CHAST_1.slice(1).map(pole)}
          <div style={{ gridColumn: "1 / -1", fontWeight: 700, fontSize: 13, marginTop: 6 }}>????? 2 ? ???? ?? ????????????? (?????? ????????)</div>
          {CHAST_2.map(pole)}
        </div>
        <div className="flex flex-wrap items-end" style={{ gap: 10, marginTop: 12 }}>
          <label style={{ fontSize: 12, color: C.muted }}>????? ? ?????<br />
            <select value={strok} onChange={(e) => setStrok(Number(e.target.value))} style={{ border: `1px solid ${C.line}`, borderRadius: 8, padding: "6px 8px" }}>
              {[1, 2, 3].map((n) => <option key={n} value={n}>{n}</option>)}
            </select>
          </label>
          <label style={{ fontSize: 12, color: C.muted, flex: 1, minWidth: 220 }}>??????????<br />
            <input value={primechanie} onChange={(e) => setPrimechanie(e.target.value)}
              style={{ width: "100%", border: `1px solid ${C.line}`, borderRadius: 8, padding: "6px 8px" }} />
          </label>
          <label style={{ fontSize: 12, color: C.muted }}>ID ??????? ?? (????????)<br />
            <input value={uchastokId} onChange={(e) => setUchastokId(e.target.value)} placeholder="???????? 12"
              style={{ width: 140, border: `1px solid ${C.line}`, borderRadius: 8, padding: "6px 8px" }} />
          </label>
        </div>
        <div className="flex flex-wrap" style={{ gap: 8, marginTop: 12 }}>
          <button type="button" disabled={busy} onClick={() => sohranit(false)} style={btn}>?????????</button>
          <button type="button" disabled={busy} onClick={() => sohranit(true)} style={btn2}>????????? ? ???????</button>
          <button type="button" disabled={busy} onClick={() => naBumage(CHAST_1)} style={btn2}>???????? ????? 1 ?? ??????</button>
          <button type="button" disabled={busy} onClick={() => naBumage(CHAST_2)} style={btn2}>???????? ????? 2 ?? ??????</button>
          <button type="button" disabled={busy} onClick={() => naBumage([...CHAST_1, ...CHAST_2])} style={btn2}>???????? ??? ?? ??????</button>
        </div>
        <div style={{ fontSize: 12, color: C.muted, marginTop: 8 }}>
          ??? ??????? ? ???????, ??? ??? ??? ?????????? ? ???????? ?????. ????????? ????? ???? ?? ????????????.
          {z.taksaciya_versiya ? ` ??? ?????? ??????? ????-?????? ?? ???????? ?${z.taksaciya_versiya}?${z.taksaciya_aktivnaya ? " (??? ?????? ????????)" : " (?????????? ?? ???????)"}; ????? ???????? ?????? ???? ?????? ?? ??????.` : ""}
        </div>
      </div>
    </>
  );
}

function Pechat({ kniga, reload, oshibka, toast }) {
  const n = kniga.nastroyki;
  const posl = kniga.zapisi.filter((z) => z.razvorot).slice(-1)[0];
  const [p, setP] = useState({ razvorot: posl?.razvorot || n.nachalo_razvorot, chast: "obe", s: 1, po: kniga.strok_na_razvorote, nomera: true, setka: true });
  const [f, setF] = useState(() => ({ ...n, shiriny_1: (n.shiriny_1 || []).join("; "), shiriny_2: (n.shiriny_2 || []).join("; ") }));

  const pechat = () => skachat(`/kniga-lvlr/vkleyka.docx?razvorot=${p.razvorot}&chast=${p.chast}&s=${p.s}&po=${p.po}&nomera_graf=${p.nomera}&setka=${p.setka}`,
    `kniga_lvlr_razvorot_${p.razvorot}.docx`).catch(oshibka("?? ??????? ???????"));

  const sohranit = async () => {
    const chisla = (s) => String(s).split(/[;\s]+/).filter(Boolean).map((x) => Number(String(x).replace(",", ".")));
    try {
      await api.put("/kniga-lvlr/nastroyki", {
        nachalo_nomer: Number(f.nachalo_nomer),
        nachalo_razvorot: Number(f.nachalo_razvorot),
        nachalo_stroka: Number(f.nachalo_stroka),
        kultury_s_goda: Number(f.kultury_s_goda),
        shrift_pt: Number(f.shrift_pt),
        nazvanie_lesnichestva: f.nazvanie_lesnichestva || "",
        nazvanie_leshoza: f.nazvanie_leshoza || "",
        shiriny_1: chisla(f.shiriny_1),
        shiriny_2: chisla(f.shiriny_2),
      });
      toast.show({ tone: "success", title: "????????? ????? ?????????" });
      reload();
    } catch (e) { oshibka("?? ??????? ????????? ?????????")(e); }
  };

  const sum = (s) => String(s).split(/[;\s]+/).filter(Boolean).reduce((a, x) => a + (Number(String(x).replace(",", ".")) || 0), 0);

  return (
    <>
      <div style={karta}>
        <b>?????? ??????? (Word)</b>
        <div className="flex flex-wrap items-end" style={{ gap: 10, marginTop: 8 }}>
          <label style={{ fontSize: 12, color: C.muted }}>????????<br /><input className={inp} style={{ width: 80 }} type="number" min={1} value={p.razvorot} onChange={(e) => setP({ ...p, razvorot: Number(e.target.value) })} /></label>
          <label style={{ fontSize: 12, color: C.muted }}>?????<br />
            <select className={inp} value={p.chast} onChange={(e) => setP({ ...p, chast: e.target.value })}>
              <option value="obe">??? (2 ?????)</option>
              <option value="1">????? 1 ? ??. 1?19</option>
              <option value="2">????? 2 ? ??. 20?29</option>
            </select>
          </label>
          <label style={{ fontSize: 12, color: C.muted }}>?????? ?<br /><input className={inp} style={{ width: 64 }} type="number" min={1} max={kniga.strok_na_razvorote} value={p.s} onChange={(e) => setP({ ...p, s: Number(e.target.value) })} /></label>
          <label style={{ fontSize: 12, color: C.muted }}>??<br /><input className={inp} style={{ width: 64 }} type="number" min={1} max={kniga.strok_na_razvorote} value={p.po} onChange={(e) => setP({ ...p, po: Number(e.target.value) })} /></label>
          <label style={{ fontSize: 13 }}><input type="checkbox" checked={p.nomera} onChange={(e) => setP({ ...p, nomera: e.target.checked })} /> ?????? ????</label>
          <label style={{ fontSize: 13 }}><input type="checkbox" checked={p.setka} onChange={(e) => setP({ ...p, setka: e.target.checked })} /> ?????</label>
          <button type="button" onClick={pechat} style={btn}>??????? DOCX</button>
          <a href={`${API_BASE_URL}/kniga-lvlr/kalibrovka.docx`} style={{ ...btn2, textDecoration: "none" }}>?????????? (??)</a>
        </div>
        <div style={{ fontSize: 12, color: C.muted, marginTop: 6 }}>
          ???????? ??? ?????. ????????? ???????????? ??????? / 100%, ??? ???????????. ?????? ?????? ??? ???? ????? (?4 ??? ?3).
        </div>
      </div>

      <div style={karta}>
        <b>????????? ?????</b>
        <div className="flex flex-wrap items-end" style={{ gap: 10, marginTop: 8 }}>
          <label style={{ fontSize: 12, color: C.muted }}>?????? ? ?<br /><input className={inp} style={{ width: 80 }} type="number" value={f.nachalo_nomer} onChange={(e) => setF({ ...f, nachalo_nomer: e.target.value })} /></label>
          <label style={{ fontSize: 12, color: C.muted }}>????????<br /><input className={inp} style={{ width: 80 }} type="number" value={f.nachalo_razvorot} onChange={(e) => setF({ ...f, nachalo_razvorot: e.target.value })} /></label>
          <label style={{ fontSize: 12, color: C.muted }}>?????? ?? ?????????<br /><input className={inp} style={{ width: 80 }} type="number" value={f.nachalo_stroka} onChange={(e) => setF({ ...f, nachalo_stroka: e.target.value })} /></label>
          <label style={{ fontSize: 12, color: C.muted }}>??????/???????? ? ????<br /><input className={inp} style={{ width: 90 }} type="number" value={f.kultury_s_goda} onChange={(e) => setF({ ...f, kultury_s_goda: e.target.value })} /></label>
          <label style={{ fontSize: 12, color: C.muted }}>?????, pt<br /><input className={inp} style={{ width: 70 }} type="number" step="0.5" value={f.shrift_pt} onChange={(e) => setF({ ...f, shrift_pt: e.target.value })} /></label>
          <label style={{ fontSize: 12, color: C.muted }}>??????????? (??? ?????)<br />
            <input className={inp} style={{ width: 240 }} list="kniga-lesn" value={f.nazvanie_lesnichestva || ""} onChange={(e) => setF({ ...f, nazvanie_lesnichestva: e.target.value })} placeholder={kniga.svoe.lesnichestvo || "??? ? ????????"} /></label>
          <label style={{ fontSize: 12, color: C.muted }}>??????<br />
            <input className={inp} style={{ width: 240 }} list="kniga-lx" value={f.nazvanie_leshoza || ""} onChange={(e) => setF({ ...f, nazvanie_leshoza: e.target.value })} placeholder={kniga.svoe.leshoz || ""} /></label>
          <datalist id="kniga-lesn">{[...new Set((kniga.lesnichestva || []).map((x) => x.lesnichestvo).filter(Boolean))].map((v) => <option key={v} value={v} />)}</datalist>
          <datalist id="kniga-lx">{[...new Set((kniga.lesnichestva || []).map((x) => x.leshoz).filter(Boolean))].map((v) => <option key={v} value={v} />)}</datalist>
        </div>
        <div style={{ fontSize: 12, color: C.muted, marginTop: 8, maxWidth: 900 }}>
          ??? ?? ????? ?????? ?? ????????? ???? ????????: ???????/???????? ?? ?????? ????? ????????? ??????????, ?? ?? ????? ???????, ???????? ???.
          ??? ?????? ? ????? ??????? ?? ????????? (?????/???/???????), ? ?? ?? ???? ????????.
        </div>
        {kniga.lesnichestva?.length > 0 && (
          <div style={{ fontSize: 12, color: C.muted, marginTop: 8 }}>
            ??????????? ? ??????:{" "}
            {Object.entries((kniga.lesnichestva || []).reduce((a, x) => { if (x.lesnichestvo) a[x.lesnichestvo] = (a[x.lesnichestvo] || 0) + (x.delyanok || 0); return a; }, {}))
              .sort((a, b) => b[1] - a[1])
              .map(([ln, k], i) => (
                <span key={ln}>{i > 0 && " ? "}
                  <button type="button" className="underline" title="???????" onClick={() => setF({ ...f, nazvanie_lesnichestva: ln })}
                    style={{ fontWeight: ln === kniga.svoe?.lesnichestvo ? 700 : 400, color: ln === kniga.svoe?.lesnichestvo ? C.pine : C.muted }}>{ln}</button> ({k})
                </span>
              ))}
          </div>
        )}
        <div style={{ display: "grid", gap: 8, marginTop: 10 }}>
          <label style={{ fontSize: 12, color: C.muted }}>?????? ???? ????? 1 (19 ????, ??) ? ????? {sum(f.shiriny_1).toFixed(2)} ??
            <input className={inp + " w-full"} value={f.shiriny_1} onChange={(e) => setF({ ...f, shiriny_1: e.target.value })} /></label>
          <label style={{ fontSize: 12, color: C.muted }}>?????? ???? ????? 2 (10 ????, ??) ? ????? {sum(f.shiriny_2).toFixed(2)} ??
            <input className={inp + " w-full"} value={f.shiriny_2} onChange={(e) => setF({ ...f, shiriny_2: e.target.value })} /></label>
        </div>
        <button type="button" onClick={sohranit} style={{ ...btn, marginTop: 10 }}>????????? ?????????</button>
      </div>
    </>
  );
}

