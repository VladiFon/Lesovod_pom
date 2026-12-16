import React, { useEffect, useState } from "react";
import { api } from "../api/client.js";
import { useToast } from "./Toast.jsx";

const f1 = (v) => (v === null || v === undefined ? "-" : Number(v).toLocaleString("ru-RU", { maximumFractionDigits: 2 }));

/** Хворост делянки (legacy/hvorost.py): выбор источника и (для МДО) выбор пород/объёмов,
 *  которые идут в расход/ЕГАИС как хворост (лимит). */
export default function HvorostBlock({ delyankaId, onChanged }) {
  const toast = useToast();
  const [d, setD] = useState(null);
  const [savingPorody, setSavingPorody] = useState(false);

  useEffect(() => {
    api.get(`/hvorost/delyanka/${delyankaId}`).then(setD).catch(() => setD(null));
  }, [delyankaId]);

  if (!d) return null;

  const setIstochnik = async (istochnik) => {
    try {
      setD(await api.put(`/hvorost/delyanka/${delyankaId}`, { istochnik }));
      onChanged?.();
    } catch (e) {
      toast.show({ tone: "danger", title: "Не удалось сохранить", description: e.message });
    }
  };

  const togglePoroda = async (poroda) => {
    const all = (d.mdo_porody || []).map((x) => x.poroda);
    const current = new Set((d.mdo_porody || []).filter((x) => x.selected).map((x) => x.poroda));
    if (current.has(poroda)) current.delete(poroda); else current.add(poroda);
    // keep only known porody
    const next = all.filter((p) => current.has(p));
    setSavingPorody(true);
    try {
      setD(await api.put(`/hvorost/delyanka/${delyankaId}/porody`, { porody: next }));
      onChanged?.();
    } catch (e) {
      toast.show({ tone: "danger", title: "Не удалось сохранить породы хвороста", description: e.message });
    } finally {
      setSavingPorody(false);
    }
  };

  const selectAll = async (flag) => {
    const all = (d.mdo_porody || []).map((x) => x.poroda);
    const next = flag ? all : [];
    setSavingPorody(true);
    try {
      setD(await api.put(`/hvorost/delyanka/${delyankaId}/porody`, { porody: next }));
      onChanged?.();
    } catch (e) {
      toast.show({ tone: "danger", title: "Не удалось сохранить породы хвороста", description: e.message });
    } finally {
      setSavingPorody(false);
    }
  };

  const varianty = [
    ["net", "Не учитывать"],
    ["mdo", `По МДО${d.mdo ? ` — ${f1(d.mdo)} м³` : " (нет данных)"}`],
    ["proba", `По пробе${d.po_probe !== null ? ` — ${f1(d.po_probe)} м³` : " (пробы нет)"}`],
  ];

  return (
    <div className="rounded-[10px] border border-border px-3.5 py-3 flex flex-col gap-2">
      <div className="text-sm font-bold text-ink">🪵 Хворост (в расход / ЕГАИС)</div>
      <div className="flex flex-wrap gap-2">
        {varianty.map(([k, t]) => (
          <button
            key={k}
            onClick={() => k !== d.istochnik && setIstochnik(k)}
            className={["px-3 py-1.5 rounded-md border text-sm", d.istochnik === k ? "bg-mint text-pine border-pine font-bold" : "border-border hover:bg-hover"].join(" ")}
          >{t}</button>
        ))}
      </div>

      {d.istochnik !== "net" ? (
        <div className="text-xs text-muted">
          Разрешено {f1(d.limit)} м³, по нарядам {f1(d.fakt)} м³, остаток {f1(d.ostatok)} м³. Строка «Хворост» в ЕГАИС считается сама.
        </div>
      ) : (
        <div className="text-xs text-muted">
          Хворост не входит в лимит, но факт по нарядам можно учитывать отдельно{d.fakt ? ` (${f1(d.fakt)} м³)` : ""}.
        </div>
      )}

      {d.mdo_porody && d.mdo_porody.length > 0 && (
        <div className="mt-1 border border-border rounded-md p-2 bg-white/40">
          <div className="flex items-center justify-between gap-2 flex-wrap">
            <div className="text-xs font-semibold text-ink">Породы хвороста из МДО (берётся «неликвид», как в ведомости)</div>
            <div className="flex gap-2 text-xs">
              <button className="underline text-muted hover:text-ink" disabled={savingPorody} onClick={() => selectAll(true)}>Выбрать все</button>
              <button className="underline text-muted hover:text-ink" disabled={savingPorody} onClick={() => selectAll(false)}>Снять все</button>
            </div>
          </div>
          <div className="mt-2 grid gap-1">
            {d.mdo_porody.map((p) => (
              <label key={p.poroda} className="flex items-center gap-2 text-xs text-ink">
                <input type="checkbox" checked={!!p.selected} disabled={savingPorody} onChange={() => togglePoroda(p.poroda)} />
                <span className="min-w-[120px]">{p.poroda}</span>
                <span className="text-muted">неликвид: <b className="text-ink">{f1(p.nelikvid)}</b> м³</span>
                {p.likvid_iz_krony ? <span className="text-muted">(ликвид из кроны: {f1(p.likvid_iz_krony)} м³)</span> : null}
              </label>
            ))}
          </div>
          <div className="mt-2 text-[11px] text-muted">
            Отмеченные породы попадают в лимит хвороста и в расход/ЕГАИС. Можно оставить, например, только осину.
          </div>
        </div>
      )}

      {d.proby.length > 0 && (
        <div className="text-xs text-muted">
          Пробы хвороста: {d.proby.map((p) => `№${p.id} кв.${p.kvartal} выд.${p.vydel} — ${f1(p.zapas_na_1ga)} м³/га`).join("; ")}
        </div>
      )}
    </div>
  );
}
