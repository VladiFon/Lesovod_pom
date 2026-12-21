import React, { useCallback, useEffect, useState } from "react";
import { api, API_BASE_URL } from "../api/client.js";
import { useToast } from "../components/Toast.jsx";

const C = {
  bg: "#f6f7f3", card: "#fff", line: "#dbe3d5", ink: "#243124", muted: "#6f7f70",
  moss: "#edf5ee", mossLine: "#cfe5d3", sun: "#fff8e8", sunLine: "#ecdca8", danger: "#b34d4d",
};

// Графа 1 — номер записи, хранится отдельно от grafy.
const CHAST_1 = Array.from({ length: 18 }, (_, i) => i + 2);
const CHAST_2 = Array.from({ length: 10 }, (_, i) => i + 20);

function pokazat(value) {
  if (value == null || String(value).trim() === "") return "—";
  return /[?]{2,}|�|^[?]/.test(value) ? "Неизвестное значение (проверьте оригинал)" : value;
}

function Sverka({ row }) {
  return (
    <div style={{ fontSize: 13, marginTop: 5 }}>
      {row.grafa && `Графа ${row.grafa} (${row.nazvanie}) · в книге «${pokazat(row.v_knige)}», по источнику «${pokazat(row.seychas)}»`}
      {row.prichina && <div style={{ color: C.danger }}>{row.prichina}</div>}
    </div>
  );
}

const karta = { background: C.card, border: `1px solid ${C.line}`, borderRadius: 12, padding: 16 };
const btn = { background: "#4f7a57", color: "#fff", border: "none", borderRadius: 8, padding: "8px 14px", cursor: "pointer", fontSize: 13, fontWeight: 700 };
const btn2 = { ...btn, background: "#fff", color: C.ink, border: `1px solid ${C.line}` };
const btnDanger = { ...btn, background: "#fff", color: C.danger, border: `1px solid #e6caca` };
const th = { border: `1px solid ${C.line}`, padding: "4px 6px", background: C.moss, fontSize: 11, verticalAlign: "bottom", textAlign: "center" };
const td = { border: `1px solid ${C.line}`, padding: "3px 6px", fontSize: 11, verticalAlign: "top" };

function pole(g, grafy, setGrafy, key) {
  const v = grafy[key] ?? "";
  const shiroko = [2, 3, 5, 23].includes(g.n);
  return (
    <label key={g.n} style={{ fontSize: 12, color: C.muted, minWidth: shiroko ? 260 : 120, flex: shiroko ? "1 1 260px" : "0 1 120px" }}>
      {g.n}. {g.nazvanie}{g.ed ? `, ${g.ed}` : ""}<br />
      <input
        value={v}
        onChange={(e) => setGrafy({ ...grafy, [key]: e.target.value })}
        placeholder={g.primer || ""}
        style={{ width: "100%", border: `1px solid ${C.line}`, borderRadius: 8, padding: "6px 8px", fontSize: 13, color: C.ink, background: "#fff" }}
      />
    </label>
  );
}

function gruppa(nomerov, grafy, zagolovki, setGrafy) {
  return (
    <div className="flex flex-wrap" style={{ gap: 10 }}>
      {nomerov.map((n) => {
        const g = zagolovki.find((x) => x.n === n);
        if (!g) return null;
        return pole(g, grafy, setGrafy, String(n));
      })}
    </div>
  );
}

function KnigaTablica({ zapisi, zagolovki, nomera, naPechat, vybrat }) {
  const grafy = zagolovki.filter((g) => nomera.includes(g.n));
  return (
    <div style={{ overflowX: "auto" }}>
      <table style={{ borderCollapse: "collapse", minWidth: "100%", background: "#fff" }}>
        <thead>
          <tr>
            <th style={th}>№</th>
            {grafy.map((g) => (
              <th key={g.n} style={th}>
                {g.n}. {g.nazvanie}{g.ed ? <><br /><span style={{ color: C.muted }}>({g.ed})</span></> : null}
              </th>
            ))}
            <th style={th}></th>
          </tr>
        </thead>
        <tbody>
          {zapisi.length === 0 && (
            <tr><td style={{ ...td, color: C.muted, padding: 16 }} colSpan={grafy.length + 2}>Пока нет записей.</td></tr>
          )}
          {zapisi.map((z) => {
            const naBum = z.na_bumage && Object.keys(z.na_bumage).length > 0;
            return (
              <tr key={z.id} style={{ background: naBum ? "#fff" : C.sun }}>
                <td style={{ ...td, fontWeight: 700, whiteSpace: "nowrap" }}>{z.nomer}</td>
                {grafy.map((g) => <td key={g.n} style={td}>{pokazat(z.grafy?.[g.n])}</td>)}
                <td style={{ ...td, whiteSpace: "nowrap" }}>
                  <button type="button" style={{ ...btn2, padding: "3px 8px", fontSize: 11 }} onClick={() => vybrat(z)}>Открыть</button>{" "}
                  <button type="button" style={{ ...btn2, padding: "3px 8px", fontSize: 11 }} onClick={() => naPechat(z.id)}>На бумаге</button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function ChtoVpisat({ d, kniga, vseRubki, setVseRubki, reload, oshibka, otkryt }) {
  const toast = useToast();
  const [zanyat, setZanyat] = useState("");

  const dobavit = useCallback(async (x) => {
    try {
      setZanyat(`${x.tip}-${x.tip === "delyanka" ? x.delyanka_id : x.uchastok_id}`);
      const payload = x.tip === "delyanka"
        ? { delyanka_id: x.delyanka_id, god: x.god }
        : { uchastok_id: x.uchastok_id, vid: "spisanie", god: x.god };
      const r = await api.post("/kniga-lvlr", payload);
      toast.show({ tone: "success", title: `Запись №${r.nomer} добавлена в книгу` });
      reload();
    } catch (e) {
      oshibka("Не удалось добавить запись")(e);
    } finally {
      setZanyat("");
    }
  }, [reload, toast, oshibka]);

  const dobavitVse = useCallback(async () => {
    if (!window.confirm(`Добавить в книгу все готовые записи (${d.novye.length})?`)) return;
    try {
      setZanyat("vse");
      let ok = 0;
      for (const x of d.novye) {
        const payload = x.tip === "delyanka"
          ? { delyanka_id: x.delyanka_id, god: x.god }
          : { uchastok_id: x.uchastok_id, vid: "spisanie", god: x.god };
        await api.post("/kniga-lvlr", payload);
        ok += 1;
      }
      toast.show({ tone: "success", title: `Добавлено записей: ${ok}` });
      reload();
    } catch (e) {
      oshibka("Не удалось добавить все записи")(e);
    } finally {
      setZanyat("");
    }
  }, [d.novye, reload, toast, oshibka]);

  const pusto = !d.novye.length && !d.dopisat.length && !d.rashozhdeniya.length && !d.na_bumagu.length && !d.proverit?.length;

  return (
    <>
      <div style={{ ...karta, background: C.moss, borderColor: "#cfe5d3", fontSize: 13 }}>
        Следующий номер в книге: <b>{d.sleduyushchiy_nomer}</b>. Год записи берётся по документу-основанию:
        для делянки — по дате билета, затем акта или справки. Для списания ЛК — по дате акта или мероприятия.
        Новые строки до {d.s_goda} года показаны отдельно. С источниками сверяются графы 2–10, 14 и 20–22. Остальные графы, кроме номера, заполняются вручную.
      </div>

      {d.skryto_po_godu?.length > 0 && (
        <div style={{ ...karta, background: C.sun, borderColor: C.sunLine, fontSize: 13 }}>
          <b>Скрыто по году: {d.skryto_po_godu.length}</b>
          <div style={{ fontSize: 12, color: C.muted, marginTop: 4 }}>
            Эти записи не показаны в подсказках, потому что их год по документу раньше порога ({d.s_goda}).
            Для старых лет используйте ручную запись с нужным годом.
          </div>
          {d.skryto_po_godu.slice(0, 8).map((x) => (
            <div key={`${x.tip}-${x.id}`} style={{ marginTop: 4 }}>
              • {x.mesto || `#${x.id}`} — {x.bilet || ""}{x.god ? ` (год ${x.god})` : ""}
            </div>
          ))}
          {d.skryto_po_godu.length > 8 && <div style={{ color: C.muted, marginTop: 4 }}>… и ещё {d.skryto_po_godu.length - 8}</div>}
        </div>
      )}

      {pusto && (
        <div style={{ ...karta, textAlign: "center", color: C.muted }}>
          Новых записей не найдено. Если делянка не попадает в подсказки, проверьте год документа и порог «Культуры с года».
        </div>
      )}

      {d.novye.length > 0 && (
        <div style={karta}>
          <div className="flex items-center justify-between gap-2 flex-wrap">
            <b>Готово к записи в книгу ({d.novye.length})</b>
            <button type="button" disabled={!!zanyat} onClick={dobavitVse} style={btn}>Добавить все</button>
          </div>
          <div style={{ fontSize: 12, color: C.muted, marginTop: 4 }}>
            Данные берутся из таксации/делянки/акта. После добавления запись можно открыть и поправить.
          </div>
          <div className="flex flex-col" style={{ gap: 8, marginTop: 10 }}>
            {d.novye.map((x) => {
              const key = `${x.tip}-${x.tip === "delyanka" ? x.delyanka_id : x.uchastok_id}`;
              return (
                <div key={key} className="flex items-center justify-between gap-2 flex-wrap" style={{ border: `1px solid ${C.line}`, borderRadius: 8, padding: "8px 10px" }}>
                  <div>
                    <div style={{ fontWeight: 700, fontSize: 13 }}>
                      {x.mesto || (x.tip === "delyanka" ? `Делянка #${x.delyanka_id}` : `Участок ЛК #${x.uchastok_id}`)}
                    </div>
                    <div style={{ fontSize: 12, color: C.muted }}>
                      {x.tip === "spisanie" ? "Списание участка ЛК" : "Лесосека / делянка"}
                      {x.bilet ? ` · ${x.bilet}` : ""}
                      {x.god ? ` · год ${x.god}` : ""}
                      {x.sploshnaya ? " · сплошная" : ""}
                    </div>
                  </div>
                  <button type="button" disabled={!!zanyat} onClick={() => dobavit(x)} style={btn2}>
                    {zanyat === key ? "..." : "Добавить в книгу"}
                  </button>
                </div>
              );
            })}
          </div>
        </div>
      )}

            {d.dopisat.length > 0 && (() => {
        const groups = [];
        const seen = new Map();
        for (const x of d.dopisat) {
          if (!seen.has(x.id)) {
            const rec = kniga.find((z) => z.id === x.id);
            seen.set(x.id, { ...x, grafyList: [], mesto: x.mesto || (rec?.grafy?.["2"] || "") });
            groups.push(seen.get(x.id));
          }
          const g = seen.get(x.id);
          if (x.grafa) g.grafyList.push(x.grafa);
          if (!g.mesto && x.mesto) g.mesto = x.mesto;
        }
        return (
        <div style={karta}>
          <b>В книге есть запись, но не хватает данных ({groups.length})</b>
          <div style={{ fontSize: 12, color: C.muted, marginTop: 4 }}>
            В таксации/делянке появились данные, которых нет в записи книги. Откройте запись и допишите вручную
            (существующие значения не перезаписываются автоматически).
          </div>
          <div className="flex flex-col" style={{ gap: 8, marginTop: 10 }}>
            {groups.map((x) => (
              <div key={x.id} className="flex items-center justify-between gap-2 flex-wrap" style={{ border: `1px solid ${C.sunLine}`, background: C.sun, borderRadius: 8, padding: "8px 10px" }}>
                <div style={{ fontSize: 13 }}>
                  Запись №{x.nomer}{x.mesto ? ` — ${x.mesto}` : ""}
                  {x.taksaciya_versiya ? <span style={{ color: C.muted }}> · версия таксации: {x.taksaciya_versiya}</span> : ""}
                  <div style={{ fontSize: 12, color: C.muted }}>Можно дописать графы: {(x.grafyList.length ? x.grafyList : (x.grafy || [])).join(", ")}</div>
                </div>
                <button type="button" style={btn2} onClick={() => otkryt(kniga.find((z) => z.id === x.id) || { id: x.id })}>Открыть</button>
              </div>
            ))}
          </div>
        </div>
        );
      })()}

      {!!d.proverit?.length && (
        <div style={{ ...karta, background: C.sun }}>
          <b>Требуют проверки ({d.proverit.length})</b>
          {d.proverit.map((x) => (
            <div key={`${x.id}-${x.grafa}`} style={{ marginTop: 10 }}>
              Запись №{x.nomer}{" "}
              <button type="button" style={btn2} onClick={() => otkryt({ id: x.id })}>Открыть</button>
              <Sverka row={x} />
            </div>
          ))}
        </div>
      )}
      {d.rashozhdeniya.length > 0 && (
        <div style={karta}>
          <b>Расхождения с источниками записи ({d.rashozhdeniya.length})</b>
          <div style={{ fontSize: 12, color: C.muted, marginTop: 4 }}>
            Сравниваем с документами и версией таксации записи. Если версия не указана, используем активную. Книга не изменяется.
          </div>
          <div className="flex flex-col" style={{ gap: 8, marginTop: 10 }}>
            {d.rashozhdeniya.map((x, i) => {
              const rec = kniga.find((z) => z.id === x.id);
              const mesto = x.mesto || rec?.grafy?.["2"] || "";
              return (
              <div key={`${x.id}-${x.grafa}-${i}`} className="flex items-center justify-between gap-2 flex-wrap" style={{ border: `1px solid #e6caca`, background: "#fff8f8", borderRadius: 8, padding: "8px 10px" }}>
                <div style={{ fontSize: 13 }}>
                  Запись №{x.nomer}{mesto ? ` — ${mesto}` : ""}
                  {x.taksaciya_versiya ? <span style={{ color: C.muted }}> · версия таксации записи: {x.taksaciya_versiya}</span> : ""}
                  <div style={{ fontSize: 12, color: C.muted }}>
                    <Sverka row={x} />
                  </div>
                </div>
                <button type="button" style={btn2} onClick={() => otkryt(rec || { id: x.id })}>Открыть</button>
              </div>
              );
            })}
          </div>
        </div>
      )}

{d.na_bumagu.length > 0 && (
        <div style={karta}>
          <b>Есть в программе, но не отмечены как перенесённые на бумагу ({d.na_bumagu.length})</b>
          <div className="flex flex-col" style={{ gap: 6, marginTop: 10 }}>
            {d.na_bumagu.map((x) => (
              <div key={x.id} className="flex items-center justify-between gap-2 flex-wrap" style={{ border: `1px solid ${C.line}`, borderRadius: 8, padding: "8px 10px" }}>
                <div style={{ fontSize: 13 }}>Запись №{x.nomer} — {x.mesto}</div>
                <button type="button" style={btn2} onClick={() => otkryt(kniga.find((z) => z.id === x.id) || { id: x.id })}>Открыть</button>
              </div>
            ))}
          </div>
        </div>
      )}

      <div style={{ ...karta, fontSize: 13 }}>
        <label style={{ display: "flex", gap: 8, alignItems: "flex-start", cursor: "pointer" }}>
          <input type="checkbox" checked={vseRubki} onChange={(e) => setVseRubki(e.target.checked)} style={{ marginTop: 3 }} />
          <span>
            <b>Показывать все рубки</b>
            <div style={{ fontSize: 12, color: C.muted }}>
              По умолчанию показываются записи, которые похожи на сплошную рубку/ЛР. Включите, если нужна выборочная/другая рубка.
            </div>
          </span>
        </label>
      </div>
    </>
  );
}

export default function KnigaLvlr() {
  const toast = useToast();
  const [tab, setTab] = useState("chto");
  const [kniga, setKniga] = useState([]);
  const [zagolovki, setZagolovki] = useState([]);
  const [vpisat, setVpisat] = useState(null);
  const [vseRubki, setVseRubki] = useState(false);
  const [busy, setBusy] = useState(false);
  const [red, setRed] = useState(null);
  const [grafy, setGrafy] = useState({});
  const [primechanie, setPrimechanie] = useState("");
  const [uchastokId, setUchastokId] = useState("");
  const [delyankaId, setDelyankaId] = useState("");
  const [nomer, setNomer] = useState("");
  const [god, setGod] = useState(String(new Date().getFullYear()));
  const [razvorot, setRazvorot] = useState("");
  const [stroka, setStroka] = useState("");

  const oshibka = useCallback((msg) => (e) => {
    console.error(e);
    toast.show({ tone: "danger", title: msg || "Ошибка", description: e?.message });
  }, [toast]);

  const reload = useCallback(async () => {
    try {
      setBusy(true);
      const [k, v] = await Promise.all([
        api.get("/kniga-lvlr"),
        api.get("/kniga-lvlr/chto-vpisat", { vse_rubki: vseRubki }),
      ]);
      setKniga(k.zapisi || []);
      const zags = k.nazvaniya
        ? Object.entries(k.nazvaniya).map(([n, name]) => ({ n: Number(n), nazvanie: name, ed: "", primer: "" }))
        : (k.zagolovki || []);
      setZagolovki(zags);
      setVpisat(v);
    } catch (e) {
      oshibka("Не удалось загрузить книгу")(e);
    } finally {
      setBusy(false);
    }
  }, [vseRubki, oshibka]);

  useEffect(() => { reload(); }, [reload]);

  const nachatNovuyu = useCallback(() => {
    setRed({ id: null });
    setGrafy({});
    setPrimechanie("");
    setUchastokId("");
    setDelyankaId("");
    setNomer("");
    setGod(String(new Date().getFullYear()));
    setRazvorot("");
    setStroka("");
  }, []);

  const otkryt = useCallback((z) => {
    if (!z || !z.id) return;
    const full = z.grafy ? z : kniga.find((x) => x.id === z.id);
    if (!full) {
      toast.show({ tone: "danger", title: "Запись недоступна. Обновите книгу." });
      return;
    }
    setRed(full);
    setGrafy({ ...(full.grafy || {}) });
    setPrimechanie(full.primechanie || "");
    setUchastokId(full.uchastok_id != null ? String(full.uchastok_id) : "");
    setDelyankaId(full.delyanka_id != null ? String(full.delyanka_id) : "");
    setNomer(full.nomer != null ? String(full.nomer) : "");
    setGod(full.god != null ? String(full.god) : String(new Date().getFullYear()));
    setRazvorot(full.razvorot != null ? String(full.razvorot) : "");
    setStroka(full.stroka != null ? String(full.stroka) : "");
    setTab("vpisat");
  }, [kniga, toast]);

  const sohranit = useCallback(async (markPaper = false) => {
    try {
      setBusy(true);
      const body = red?.id
        ? { grafy: Object.fromEntries(Object.entries(grafy).filter(([k, v]) => v !== red.grafy[k])), primechanie: primechanie || null, uchastok_id: uchastokId === "" ? null : Number(uchastokId), menyat_uchastok: uchastokId !== String(red.uchastok_id ?? "") }
        : { grafy, god: god === "" ? null : Number(god), uchastok_id: uchastokId === "" ? null : Number(uchastokId), delyanka_id: delyankaId === "" ? null : Number(delyankaId) };
      let r;
      if (red?.id) {
        r = await api.put(`/kniga-lvlr/${red.id}`, body);
        toast.show({ tone: "success", title: "Запись сохранена" });
      } else {
        r = await api.post("/kniga-lvlr", body);
        toast.show({ tone: "success", title: `Запись №${r.nomer || ""} создана` });
      }
      if (markPaper && r?.id) {
        try { await api.post(`/kniga-lvlr/${r.id}/na-bumage`, {}); }
        catch (e) { oshibka("Запись сохранена, но отметка на бумаге не поставлена")(e); }
      }
      await reload();
      if (r?.id) {
        const freshList = await api.get("/kniga-lvlr");
        const fresh = (freshList.zapisi || []).find((x) => x.id === r.id);
        if (fresh) otkryt(fresh);
      }
    } catch (e) {
      oshibka("Не удалось сохранить запись")(e);
    } finally {
      setBusy(false);
    }
  }, [red, grafy, primechanie, uchastokId, delyankaId, god, reload, otkryt, toast, oshibka]);

  const naBumage = useCallback(async (id) => {
    try {
      await api.post(`/kniga-lvlr/${id}/na-bumage`, {});
      toast.show({ tone: "success", title: "Отмечено: перенесено на бумагу" });
      reload();
    } catch (e) {
      oshibka("Не удалось обновить отметку")(e);
    }
  }, [reload, toast, oshibka]);

  const udalit = useCallback(async () => {
    if (!red?.id) return;
    if (!window.confirm(`Удалить запись №${red.nomer}?`)) return;
    try {
      setBusy(true);
      await api.delete(`/kniga-lvlr/${red.id}`);
      toast.show({ tone: "success", title: "Запись удалена" });
      setRed(null);
      setGrafy({});
      await reload();
      setTab("kniga");
    } catch (e) {
      oshibka("Не удалось удалить запись")(e);
    } finally {
      setBusy(false);
    }
  }, [red, reload, toast, oshibka]);

  const otkrytDoc = useCallback((path) => {
    window.open(`${API_BASE_URL}${path}`, "_blank");
  }, []);

  const predprosmotr = useCallback(async () => {
    const did = delyankaId ? Number(delyankaId) : null;
    const uid = uchastokId ? Number(uchastokId) : null;
    if (!did && !uid) {
      toast.show({ tone: "warning", title: "Укажите ID делянки или участка для предпросмотра" });
      return;
    }
    try {
      setBusy(true);
      const q = did ? `delyanka_id=${did}` : `uchastok_id=${uid}`;
      const r = await api.get(`/kniga-lvlr/predprosmotr?${q}`);
      if (r?.grafy) setGrafy({ ...r.grafy });
      toast.show({ tone: "success", title: "Данные подставлены (проверьте перед сохранением)" });
    } catch (e) {
      oshibka("Не удалось получить предпросмотр")(e);
    } finally {
      setBusy(false);
    }
  }, [delyankaId, uchastokId, toast, oshibka]);

  const tabs = [["chto", "Что вписать"], ["kniga", "Книга (все записи)"], ["vpisat", "Ручная запись / правка"]];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div style={{ ...karta, background: C.moss }}>
        <div style={{ fontSize: 20, fontWeight: 800, color: C.ink }}>
          Книга учёта площадей с законченными лесовосстановительными работами (ЛВ и ЛР)
        </div>
        <div style={{ fontSize: 13, color: C.muted, marginTop: 4 }}>
          Год записи определяется по документу-основанию (билет/акт/справка), а не по дате внесения. Существующие записи не перезаписываются автоматически.
        </div>
      </div>

      <div className="flex gap-2 flex-wrap">
        {tabs.map(([id, label]) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            style={{ ...btn2, background: tab === id ? "#4f7a57" : "#fff", color: tab === id ? "#fff" : C.ink, borderColor: tab === id ? "#4f7a57" : C.line }}
          >
            {label}
          </button>
        ))}
        <div style={{ flex: 1 }} />
        <button type="button" style={btn2} onClick={reload} disabled={busy}>{busy ? "..." : "Обновить"}</button>
      </div>

      {tab === "chto" && vpisat && (
        <ChtoVpisat d={vpisat} kniga={kniga} vseRubki={vseRubki} setVseRubki={setVseRubki} reload={reload} oshibka={oshibka} otkryt={otkryt} />
      )}
      {tab === "chto" && !vpisat && <div style={{ ...karta, color: C.muted }}>Загрузка…</div>}

      {tab === "kniga" && (
        <div style={karta}>
          <div className="flex items-center justify-between gap-2 flex-wrap" style={{ marginBottom: 10 }}>
            <b>Записи книги ({kniga.length})</b>
            <div className="flex gap-2 flex-wrap">
              <button type="button" style={btn2} onClick={() => otkrytDoc("/kniga-lvlr/vkleyka.docx?razvorot=1&chast=obe&s=1&po=19")}>Вклейка (Word)</button>
              <button type="button" style={btn2} onClick={() => otkrytDoc("/kniga-lvlr/kalibrovka.docx")}>Калибровка (Word)</button>
              <button type="button" style={btn} onClick={() => { nachatNovuyu(); setTab("vpisat"); }}>Новая запись</button>
            </div>
          </div>
          <KnigaTablica zapisi={kniga} zagolovki={zagolovki} nomera={[...CHAST_1, ...CHAST_2]} naPechat={naBumage} vybrat={otkryt} />
        </div>
      )}

      {tab === "vpisat" && (
        <div style={karta}>
          <div className="flex items-center justify-between gap-2 flex-wrap">
            <b>{red?.id ? `Запись №${red.nomer || red.id}` : "Новая запись в книгу"}</b>
            <div className="flex gap-2 flex-wrap">
              <button type="button" style={btn2} onClick={nachatNovuyu}>Очистить</button>
              {red?.id && <button type="button" style={btnDanger} onClick={udalit} disabled={busy}>Удалить</button>}
            </div>
          </div>

          {red?.id && (
            <div style={{ marginTop: 12, padding: 10, background: C.moss }}>
              <b>Сверка записи №{red.nomer}</b> · {red.taksaciya_versiya || "Версия не указана"}
              {[...(vpisat?.rashozhdeniya || []), ...(vpisat?.proverit || []), ...(vpisat?.dopisat || [])]
                .filter((x) => x.id === red.id)
                .map((x) => <Sverka key={x.grafa ?? "format"} row={x} />)}
            </div>
          )}
          <div className="flex flex-wrap" style={{ gap: 10, marginTop: 10 }}>
            <label style={{ fontSize: 12, color: C.muted }}>Номер<br />
              <input value={nomer} onChange={(e) => setNomer(e.target.value)} placeholder="авто" disabled={!!red?.id} style={{ width: 100, border: `1px solid ${C.line}`, borderRadius: 8, padding: "6px 8px", background: red?.id ? "#f3f5f2" : "#fff" }} />
            </label>
            <label style={{ fontSize: 12, color: C.muted }}>Год<br />
              <input value={god} onChange={(e) => setGod(e.target.value)} placeholder="2026" disabled={!!red?.id} style={{ width: 100, border: `1px solid ${C.line}`, borderRadius: 8, padding: "6px 8px", background: red?.id ? "#f3f5f2" : "#fff" }} />
            </label>
            <label style={{ fontSize: 12, color: C.muted }}>Разворот<br />
              <input value={razvorot} onChange={(e) => setRazvorot(e.target.value)} disabled={!!red?.id} style={{ width: 90, border: `1px solid ${C.line}`, borderRadius: 8, padding: "6px 8px", background: red?.id ? "#f3f5f2" : "#fff" }} />
            </label>
            <label style={{ fontSize: 12, color: C.muted }}>Строка<br />
              <input value={stroka} onChange={(e) => setStroka(e.target.value)} disabled={!!red?.id} style={{ width: 90, border: `1px solid ${C.line}`, borderRadius: 8, padding: "6px 8px", background: red?.id ? "#f3f5f2" : "#fff" }} />
            </label>
            <label style={{ fontSize: 12, color: C.muted }}>ID делянки<br />
              <input value={delyankaId} onChange={(e) => setDelyankaId(e.target.value)} placeholder="напр. 12" style={{ width: 110, border: `1px solid ${C.line}`, borderRadius: 8, padding: "6px 8px" }} />
            </label>
            <label style={{ fontSize: 12, color: C.muted }}>ID участка ЛК<br />
              <input value={uchastokId} onChange={(e) => setUchastokId(e.target.value)} placeholder="напр. 12" style={{ width: 120, border: `1px solid ${C.line}`, borderRadius: 8, padding: "6px 8px" }} />
            </label>
            <div style={{ display: "flex", alignItems: "flex-end" }}>
              <button type="button" style={btn2} onClick={predprosmotr} disabled={busy}>Подставить из документов</button>
            </div>
          </div>

          <div style={{ marginTop: 14 }}>
            <div style={{ fontWeight: 700, fontSize: 13, marginBottom: 8 }}>Часть 1 (графы 2–19)</div>
            {gruppa(CHAST_1, grafy, zagolovki, setGrafy)}
          </div>
          <div style={{ marginTop: 14 }}>
            <div style={{ fontWeight: 700, fontSize: 13, marginBottom: 8 }}>Часть 2 (графы 20–29)</div>
            {gruppa(CHAST_2, grafy, zagolovki, setGrafy)}
          </div>
          <div style={{ marginTop: 14 }}>
            <label style={{ fontSize: 12, color: C.muted, display: "block" }}>Примечание<br />
              <input value={primechanie} onChange={(e) => setPrimechanie(e.target.value)} style={{ width: "100%", maxWidth: 720, border: `1px solid ${C.line}`, borderRadius: 8, padding: "6px 8px" }} />
            </label>
          </div>

          <div className="flex flex-wrap" style={{ gap: 8, marginTop: 12 }}>
            <button type="button" disabled={busy || red?.oshibka_graf} onClick={() => sohranit(false)} style={btn}>Сохранить</button>
            <button type="button" disabled={busy || red?.oshibka_graf} onClick={() => sohranit(true)} style={btn2}>Сохранить и отметить «на бумаге»</button>
            {red?.id && <button type="button" disabled={busy || red.oshibka_graf} onClick={() => naBumage(red.id)} style={btn2}>Отметить «на бумаге»</button>}
          </div>
          <div style={{ marginTop: 10, fontSize: 12, color: C.muted }}>
            Подсказка: год берётся по документу-основанию. Поле «Год» можно задать вручную (например, для старых записей 2025 года).
          </div>
        </div>
      )}
    </div>
  );
}
