import React, { useCallback, useEffect, useState, useMemo } from "react";
import QgisButton from "../components/QgisButton.jsx";
import IspolniteliPicker from "../components/IspolniteliPicker.jsx";
import { api } from "../api/client.js";
import Card from "../components/Card.jsx";
import Button from "../components/Button.jsx";
import TextField from "../components/TextField.jsx";
import DateField from "../components/DateField.jsx";
import TextAreaField from "../components/TextAreaField.jsx";
import DataTable from "../components/DataTable.jsx";
import StatusBadge from "../components/StatusBadge.jsx";
import EmptyState from "../components/EmptyState.jsx";
import Modal from "../components/Modal.jsx";
import { useToast } from "../components/Toast.jsx";
import KonturBlock from "../components/KonturBlock.jsx";
import ProbyBlock from "../components/ProbyBlock.jsx";
import { useLegendy } from "../hooks/useLegendy.js";
import { useScreenParam } from "../nav.js";
import ChelovekLink, { openVydel } from "../components/ChelovekLink.jsx";
import { openScreen } from "../nav.js";

/**
 * Экран "Лесные культуры" (screens/lesokultury/) — Этап 8 плана.
 *
 * Backend не переписывался — app/routers/lesokultury.py уже полностью
 * оборачивает db.*_lesokultury_* (CRUD участков + журнал мероприятий).
 * Тот же паттерн, что "Делянки"/"Таксация": список слева, карточка справа.
 * В отличие от делянок, участок культур заводится вручную (не из МДО),
 * поэтому здесь есть полноценная форма создания.
 */

const MEROPRIYATIE_TYPES = [
  "Техническая приёмка",
  "Инвентаризация 1-го года",
  "Инвентаризация 3-го года",
  "Инвентаризация на перевод",
  "Внеплановая инвентаризация",
  "Агротехнический уход",
  "Химический уход",
  "Дополнение",
  "Перевод в покрытые лесом земли",
  "Доращивание",
  "Списание",
];

const INVENTORY_TYPES = new Set([
  "Инвентаризация 1-го года",
  "Инвентаризация 3-го года",
  "Внеплановая инвентаризация",
  "Инвентаризация на перевод",
]);

const STATUS_TRIGGER_TYPES = {
  "Перевод в покрытые лесом земли": "переведён",
  // "Списание" не меняет статус автоматически: участок считается списанным
  // только после одобрения лесхоза и оформления акта списания.
};

const UCHASTOK_FIELDS = [
  "lesnichestvo", "kvartal", "vydel", "vydel_staryy", "podvydel", "ploshad", "kategoriya_ploshadi",
  "tlu", "god_sozdaniya", "metod_sozdaniya", "sposob_obrabotki", "glavnaya_poroda",
  "sostav_formula", "shema_mezhdu_ryadami", "shema_v_ryadu", "gustota_posadki",
  "posadochnyy_material", "normativ_perevoda", "naznachenie_plantatsii", "primechaniya",
  "chasti_json", "vid_kultur",
];

const NUMERIC_FIELDS = new Set([
  "ploshad", "gustota_posadki", "normativ_perevoda", "shema_mezhdu_ryadami", "shema_v_ryadu",
]);

// Значения — как в графах ведомостей текущих изменений (прил. 7 к приказу №130).
const METOD_SOZDANIYA = [
  "посадка",
  "посадка механизированная",
  "посадка ручная",
  "посев механизированный",
  "посев ручной",
  "аэросев",
  "созданы ЗКС",
  "селекционным материалом",
];

const SPOSOB_OBRABOTKI = ["сплошная", "полосами", "бороздами", "площадками", "без обработки"];

const SELECT_CLASS =
  "w-full bg-surface border border-border focus:border-pine rounded-[10px] px-2.5 h-9 text-[13.5px] text-ink outline-none transition-colors";

function parseChasti(text) {
  try {
    const parsed = JSON.parse(text || "[]");
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

/**
 * Части участка по таксационным выделам — для ведомостей текущих изменений
 * (прил. 4, 7, 14): культура в нескольких выделах идёт в ведомость строкой
 * на каждый выдел со своим подвыделом и площадью.
 */
function ChastiEditor({ value, onChange, vydel }) {
  const chasti = parseChasti(value);
  const save = (next) => onChange(next.length ? JSON.stringify(next) : "");
  const setPart = (i, key, v) => save(chasti.map((c, j) => (j === i ? { ...c, [key]: v } : c)));
  const vydely = String(vydel || "").split(/[,;\s]+/).filter(Boolean);
  const total = chasti.reduce((sum, c) => sum + (Number(String(c.ploshad ?? "").replace(",", ".")) || 0), 0);
  return (
    <div className="flex flex-col gap-2">
      <div className="text-[11.5px] font-semibold text-muted">
        Части по выделам (для ведомостей текущих изменений, если участок в нескольких выделах)
      </div>
      {chasti.length === 0 && vydely.length > 1 && (
        <div className="text-xs text-oak">
          Участок в {vydely.length} выделах ({vydely.join(", ")}) — нажмите «Разбить по выделам» и впишите площадь каждой части.
        </div>
      )}
      {chasti.map((c, i) => (
        <div key={i} className="flex gap-2 items-end">
          <TextField label={i === 0 ? "Выдел" : undefined} value={c.vydel ?? ""} onChange={(e) => setPart(i, "vydel", e.target.value)} className="w-24" />
          <TextField label={i === 0 ? "Подвыдел" : undefined} value={c.podvydel ?? ""} onChange={(e) => setPart(i, "podvydel", e.target.value)} className="w-28" />
          <TextField label={i === 0 ? "Площадь, га" : undefined} value={c.ploshad ?? ""} onChange={(e) => setPart(i, "ploshad", e.target.value)} className="w-28" />
          <Button variant="ghost" size="sm" onClick={() => save(chasti.filter((_, j) => j !== i))}>Убрать</Button>
        </div>
      ))}
      <div className="flex items-center gap-3">
        <Button variant="secondary" size="sm" onClick={() => save([...chasti, { vydel: "", podvydel: "", ploshad: "" }])}>
          Добавить часть
        </Button>
        {chasti.length === 0 && vydely.length > 1 && (
          <Button
            variant="secondary"
            size="sm"
            onClick={() => save(vydely.map((v) => ({ vydel: v, podvydel: "", ploshad: "" })))}
          >
            Разбить по выделам ({vydely.join(", ")})
          </Button>
        )}
        {chasti.length > 0 && <span className="text-xs text-muted">Сумма частей: {Math.round(total * 100) / 100} га</span>}
      </div>
    </div>
  );
}

/** Выпадающий список, который не теряет значение не из списка (старые записи). */
function SelectField({ label, value, onChange, options }) {
  const all = value && !options.includes(value) ? [value, ...options] : options;
  return (
    <div>
      <label className="block text-[11.5px] font-semibold text-muted mb-1">{label}</label>
      <select value={value} onChange={onChange} className={SELECT_CLASS}>
        <option value="">—</option>
        {all.map((o) => (
          <option key={o} value={o}>{o}</option>
        ))}
      </select>
    </div>
  );
}

// Вид культур — цвет участка на карте (QGIS, приложение). Пусто — по
// назначению плантации / методу создания, иначе «Лесные культуры».
function VidKulturField({ value, onChange }) {
  const { vidy_kultur: vidy } = useLegendy();
  const current = vidy.find((v) => v.kod === value);
  return (
    <div>
      <label className="block text-[11.5px] font-semibold text-muted mb-1">Вид культур</label>
      <div className="flex items-center gap-1.5">
        <span
          className="inline-block w-3 h-3 rounded-full border border-border shrink-0"
          style={{ background: current ? current.color : "#9e9e9e" }}
        />
        <select value={value || ""} onChange={onChange} className={SELECT_CLASS}>
          <option value="">Авто (обычные, плантационные по назначению)</option>
          {vidy.map((v) => (
            <option key={v.kod} value={v.kod}>{v.label}</option>
          ))}
        </select>
      </div>
    </div>
  );
}

function emptyUchastokForm() {
  return Object.fromEntries(UCHASTOK_FIELDS.map((k) => [k, ""]));
}

function fieldsFromUchastok(u) {
  return Object.fromEntries(UCHASTOK_FIELDS.map((k) => [k, u[k] ?? ""]));
}

/** Числовые поля отправляем как числа (или null, если пусто) — остальные как строки. */
function payloadFromForm(form) {
  const out = {};
  for (const k of UCHASTOK_FIELDS) {
    const v = form[k];
    if (NUMERIC_FIELDS.has(k)) {
      out[k] = v === "" ? null : Number(v);
    } else {
      out[k] = v;
    }
  }
  return out;
}

function UchastokFormFields({ form, setForm }) {
  const setField = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));
  const a = Number(form.shema_mezhdu_ryadami);
  const b = Number(form.shema_v_ryadu);
  const gustotaPoShema = a > 0 && b > 0 ? Math.round(10000 / (a * b)) : null;
  return (
    <div className="flex flex-col gap-4">
      <div className="grid gap-4 grid-cols-[repeat(auto-fill,minmax(190px,1fr))]">
        <TextField label="Лесничество" value={form.lesnichestvo} onChange={setField("lesnichestvo")} />
        <TextField label="Квартал" value={form.kvartal} onChange={setField("kvartal")} />
        <TextField label="Выдел (по действующей таксации)" value={form.vydel} onChange={setField("vydel")} />
      </div>
      <div className="grid gap-4 grid-cols-[repeat(auto-fill,minmax(190px,1fr))]">
        <TextField label="Старый выдел (до таксации)" value={form.vydel_staryy} onChange={setField("vydel_staryy")} />
        <TextField label="Подвыдел" placeholder="например, 15.1" value={form.podvydel} onChange={setField("podvydel")} />
      </div>
      <div className="grid gap-4 grid-cols-[repeat(auto-fill,minmax(190px,1fr))]">
        <TextField label="Площадь, га" type="number" step="0.01" value={form.ploshad} onChange={setField("ploshad")} />
        <TextField label="Категория площади" value={form.kategoriya_ploshadi} onChange={setField("kategoriya_ploshadi")} />
        <VidKulturField value={form.vid_kultur} onChange={setField("vid_kultur")} />
        <TextField label="ТЛУ" value={form.tlu} onChange={setField("tlu")} />
      </div>
      <div className="grid gap-4 grid-cols-[repeat(auto-fill,minmax(190px,1fr))]">
        <TextField label="Год создания" value={form.god_sozdaniya} onChange={setField("god_sozdaniya")} />
        <SelectField label="Метод создания" value={form.metod_sozdaniya} onChange={setField("metod_sozdaniya")} options={METOD_SOZDANIYA} />
        <SelectField label="Способ обработки почвы" value={form.sposob_obrabotki} onChange={setField("sposob_obrabotki")} options={SPOSOB_OBRABOTKI} />
      </div>
      <div className="grid gap-4 grid-cols-[repeat(auto-fill,minmax(190px,1fr))]">
        <TextField label="Главная порода" value={form.glavnaya_poroda} onChange={setField("glavnaya_poroda")} />
        <TextField label="Формула состава" value={form.sostav_formula} onChange={setField("sostav_formula")} />
      </div>
      <div className="grid gap-4 grid-cols-[repeat(auto-fill,minmax(190px,1fr))]">
        <TextField label="Схема: между рядами, м" type="number" step="0.1" value={form.shema_mezhdu_ryadami} onChange={setField("shema_mezhdu_ryadami")} />
        <TextField label="Схема: в ряду, м" type="number" step="0.1" value={form.shema_v_ryadu} onChange={setField("shema_v_ryadu")} />
        <TextField
          label="Густота посадки, шт/га"
          type="number"
          step="1"
          value={form.gustota_posadki}
          onChange={setField("gustota_posadki")}
          hint={gustotaPoShema ? `По схеме: ${gustotaPoShema}` : undefined}
        />
      </div>
      <div className="grid gap-4 grid-cols-[repeat(auto-fill,minmax(190px,1fr))]">
        <TextField label="Посадочный материал" placeholder="например, Е сн ЗКС, Б сн" value={form.posadochnyy_material} onChange={setField("posadochnyy_material")} />
        <TextField label="Норматив перевода, шт/га" type="number" step="1" value={form.normativ_perevoda} onChange={setField("normativ_perevoda")} />
        <TextField label="Назначение плантации" placeholder="только для плантаций" value={form.naznachenie_plantatsii} onChange={setField("naznachenie_plantatsii")} />
      </div>
      <ChastiEditor vydel={form.vydel} value={form.chasti_json} onChange={(v) => setForm((f) => ({ ...f, chasti_json: v }))} />
      <TextAreaField label="Примечания" rows={2} value={form.primechaniya} onChange={setField("primechaniya")} />
    </div>
  );
}

function CreateUchastokModal({ open, onClose, onCreated }) {
  const toast = useToast();
  const [form, setForm] = useState(emptyUchastokForm());
  const [submitting, setSubmitting] = useState(false);

  const handleClose = () => {
    if (submitting) return;
    setForm(emptyUchastokForm());
    onClose();
  };

  const handleSubmit = async () => {
    setSubmitting(true);
    try {
      const { id } = await api.post("/lesokultury/uchastki", payloadFromForm(form));
      toast.show({ tone: "success", title: "Участок создан" });
      setForm(emptyUchastokForm());
      onClose();
      onCreated(id);
    } catch (e) {
      toast.show({ tone: "danger", title: "Не удалось создать участок", description: e.message });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={handleClose}
      title="Новый участок лесных культур"
      size="lg"
      footer={
        <>
          <Button variant="ghost" onClick={handleClose} disabled={submitting}>Отмена</Button>
          <Button variant="primary" onClick={handleSubmit} loading={submitting}>Создать</Button>
        </>
      }
    >
      <UchastokFormFields form={form} setForm={setForm} />
    </Modal>
  );
}

// Доп. поля мероприятий для ведомостей текущих изменений (приказ №130):
// «Перевод» — графы прил. 4, «Списание» — прил. 14. Уходят в dannye.
const EXTRA_FIELDS = {
  "Перевод в покрытые лесом земли": {
    group: "taksatsiya",
    title: "Таксация при переводе",
    fields: [
      { key: "nomer_kartochki", label: "№ полевой карточки" },
      { key: "ploshad", label: "Площадь перевода, га", numeric: true },
      { key: "podvydel", label: "Подвыдел" },
      { key: "sostav", label: "Состав" },
      { key: "vozrast", label: "Возраст, лет", numeric: true },
      { key: "vysota", label: "Высота, м", numeric: true },
      { key: "diametr", label: "Диаметр, см", numeric: true },
      { key: "polnota", label: "Полнота", numeric: true },
    ],
  },
  "Доращивание": {
    title: "Доращивание",
    fields: [{ key: "do_goda", label: "До какого года", numeric: true }],
  },
  "Списание": {
    title: "Списание",
    fields: [
      { key: "prichina", label: "Причина списания" },
      { key: "akt_nomer", label: "№ акта" },
      { key: "akt_data", label: "Дата акта", placeholder: "ДД.ММ.ГГГГ" },
      { key: "vid_zemel", label: "Вид земель после списания" },
    ],
  },
};

const EXTRA_LABELS = Object.fromEntries(
  Object.values(EXTRA_FIELDS).flatMap((g) => g.fields.map((f) => [f.key, f.label]))
);

function dannyeFromExtra(tip, extra) {
  const spec = EXTRA_FIELDS[tip];
  if (!spec) return undefined;
  const values = {};
  for (const f of spec.fields) {
    const v = (extra[f.key] ?? "").toString().trim();
    if (v === "") continue;
    values[f.key] = f.numeric ? Number(v.replace(",", ".")) : v;
  }
  if (Object.keys(values).length === 0) return undefined;
  return spec.group ? { [spec.group]: values } : values;
}

// Поля доп. блока (перевод/доращивание/списание) из сохранённых dannye — для правки.
function extraFromDannye(tip, dannye) {
  const spec = EXTRA_FIELDS[tip];
  if (!spec || !dannye) return {};
  const src = spec.group ? dannye[spec.group] || {} : dannye;
  const out = {};
  for (const f of spec.fields) if (src[f.key] !== undefined && src[f.key] !== null) out[f.key] = String(src[f.key]);
  return out;
}

// dannye для правки: полевую карточку с телефона (пробы, результаты) не трогаем,
// заменяем только поля доп. блока текущего типа.
function dannyeDlyaPravki(tip, extra, old) {
  const d = { ...(old || {}) };
  const spec = EXTRA_FIELDS[tip];
  if (spec) {
    const nov = dannyeFromExtra(tip, extra);
    if (spec.group) {
      if (nov) d[spec.group] = nov[spec.group];
      else delete d[spec.group];
    } else {
      for (const f of spec.fields) delete d[f.key];
      Object.assign(d, nov || {});
    }
  }
  return Object.keys(d).length ? d : null;
}

/** Форма записи журнала: без zapis — добавление, с zapis — правка. */
function AddMeropriyatieForm({ uchastokId, zapis, onAdded, onStatusChanged, onCancel }) {
  const toast = useToast();
  const z = zapis || {};
  const [tip, setTip] = useState(z.tip || MEROPRIYATIE_TYPES[0]);
  const [data, setData] = useState(z.data || "");
  const [prizhivaemost, setPrizhivaemost] = useState(z.prizhivaemost_pct ?? "");
  const [kolichestvo, setKolichestvo] = useState(z.kolichestvo_na_ga ?? "");
  const [sostavFakt, setSostavFakt] = useState(z.sostav_fakt || "");
  const [primechaniya, setPrimechaniya] = useState(z.primechaniya || "");
  const [extra, setExtra] = useState(() => extraFromDannye(z.tip, z.dannye));
  const [ispolniteli, setIspolniteli] = useState(() => ({
    ids: (z.ispolniteli || []).filter((i) => i.id).map((i) => i.id),
    storonnie: (z.ispolniteli || []).filter((i) => !i.id).map((i) => i.fio),
  }));
  const tipy = z.tip && !MEROPRIYATIE_TYPES.includes(z.tip) ? [z.tip, ...MEROPRIYATIE_TYPES] : MEROPRIYATIE_TYPES;
  const [submitting, setSubmitting] = useState(false);

  const isInventory = INVENTORY_TYPES.has(tip);
  const extraSpec = EXTRA_FIELDS[tip];

  const handleAdd = async () => {
    if (!data.trim()) {
      toast.show({ tone: "warning", title: "Укажите дату мероприятия" });
      return;
    }
    setSubmitting(true);
    if (zapis) {
      try {
        await api.put(`/lesokultury/meropriyatiya/${zapis.id}`, {
          tip,
          data: data.trim(),
          prizhivaemost_pct: isInventory && prizhivaemost !== "" ? Number(String(prizhivaemost).replace(",", ".")) : null,
          kolichestvo_na_ga: isInventory && kolichestvo !== "" ? Number(String(kolichestvo).replace(",", ".")) : null,
          sostav_fakt: isInventory ? sostavFakt : "",
          primechaniya,
          dannye: dannyeDlyaPravki(tip, extra, zapis.dannye),
          ispolniteli_ids: ispolniteli.ids,
          storonnie: ispolniteli.storonnie,
        });
        const novyyStatus = tip !== zapis.tip && STATUS_TRIGGER_TYPES[tip];
        if (novyyStatus) await api.patch(`/lesokultury/uchastki/${uchastokId}`, { status: novyyStatus });
        toast.show({ tone: "success", title: "Запись исправлена" });
        onAdded();
        if (novyyStatus) onStatusChanged();
      } catch (e) {
        toast.show({ tone: "danger", title: "Не удалось сохранить запись", description: e.message });
      } finally {
        setSubmitting(false);
      }
      return;
    }
    try {
      const dannye = dannyeFromExtra(tip, extra);
      const telo = {
        ...(dannye ? { dannye } : {}),
        ...(ispolniteli.ids.length ? { ispolniteli_ids: ispolniteli.ids } : {}),
        ...(ispolniteli.storonnie.length ? { storonnie: ispolniteli.storonnie } : {}),
      };
      await api.post(`/lesokultury/uchastki/${uchastokId}/meropriyatiya`, Object.keys(telo).length ? telo : undefined, {
        tip,
        data: data.trim(),
        prizhivaemost_pct: isInventory && prizhivaemost !== "" ? Number(prizhivaemost) : undefined,
        kolichestvo_na_ga: isInventory && kolichestvo !== "" ? Number(kolichestvo) : undefined,
        sostav_fakt: isInventory ? sostavFakt : "",
        primechaniya,
      });
      // Как и в desktop (screens/lesokultury/screen.py:_save) — эти два типа
      // мероприятия автоматически переводят статус участка.
      if (STATUS_TRIGGER_TYPES[tip]) {
        await api.patch(`/lesokultury/uchastki/${uchastokId}`, { status: STATUS_TRIGGER_TYPES[tip] });
      }
      toast.show({ tone: "success", title: "Запись добавлена в журнал" });
      setData("");
      setPrizhivaemost("");
      setKolichestvo("");
      setSostavFakt("");
      setPrimechaniya("");
      setExtra({});
      setIspolniteli({ ids: [], storonnie: [] });
      onAdded();
      if (STATUS_TRIGGER_TYPES[tip]) onStatusChanged();
    } catch (e) {
      toast.show({ tone: "danger", title: "Не удалось добавить запись", description: e.message });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex flex-col gap-3 bg-surface-alt rounded-md p-4">
      <div className="grid gap-3 grid-cols-[repeat(auto-fill,minmax(190px,1fr))]">
        <div>
          <label className="block text-[11.5px] font-semibold text-muted mb-1">Тип мероприятия</label>
          <select
            value={tip}
            onChange={(e) => setTip(e.target.value)}
            className={SELECT_CLASS}
          >
            {tipy.map((t) => (
              <option key={t} value={t}>{t}</option>
            ))}
          </select>
        </div>
        <DateField label="Дата" value={data} onChange={setData} />
        <TextField
          label="Приживаемость, %"
          type="number"
          value={prizhivaemost}
          onChange={(e) => setPrizhivaemost(e.target.value)}
          disabled={!isInventory}
        />
      </div>
      <div className="grid gap-3 grid-cols-[repeat(auto-fill,minmax(190px,1fr))]">
        <TextField
          label="Кол-во на 1 га, шт"
          type="number"
          value={kolichestvo}
          onChange={(e) => setKolichestvo(e.target.value)}
          disabled={!isInventory}
        />
        <TextField
          label="Фактический состав"
          value={sostavFakt}
          onChange={(e) => setSostavFakt(e.target.value)}
          disabled={!isInventory}
        />
      </div>
      {extraSpec && (
        <div>
          <div className="text-[11.5px] font-semibold text-pine mb-1.5">{extraSpec.title}</div>
          <div className="grid gap-3 grid-cols-[repeat(auto-fill,minmax(150px,1fr))]">
            {extraSpec.fields.map((f) => (
              <TextField
                key={f.key}
                label={f.label}
                placeholder={f.placeholder}
                inputMode={f.numeric ? "decimal" : undefined}
                value={extra[f.key] ?? ""}
                onChange={(e) => setExtra((x) => ({ ...x, [f.key]: e.target.value }))}
              />
            ))}
          </div>
        </div>
      )}
      <IspolniteliPicker value={ispolniteli} onChange={setIspolniteli} label="Кто делал (попадёт в «Журнал выполненных работ»)" />
      <TextAreaField label="Примечания" rows={2} value={primechaniya} onChange={(e) => setPrimechaniya(e.target.value)} />
      <div className="flex gap-2">
        <Button variant={zapis ? "primary" : "secondary"} size="sm" onClick={handleAdd} loading={submitting}>
          {zapis ? "Сохранить изменения" : "Добавить запись"}
        </Button>
        {onCancel && <Button variant="secondary" size="sm" onClick={onCancel}>Отмена</Button>}
      </div>
    </div>
  );
}

/** Ячейка «Кто делал»: список + правка (и для старых записей). */
function IspolniteliYacheyka({ zapis, onSaved }) {
  const toast = useToast();
  const [edit, setEdit] = useState(false);
  const [val, setVal] = useState({ ids: [], storonnie: [] });
  const isp = zapis.ispolniteli || [];
  const nachat = () => {
    setVal({ ids: isp.filter((i) => i.id).map((i) => i.id), storonnie: isp.filter((i) => !i.id).map((i) => i.fio) });
    setEdit(true);
  };
  const save = async () => {
    try {
      await api.put(`/lesokultury/meropriyatiya/${zapis.id}/ispolniteli`, { sotrudnik_ids: val.ids, storonnie: val.storonnie });
      setEdit(false);
      onSaved();
    } catch (e) {
      toast.show({ tone: "danger", title: "Не удалось сохранить", description: e.message });
    }
  };
  if (edit) {
    return (
      <div className="min-w-[220px] flex flex-col gap-1.5">
        <IspolniteliPicker value={val} onChange={setVal} label="" />
        <div className="flex gap-1.5">
          <Button size="sm" variant="primary" onClick={save}>Сохранить</Button>
          <Button size="sm" variant="secondary" onClick={() => setEdit(false)}>Отмена</Button>
        </div>
      </div>
    );
  }
  return (
    <div className="text-sm">
      {isp.length ? isp.map((i) => <div key={i.fio}>👷 <ChelovekLink id={i.id} fio={i.fio} className="font-normal" />{!i.id && <span className="text-muted-2 text-xs"> (сторонний)</span>}</div>) : <span className="text-muted">—</span>}
      <button className="text-xs text-pine hover:underline" onClick={nachat}>{isp.length ? "изменить" : "＋ указать"}</button>
    </div>
  );
}

/**
 * «Связи участка» (шаг 2 разбора «сайт разбросан», 04.11.2026): выдел в
 * Таксации, пробы рубок ухода на этом участке и кто здесь работал — по
 * клику на свои экраны. Сервер: GET /lesokultury/uchastki/{id}/svyazi.
 */
function SvyaziUchastka({ uchastokId, lesnichestvo }) {
  const [d, setD] = useState(null);
  useEffect(() => {
    setD(null);
    api.get(`/lesokultury/uchastki/${uchastokId}/svyazi`).then(setD).catch(() => setD({ proby: [], lyudi: [] }));
  }, [uchastokId]);
  if (!d) return null;
  return (
    <div className="rounded-lg border border-border bg-surface-alt px-4 py-3 flex flex-col gap-2 text-[13px]">
      <div className="flex items-center gap-2 flex-wrap">
        <span className="font-ui font-extrabold text-pine text-[14px]">Связи участка</span>
        {d.kvartal && (
          <button type="button" onClick={() => openVydel(d.kvartal, d.vydel, lesnichestvo || d.lesnichestvo)}
            className="h-7 px-2.5 rounded-md border border-border bg-surface text-[12.5px] font-semibold text-muted hover:border-pine hover:text-pine">
            🌲 Жизнь выдела кв.{d.kvartal} выд.{d.vydel}
          </button>
        )}
        <button type="button" onClick={() => openScreen("uhody")}
          className="h-7 px-2.5 rounded-md border border-border bg-surface text-[12.5px] font-semibold text-muted hover:border-pine hover:text-pine">
          ✂️ Рубки ухода
        </button>
      </div>
      <div>
        <span className="text-muted-2">✂️ Пробы рубок ухода: </span>
        {d.proby.length === 0 ? <span className="text-muted">на этом участке и выделе проб нет</span> : d.proby.map((p, i) => (
          <React.Fragment key={p.id}>
            {i > 0 && " · "}
            <button type="button" onClick={() => openScreen("uhody", { p: p.id })}
              className="text-pine font-semibold hover:underline decoration-dotted underline-offset-2">
              №{p.id}{p.data ? ` от ${p.data}` : ""} — {p.zakryta ? "✅ закрыта" : p.pct != null ? `⏳ ${p.pct}%` : "📝 заложена"}
              {!p.privyazana && <span className="text-muted-2 font-normal"> (на выделе кв.{p.kvartal} выд.{p.vydel})</span>}
            </button>
          </React.Fragment>
        ))}
      </div>
      <div>
        <span className="text-muted-2">👷 Кто здесь работал: </span>
        {d.lyudi.length === 0 ? <span className="text-muted">пока никого не записано («Кто делал» в журнале или отчёт с телефона)</span> : d.lyudi.map((x, i) => (
          <React.Fragment key={`${x.id}-${x.fio}`}>
            {i > 0 && ", "}
            <ChelovekLink id={x.id} fio={x.fio} className="font-semibold" />
            <span className="text-muted-2 text-xs"> ({x.raz}×{x.posledniy ? `, посл. ${x.posledniy}` : ""})</span>
          </React.Fragment>
        ))}
      </div>
    </div>
  );
}

function UchastokDetail({ uchastokId, onListChanged }) {
  const toast = useToast();
  const [loading, setLoading] = useState(true);
  const [uchastok, setUchastok] = useState(null);
  const [form, setForm] = useState(null);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [meropriyatiya, setMeropriyatiya] = useState([]);
  const [logLoading, setLogLoading] = useState(false);
  const [pravka, setPravka] = useState(null); // запись журнала в окне правки

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const u = await api.get(`/lesokultury/uchastki/${uchastokId}`);
      setUchastok(u);
      setForm(fieldsFromUchastok(u));
    } catch (e) {
      toast.show({ tone: "danger", title: "Не удалось загрузить участок", description: e.message });
    } finally {
      setLoading(false);
    }
  }, [uchastokId]); // eslint-disable-line react-hooks/exhaustive-deps

  const loadLog = useCallback(async () => {
    setLogLoading(true);
    try {
      const rows = await api.get(`/lesokultury/uchastki/${uchastokId}/meropriyatiya`);
      setMeropriyatiya(rows || []);
    } catch (e) {
      setMeropriyatiya([]);
    } finally {
      setLogLoading(false);
    }
  }, [uchastokId]);

  useEffect(() => {
    load();
    loadLog();
  }, [load, loadLog]);

  const handleSave = async () => {
    setSaving(true);
    try {
      await api.patch(`/lesokultury/uchastki/${uchastokId}`, payloadFromForm(form));
      toast.show({ tone: "success", title: "Изменения сохранены" });
      onListChanged();
    } catch (e) {
      toast.show({ tone: "danger", title: "Не удалось сохранить", description: e.message });
    } finally {
      setSaving(false);
    }
  };

  const handleStatusChange = async (status) => {
    if (status === "списан") {
      const ok = window.confirm(
        "Оформить списание участка?\n\nСписывать можно только после одобрения лесхоза и выдачи акта списания. Если акт уже оформлен, нажмите OK."
      );
      if (!ok) return;
    }
    setSaving(true);
    try {
      await api.patch(`/lesokultury/uchastki/${uchastokId}`, { status });
      toast.show({ tone: "success", title: status === "списан" ? "Участок списан (акт оформлен)" : "Статус обновлён" });
      onListChanged();
      await load();
    } catch (e) {
      toast.show({ tone: "danger", title: "Не удалось изменить статус", description: e.message });
    } finally {
      setSaving(false);
    }
  };

  const udalitZapis = async (r) => {
    if (!window.confirm(`Удалить запись «${r.tip}» от ${r.data || "—"}? Она уйдёт и из «Журнала выполненных работ».`)) return;
    try {
      await api.delete(`/lesokultury/meropriyatiya/${r.id}`);
      toast.show({ tone: "success", title: "Запись удалена" });
      loadLog();
    } catch (e) {
      toast.show({ tone: "danger", title: "Не удалось удалить", description: e.message });
    }
  };

  const handleDelete = async () => {
    // Разбор 09.11.2026: без «Вы уверены?» — удаление сразу, а в
    // уведомлении 10 секунд кнопка «↩ Вернуть» (и 30 дней — Корзина).
    setDeleting(true);
    try {
      const res = await api.delete(`/lesokultury/uchastki/${uchastokId}`);
      toast.show({
        tone: "success", title: "Участок удалён", description: "Вернуть можно в «Корзине» 30 дней",
        duration: 10000,
        action: res?.korzina_id ? {
          label: "↩ Вернуть",
          onClick: () => api.post(`/korzina/${res.korzina_id}/restore`)
            .then(() => { toast.show({ tone: "success", title: "Вернул на место" }); onListChanged(true); })
            .catch((e) => toast.show({ tone: "danger", title: "Не удалось вернуть", description: e.message })),
        } : undefined,
      });
      onListChanged(true);
    } catch (e) {
      toast.show({ tone: "danger", title: "Не удалось удалить", description: e.message });
      setDeleting(false);
    }
  };

  if (loading || !form) {
    return (
      <Card>
        <div className="flex items-center justify-center py-20">
          <div className="h-6 w-6 rounded-full border-2 border-pine border-t-transparent animate-spin" />
        </div>
      </Card>
    );
  }

  return (
    <Card>
      <div className="flex flex-col gap-5">
        <div className="flex items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="font-ui font-extrabold text-pine text-[16px]">
                Кв. {uchastok.kvartal || "—"} / Выд. {uchastok.vydel || "—"}
              </h2>
              <StatusBadge status={uchastok.status} />
            </div>
            <p className="text-muted text-sm mt-0.5">{uchastok.lesnichestvo || "—"} · заведён {(uchastok.created_at || "").slice(0, 10).split("-").reverse().join(".") || "—"}</p>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <QgisButton tip="lesokultury" id={uchastok.id} kvartal={uchastok.kvartal} vydel={String(uchastok.vydel || "").split(/[,;]/)[0]}
              lesnichestvo={uchastok.lesnichestvo} nazvanie={`кв. ${uchastok.kvartal || "—"} / выд. ${uchastok.vydel || "—"}`} />
            {uchastok.status !== "активен" && (
              <Button variant="secondary" size="sm" onClick={() => handleStatusChange("активен")} disabled={saving}>
                ↩ Вернуть в активные
              </Button>
            )}
            {uchastok.status !== "переведён" && (
              <Button variant="secondary" size="sm" onClick={() => handleStatusChange("переведён")} disabled={saving}>
                🌲 В покрытые лесом
              </Button>
            )}
            {uchastok.status !== "списан" && (
              <Button variant="secondary" size="sm" onClick={() => handleStatusChange("списан")} disabled={saving}>
                🗄️ Оформить списание (акт)
              </Button>
            )}
            <Button variant="danger" size="sm" onClick={handleDelete} loading={deleting}>Удалить</Button>
          </div>
        </div>

        <SvyaziUchastka uchastokId={uchastokId} lesnichestvo={uchastok.lesnichestvo} />

        <UchastokFormFields form={form} setForm={setForm} />

        <div>
          <Button variant="primary" onClick={handleSave} loading={saving}>Сохранить изменения</Button>
        </div>

        <KonturBlock
          path={`/lesokultury/uchastki/${uchastokId}/kontur`}
          title="Схема-чертёж (контур участка) — на карте участок будет показан им, а не всем выделом"
        />

        <ProbyBlock uchastokId={uchastokId} />

        <div>
          <h3 className="font-ui font-extrabold text-pine text-[14px] mb-3">Журнал мероприятий</h3>
          <AddMeropriyatieForm
            uchastokId={uchastokId}
            onAdded={loadLog}
            onStatusChanged={async () => {
              await load();
              onListChanged();
            }}
          />
          <div className="mt-4">
            <DataTable
              loading={logLoading}
              columns={[
                { key: "tip", header: "Тип", render: (r) => (
                  <span>{r.tip}{r.proba_id ? <span className="ml-1.5 text-xs text-pine" title={`Заведено автоматически из пробы рубок ухода №${r.proba_id}`}>· проба №{r.proba_id}</span> : null}</span>
                ) },
                { key: "data", header: "Дата" },
                { key: "prizhivaemost_pct", header: "Приживаемость, %", render: (r) => r.prizhivaemost_pct ?? "—" },
                { key: "kolichestvo_na_ga", header: "Шт/га", render: (r) => r.kolichestvo_na_ga ?? "—" },
                { key: "sostav_fakt", header: "Состав факт.", render: (r) => r.sostav_fakt || "—" },
                { key: "ispolniteli", header: "Кто делал", render: (r) => (
                  <IspolniteliYacheyka zapis={r} onSaved={loadLog} />
                ) },
                { key: "primechaniya", header: "Примечания", render: (r) => (
                  <div>
                    <div>{r.primechaniya || "—"}</div>
                    {r.avtor_fio && <div className="text-xs text-muted mt-0.5">📱 {r.avtor_fio}</div>}
                    {r.dannye && <FieldCardDetails dannye={r.dannye} />}
                  </div>
                ) },
                { key: "deystviya", header: "", render: (r) => (
                  <div className="flex gap-1 whitespace-nowrap">
                    <button className="px-1.5 py-0.5 rounded hover:bg-hover" title="Исправить запись" onClick={() => setPravka(r)}>✏️</button>
                    <button className="px-1.5 py-0.5 rounded hover:bg-hover" title="Удалить запись" onClick={() => udalitZapis(r)}>🗑</button>
                  </div>
                ) },
              ]}
              rows={meropriyatiya}
              emptyTitle="Журнал пуст"
              emptyDescription="Добавьте первую запись формой выше — например, техническую приёмку."
            />
          </div>
          <Modal open={!!pravka} onClose={() => setPravka(null)} title={pravka ? `Исправить запись: ${pravka.tip}` : ""}>
            {pravka && (
              <>
                {pravka.proba_id ? (
                  <div className="text-xs text-muted mb-2">Запись заведена пробой рубок ухода №{pravka.proba_id} — если снять с пробы отметку «закрыта», запись удалится сама.</div>
                ) : null}
                <AddMeropriyatieForm
                  key={pravka.id}
                  uchastokId={uchastokId}
                  zapis={pravka}
                  onAdded={() => { setPravka(null); loadLog(); }}
                  onStatusChanged={async () => { await load(); onListChanged(); }}
                  onCancel={() => setPravka(null)}
                />
              </>
            )}
          </Modal>
        </div>
      </div>
    </Card>
  );
}

// Полевая карточка с телефона (инвентаризация/перевод): таблица проб и
// результаты по породам лежат в dannye — раньше на вебе видна была только
// текстовая сводка в «Примечаниях».
function DannyeValues({ values }) {
  const entries = Object.entries(values || {}).filter(([, v]) => v !== null && v !== undefined && v !== "");
  if (entries.length === 0) return null;
  return (
    <div className="text-xs text-ink mt-0.5">
      {entries.map(([k, v]) => `${EXTRA_LABELS[k] || k}: ${v}`).join(" · ")}
    </div>
  );
}

function FieldCardDetails({ dannye }) {
  const proby = dannye.proby || [];
  const rezultaty = dannye.rezultaty || [];
  const { taksatsiya, do_goda, prichina, akt_nomer, akt_data, vid_zemel } = dannye;
  const spisanie = { prichina, akt_nomer, akt_data, vid_zemel };
  const hasCard = proby.length > 0 || rezultaty.length > 0 || dannye.reshenie;
  return (
    <>
      {taksatsiya && <DannyeValues values={taksatsiya} />}
      {do_goda && <DannyeValues values={{ do_goda }} />}
      <DannyeValues values={spisanie} />
      {dannye.istochnik && <div className="text-xs text-muted mt-0.5">{dannye.istochnik}</div>}
      {hasCard && <FieldCardProby dannye={dannye} proby={proby} rezultaty={rezultaty} />}
    </>
  );
}

function FieldCardProby({ dannye, proby, rezultaty }) {
  return (
    <details className="mt-1">
      <summary className="text-xs text-pine cursor-pointer">Пробы и результаты с телефона</summary>
      <div className="mt-1.5 flex flex-col gap-2 text-xs">
        {proby.length > 0 && (
          <div>
            <div className="text-muted mb-0.5">Пробы{dannye.god ? ` · ${dannye.god}-й год` : ""}</div>
            {proby.map((p, i) => (
              <div key={i}>№{p.nomer} — {p.razmer}{p.karta_proba_id ? " · 📍 проба с карты" : ""}</div>
            ))}
          </div>
        )}
        {rezultaty.length > 0 && (
          <table className="border-collapse">
            <thead>
              <tr className="text-muted text-left">
                <th className="pr-3 font-normal">Порода</th>
                <th className="pr-3 font-normal">Высажено</th>
                <th className="pr-3 font-normal">Прижилось</th>
                <th className="font-normal">%</th>
              </tr>
            </thead>
            <tbody>
              {rezultaty.map((r, i) => (
                <tr key={i}>
                  <td className="pr-3">{r.poroda}</td>
                  <td className="pr-3">{r.vysazheno}</td>
                  <td className="pr-3">{r.prizhilos}</td>
                  <td>{r.vysazheno ? Math.round((r.prizhilos / r.vysazheno) * 1000) / 10 : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {dannye.reshenie && <div>Решение: {dannye.reshenie}</div>}
      </div>
    </details>
  );
}

// --------------------------------------------------------------------------- //
//   Разовая загрузка «Книги производства л/к» (.xls, по листу на год).
//   Сначала предпросмотр (в базу не пишет), потом «Загрузить». Повторная
//   загрузка той же книги дублей не создаёт — см. app/lesokultury_kniga.py.
// --------------------------------------------------------------------------- //
const KNIGA_FILTERS = [
  { key: "all", label: "Все", test: () => true },
  { key: "new", label: "Новые", test: (r) => r.deystvie === "новый" },
  { key: "est", label: "Уже в базе", test: (r) => r.deystvie !== "новый" },
  { key: "problem", label: "С замечаниями", test: (r) => r.problemy.length > 0 },
];

function itogKnigi(r) {
  if (r.status === "переведён") return `перевод ${r.perevod_god || ""}${r.perevod_kartochka ? `, карт. №${r.perevod_kartochka}` : ""}`;
  if (r.status === "списан") return `списание${r.spisat ? ` ${r.spisat}` : ""}`;
  if (r.dorashchivanie) return `доращивание ${r.dorashchivanie}`;
  return "растёт";
}

function KnigaImportModal({ open, onClose, onDone }) {
  const toast = useToast();
  const [file, setFile] = useState(null);
  const [lesnichestvo, setLesnichestvo] = useState("");
  const [godFrom, setGodFrom] = useState("2017");
  const [godTo, setGodTo] = useState(String(new Date().getFullYear()));
  const [preview, setPreview] = useState(null);
  const [overrides, setOverrides] = useState({});
  const [skip, setSkip] = useState(() => new Set());
  const [filter, setFilter] = useState("all");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);

  const reset = () => {
    setFile(null);
    setLesnichestvo("");
    setPreview(null);
    setOverrides({});
    setSkip(new Set());
    setFilter("all");
    setResult(null);
  };

  const handleClose = () => {
    if (busy) return;
    if (result) onDone();
    reset();
    onClose();
  };

  const formData = (withSkip) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("lesnichestvo", lesnichestvo.trim());
    fd.append("god_from", godFrom || "2017");
    fd.append("god_to", godTo || "2100");
    const ov = Object.fromEntries(Object.entries(overrides).filter(([, v]) => v.trim()));
    if (Object.keys(ov).length) fd.append("overrides", JSON.stringify(ov));
    if (withSkip && skip.size) fd.append("skip", JSON.stringify([...skip]));
    return fd;
  };

  const handlePreview = async () => {
    if (!file) {
      toast.show({ tone: "warning", title: "Выберите файл книги" });
      return;
    }
    if (!lesnichestvo.trim()) {
      toast.show({ tone: "warning", title: "Укажите лесничество" });
      return;
    }
    setBusy(true);
    try {
      setPreview(await api.upload("/lesokultury/import-kniga/preview", formData(false)));
    } catch (e) {
      toast.show({ tone: "danger", title: "Не удалось прочитать книгу", description: e.message });
    } finally {
      setBusy(false);
    }
  };

  const handleApply = async () => {
    const count = preview.rows.length - skip.size;
    if (!window.confirm(`Загрузить в базу ${count} участков из книги?`)) return;
    setBusy(true);
    try {
      setResult(await api.upload("/lesokultury/import-kniga/apply", formData(true)));
    } catch (e) {
      toast.show({ tone: "danger", title: "Не удалось загрузить", description: e.message });
    } finally {
      setBusy(false);
    }
  };

  const toggleSkip = (key) =>
    setSkip((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });

  const onFile = (e) => {
    const f = e.target.files?.[0] || null;
    setFile(f);
    setPreview(null);
    if (f && !lesnichestvo.trim()) setLesnichestvo(f.name.replace(/\.[^.]+$/, ""));
  };

  const summary = preview?.summary;
  const rows = preview ? preview.rows.filter(KNIGA_FILTERS.find((f) => f.key === filter).test) : [];
  const overridesChanged = preview && Object.values(overrides).some((v) => v.trim());

  let footer;
  if (result) {
    footer = <Button variant="primary" onClick={handleClose}>Готово</Button>;
  } else if (preview) {
    footer = (
      <>
        <Button variant="ghost" onClick={handleClose} disabled={busy}>Отмена</Button>
        <Button variant="secondary" onClick={handlePreview} loading={busy && !result} disabled={!overridesChanged}>
          Проверить с исправлениями
        </Button>
        <Button variant="primary" onClick={handleApply} loading={busy}>
          Загрузить {preview.rows.length - skip.size} уч.
        </Button>
      </>
    );
  } else {
    footer = (
      <>
        <Button variant="ghost" onClick={handleClose} disabled={busy}>Отмена</Button>
        <Button variant="primary" onClick={handlePreview} loading={busy}>Проверить книгу</Button>
      </>
    );
  }

  return (
    <Modal open={open} onClose={handleClose} title="Загрузка книги производства лесных культур" size="xl" footer={footer}>
      {result ? (
        <div className="flex flex-col gap-2 text-sm">
          <p>Создано участков: <b>{result.sozdano}</b></p>
          <p>Дополнено существующих: <b>{result.obnovleno}</b> (заполнены только пустые поля)</p>
          <p>Записей в журнал мероприятий: <b>{result.zapisey_v_zhurnal}</b></p>
          {result.propushcheno > 0 && <p>Пропущено по вашему выбору: <b>{result.propushcheno}</b></p>}
          <p className="text-muted">Повторная загрузка этой же книги дублей не создаст.</p>
        </div>
      ) : (
        <div className="flex flex-col gap-4">
          <div className="grid gap-3 grid-cols-[repeat(auto-fill,minmax(170px,1fr))] items-end">
            <div className="col-span-2">
              <label className="block text-[11.5px] font-semibold text-muted mb-1">Файл книги (.xls, .xlsx)</label>
              <input type="file" accept=".xls,.xlsx" onChange={onFile} className="text-sm" />
            </div>
            <TextField label="Лесничество" value={lesnichestvo} onChange={(e) => { setLesnichestvo(e.target.value); setPreview(null); }} />
            <TextField label="С года" type="number" value={godFrom} onChange={(e) => { setGodFrom(e.target.value); setPreview(null); }} />
            <TextField label="По год" type="number" value={godTo} onChange={(e) => { setGodTo(e.target.value); setPreview(null); }} />
          </div>

          {!preview && (
            <p className="text-sm text-muted">
              Сначала книга только проверяется: в базу ничего не пишется. Участки, которые уже есть в базе,
              находятся по кварталу, выделу (новому по таксации или старому) и году посадки; у них будут
              дописаны только пустые поля.
            </p>
          )}

          {summary && (
            <>
              <div className="text-sm flex flex-col gap-1">
                <div>
                  В книге <b>{summary.vsego}</b> уч. ({summary.ploshad} га): новых <b>{summary.novyh}</b>, уже в базе{" "}
                  <b>{summary.est_v_baze}</b>, с замечаниями <b>{summary.s_problemami}</b>.
                </div>
                <div className="text-muted">
                  По книге переведено за все годы: {summary.perevod.uchastkov} уч. / {summary.perevod.ploshad} га;
                  списано: {summary.spisanie.uchastkov} / {summary.spisanie.ploshad} га;
                  на доращивании: {summary.dorashchivanie.uchastkov} / {summary.dorashchivanie.ploshad} га.
                </div>
                {!summary.taksatsiya_proverena && (
                  <div className="text-oak">
                    Таксация этого лесничества в программе не найдена, поэтому выделы не сверены с ней.
                  </div>
                )}
              </div>

              <div className="flex flex-wrap gap-1.5">
                {KNIGA_FILTERS.map((f) => (
                  <button
                    key={f.key}
                    onClick={() => setFilter(f.key)}
                    className={[
                      "px-3 py-1 rounded-full text-xs border",
                      filter === f.key ? "bg-mint text-pine border-pine font-bold" : "border-border text-muted hover:bg-hover",
                    ].join(" ")}
                  >
                    {f.label} ({preview.rows.filter(f.test).length})
                  </button>
                ))}
              </div>

              <div className="max-h-[50vh] overflow-auto border border-border rounded-md">
                <table className="w-full text-xs border-collapse">
                  <thead className="sticky top-0 bg-surface-alt text-muted text-left">
                    <tr>
                      <th className="p-1.5 font-semibold" title="Загружать">✓</th>
                      <th className="p-1.5 font-semibold">Лист / стр.</th>
                      <th className="p-1.5 font-semibold">Кв.</th>
                      <th className="p-1.5 font-semibold">Выдел</th>
                      <th className="p-1.5 font-semibold">Старый выд.</th>
                      <th className="p-1.5 font-semibold">Га</th>
                      <th className="p-1.5 font-semibold">Состав</th>
                      <th className="p-1.5 font-semibold">Итог по книге</th>
                      <th className="p-1.5 font-semibold">В базе</th>
                      <th className="p-1.5 font-semibold">Замечания</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((r) => (
                      <tr key={r.key} className={["border-t border-border", skip.has(r.key) ? "opacity-50" : ""].join(" ")}>
                        <td className="p-1.5">
                          <input type="checkbox" checked={!skip.has(r.key)} onChange={() => toggleSkip(r.key)} className="accent-pine" />
                        </td>
                        <td className="p-1.5 whitespace-nowrap">{r.list} / {r.stroka}</td>
                        <td className="p-1.5">{r.kvartal}</td>
                        <td className="p-1.5">
                          <input
                            value={overrides[r.key] ?? r.vydel ?? ""}
                            onChange={(e) => setOverrides((o) => ({ ...o, [r.key]: e.target.value }))}
                            className="w-24 bg-surface border border-border focus:border-pine rounded px-1.5 h-7 outline-none"
                            title="Можно исправить выдел; затем «Проверить с исправлениями»"
                          />
                        </td>
                        <td className="p-1.5">{r.vydel_staryy || "—"}</td>
                        <td className="p-1.5">{r.ploshad}</td>
                        <td className="p-1.5">{r.sostav || "—"}</td>
                        <td className="p-1.5 whitespace-nowrap">{itogKnigi(r)}</td>
                        <td className="p-1.5">{r.deystvie === "новый" ? "новый" : r.kak_nayden}</td>
                        <td className="p-1.5 text-oak">{r.problemy.join("; ")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </div>
      )}
    </Modal>
  );
}

// --------------------------------------------------------------------------- //
//   Полевые карточки перевода в покрытые лесом земли (Word) -> таксация
//   для прил. 4 текущих изменений: состав, новый выдел (в скобках), возраст,
//   высота главной породы, диаметр 2 см, полнота по таблице молодняков.
//   См. app/kartochki_perevoda.py.
// --------------------------------------------------------------------------- //
const KARTOCHKI_FILTERS = [
  { key: "perevod", label: "Перевод", test: (r) => r.reshenie === "перевод" },
  { key: "problem", label: "С замечаниями", test: (r) => r.problemy.length > 0 },
  { key: "other", label: "Не переводятся / списание", test: (r) => r.reshenie !== "перевод" },
];

function KartochkiPerevodaModal({ open, onClose, onDone }) {
  const toast = useToast();
  const [file, setFile] = useState(null);
  const [god, setGod] = useState(String(new Date().getFullYear()));
  const [lesnichestvo, setLesnichestvo] = useState("");
  const [preview, setPreview] = useState(null);
  const [skip, setSkip] = useState(() => new Set());
  const [filter, setFilter] = useState("perevod");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);

  const reset = () => { setFile(null); setPreview(null); setSkip(new Set()); setFilter("perevod"); setResult(null); };
  const handleClose = () => {
    if (busy) return;
    if (result) onDone();
    reset();
    onClose();
  };
  const formData = (withSkip) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("god", god);
    fd.append("lesnichestvo", lesnichestvo.trim());
    if (withSkip && skip.size) fd.append("skip", JSON.stringify([...skip]));
    return fd;
  };
  const handlePreview = async () => {
    if (!file) {
      toast.show({ tone: "warning", title: "Выберите файл с карточками" });
      return;
    }
    setBusy(true);
    try {
      setPreview(await api.upload("/lesokultury/kartochki-perevoda/preview", formData(false)));
    } catch (e) {
      toast.show({ tone: "danger", title: "Не удалось прочитать карточки", description: e.message });
    } finally {
      setBusy(false);
    }
  };
  const k = preview ? preview.rows.filter((r) => r.reshenie === "перевод" && r.uchastok_id && !skip.has(r.key)).length : 0;
  const handleApply = async () => {
    if (!window.confirm(`Записать таксацию из ${k} карточек в переводы ${god} года?`)) return;
    setBusy(true);
    try {
      setResult(await api.upload("/lesokultury/kartochki-perevoda/apply", formData(true)));
    } catch (e) {
      toast.show({ tone: "danger", title: "Не удалось записать", description: e.message });
    } finally {
      setBusy(false);
    }
  };
  const toggleSkip = (key) =>
    setSkip((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });

  const s = preview?.summary;
  const rows = preview ? preview.rows.filter(KARTOCHKI_FILTERS.find((f) => f.key === filter).test) : [];
  const footer = result ? (
    <Button variant="primary" onClick={handleClose}>Готово</Button>
  ) : preview ? (
    <>
      <Button variant="ghost" onClick={handleClose} disabled={busy}>Отмена</Button>
      <Button variant="primary" onClick={handleApply} loading={busy} disabled={!k}>Записать {k} карт.</Button>
    </>
  ) : (
    <>
      <Button variant="ghost" onClick={handleClose} disabled={busy}>Отмена</Button>
      <Button variant="primary" onClick={handlePreview} loading={busy}>Проверить карточки</Button>
    </>
  );

  return (
    <Modal open={open} onClose={handleClose} title="Полевые карточки перевода в покрытые лесом земли" size="xl" footer={footer}>
      {result ? (
        <div className="flex flex-col gap-2 text-sm">
          <p>Дописана таксация в переводы: <b>{result.obnovleno}</b></p>
          {result.sozdano > 0 && <p>Заведено новых записей о переводе: <b>{result.sozdano}</b></p>}
          {result.propushcheno > 0 && <p>Пропущено по вашему выбору: <b>{result.propushcheno}</b></p>}
          <p className="text-muted">Проверьте прил. 4 на странице «Текущие изменения». Повторная загрузка тех же карточек дублей не создаёт.</p>
        </div>
      ) : (
        <div className="flex flex-col gap-4">
          <div className="grid gap-3 grid-cols-[repeat(auto-fill,minmax(170px,1fr))] items-end">
            <div className="col-span-2">
              <label className="block text-[11.5px] font-semibold text-muted mb-1">Файл с карточками (.docx)</label>
              <input type="file" accept=".docx" onChange={(e) => { setFile(e.target.files?.[0] || null); setPreview(null); }} className="text-sm" />
            </div>
            <TextField label="Год перевода" type="number" value={god} onChange={(e) => { setGod(e.target.value); setPreview(null); }} />
            <TextField label="Лесничество" placeholder="все" value={lesnichestvo} onChange={(e) => { setLesnichestvo(e.target.value); setPreview(null); }} />
          </div>
          {!preview && (
            <p className="text-sm text-muted">
              Из карточки берётся: состав (п. 12б), новый выдел в скобках, возраст (год перевода минус год закладки),
              высота главной породы и количество деревьев на 1 га (п. 11). Диаметр — 2 см, полнота — по таблице
              молодняков до 5 м. Сначала карточки только проверяются, в базу ничего не пишется.
            </p>
          )}
          {s && (
            <>
              <div className="text-sm">
                Карточек <b>{s.vsego}</b>: на перевод <b>{s.perevod}</b> (найдено в базе {s.naydeno}, не найдено {s.ne_naydeno}),
                на списание {s.spisanie}, не переводятся {s.ne_perevoditsya}.
                {s.nizhe_tablicy > 0 && <span className="text-oak"> Меньше 2,0 тыс./га (ниже таблицы полноты): {s.nizhe_tablicy}.</span>}
              </div>
              <div className="flex flex-wrap gap-1.5">
                {KARTOCHKI_FILTERS.map((f) => (
                  <button
                    key={f.key}
                    onClick={() => setFilter(f.key)}
                    className={[
                      "px-3 py-1 rounded-full text-xs border",
                      filter === f.key ? "bg-mint text-pine border-pine font-bold" : "border-border text-muted hover:bg-hover",
                    ].join(" ")}
                  >
                    {f.label} ({preview.rows.filter(f.test).length})
                  </button>
                ))}
              </div>
              <div className="max-h-[50vh] overflow-auto border border-border rounded-md">
                <table className="w-full text-xs border-collapse">
                  <thead className="sticky top-0 bg-surface-alt text-muted text-left">
                    <tr>
                      <th className="p-1.5 font-semibold" title="Записывать">✓</th>
                      <th className="p-1.5 font-semibold">№</th>
                      <th className="p-1.5 font-semibold">Кв.</th>
                      <th className="p-1.5 font-semibold">Выдел</th>
                      <th className="p-1.5 font-semibold">Новый</th>
                      <th className="p-1.5 font-semibold">Га</th>
                      <th className="p-1.5 font-semibold">Решение</th>
                      <th className="p-1.5 font-semibold">Состав</th>
                      <th className="p-1.5 font-semibold">Возр.</th>
                      <th className="p-1.5 font-semibold">H, м</th>
                      <th className="p-1.5 font-semibold">Тыс./га</th>
                      <th className="p-1.5 font-semibold">Полн.</th>
                      <th className="p-1.5 font-semibold">Участок в базе</th>
                      <th className="p-1.5 font-semibold">Замечания</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((r) => {
                      const t = r.taksatsiya || {};
                      const mozhno = r.reshenie === "перевод" && r.uchastok_id;
                      return (
                        <tr key={r.key} className={["border-t border-border", mozhno && skip.has(r.key) ? "opacity-50" : ""].join(" ")}>
                          <td className="p-1.5">
                            {mozhno && <input type="checkbox" checked={!skip.has(r.key)} onChange={() => toggleSkip(r.key)} className="accent-pine" />}
                          </td>
                          <td className="p-1.5">{r.nomer}</td>
                          <td className="p-1.5">{r.kvartal}</td>
                          <td className="p-1.5">{r.vydel}</td>
                          <td className="p-1.5">{r.vydel_novyy || "—"}</td>
                          <td className="p-1.5">{r.ploshad ?? "—"}</td>
                          <td className="p-1.5 whitespace-nowrap">{r.reshenie}</td>
                          <td className="p-1.5">{t.sostav || "—"}</td>
                          <td className="p-1.5">{t.vozrast ?? ""}</td>
                          <td className="p-1.5">{t.vysota ?? ""}</td>
                          <td className="p-1.5">{t.kolichestvo_tys_na_ga ?? ""}</td>
                          <td className={["p-1.5", t.polnota_nizhe_tablicy ? "text-oak font-semibold" : ""].join(" ")}>{t.polnota ?? ""}</td>
                          <td className="p-1.5">{r.uchastok || "—"}</td>
                          <td className="p-1.5 text-oak">{r.problemy.join("; ")}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </div>
      )}
    </Modal>
  );
}

export default function Lesokultury() {
  const toast = useToast();
  const [uchastki, setUchastki] = useState([]);
  const [loading, setLoading] = useState(true);
  const [includeSpisannye, setIncludeSpisannye] = useState(false);
  const [selectedId, setSelectedId] = useState(null);
  // Ссылка снаружи (#/forestry?u=5 — карточка человека, журнал работ):
  // открыть участок сразу.
  const [uParam, setUParam] = useScreenParam("forestry", "u");
  useEffect(() => {
    if (uParam) {
      setSelectedId(Number(uParam));
      setUParam("");
    }
  }, [uParam]); // eslint-disable-line react-hooks/exhaustive-deps
  const [createOpen, setCreateOpen] = useState(false);
  const [importOpen, setImportOpen] = useState(false);
  const [kartochkiOpen, setKartochkiOpen] = useState(false);
  const [gody, setGody] = useState([]);
  const [god, setGod] = useState("");
  const [search, setSearch] = useState("");
  // Отдельные поля «Квартал» и «Выдел» — точное совпадение (общий поиск
  // по «3» находил и кв.3, и выд.13, и 2013 год — анализ удобства 01.10.2026).
  const [kvFilter, setKvFilter] = useState("");
  const [vydFilter, setVydFilter] = useState("");
  // «Что нужно в этом году»: инвентаризация 1-го и 3-го года (по ТКП) —
  // по году создания участка.
  const [nuzhnoFilter, setNuzhnoFilter] = useState(false);
  const tekGod = new Date().getFullYear();
  const shown = useMemo(() => {
    const kv = kvFilter.trim();
    const vyd = vydFilter.trim();
    return uchastki.filter((u) => {
      if (nuzhnoFilter) {
        const vozrast = tekGod - parseInt(u.god_sozdaniya, 10);
        if (!(vozrast === 1 || vozrast === 3)) return false;
      }
      if (kv && String(u.kvartal ?? "").trim() !== kv) return false;
      if (vyd) {
        const parts = String(u.vydel ?? "").split(/[,;\s]+/).map((x) => x.trim());
        if (!parts.includes(vyd) && String(u.podvydel ?? "").trim() !== vyd) return false;
      }
      return true;
    });
  }, [uchastki, kvFilter, vydFilter, nuzhnoFilter]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    api.get("/lesokultury/gody").then((rows) => setGody(rows || [])).catch(() => {});
  }, []);

  const loadList = useCallback(async () => {
    setLoading(true);
    try {
      const rows = await api.get("/lesokultury/uchastki", {
        include_spisannye: includeSpisannye,
        god: god || undefined,
        search: search.trim() || undefined,
      });
      setUchastki(rows || []);
    } catch (e) {
      toast.show({ tone: "danger", title: "Не удалось загрузить участки", description: e.message });
    } finally {
      setLoading(false);
    }
  }, [includeSpisannye, god, search]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    // Небольшая задержка на поиск, чтобы не дёргать API на каждый символ
    const t = setTimeout(loadList, 300);
    return () => clearTimeout(t);
  }, [loadList]);

  const handleListChanged = (removed) => {
    if (removed) setSelectedId(null);
    loadList();
  };

  return (
    <div className="p-[18px] flex flex-wrap gap-[14px] items-start">
      <Card padding={false} className="flex flex-col" style={{ flex: "1 1 260px", maxWidth: 380 }}>
        <div className="p-5 pb-3 flex flex-col gap-3 border-b border-border">
          <Button variant="primary" onClick={() => setCreateOpen(true)}>Новый участок</Button>
          <Button variant="secondary" onClick={() => setImportOpen(true)}>Загрузить книгу л/к</Button>
          <Button variant="secondary" onClick={() => setKartochkiOpen(true)}>Загрузить карточки перевода</Button>
          <label className="flex items-center gap-2 text-sm text-ink cursor-pointer" title={`Участки ${tekGod - 1} и ${tekGod - 3} года создания`}>
            <input
              type="checkbox"
              checked={nuzhnoFilter}
              onChange={(e) => setNuzhnoFilter(e.target.checked)}
              className="h-4 w-4 rounded border-2 border-pine accent-pine cursor-pointer"
            />
            Нужна инвентаризация в {tekGod} (1-й и 3-й год)
          </label>
          <div className="flex gap-2">
            <TextField placeholder="Квартал" value={kvFilter} onChange={(e) => setKvFilter(e.target.value)} />
            <TextField placeholder="Выдел" value={vydFilter} onChange={(e) => setVydFilter(e.target.value)} />
          </div>
          <TextField
            placeholder="Поиск: лесничество, порода, делянка…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <select
            value={god}
            onChange={(e) => setGod(e.target.value)}
            className="w-full bg-surface border border-border focus:border-pine rounded-md px-3.5 py-2.5 text-sm text-ink outline-none transition-colors"
          >
            <option value="">Все годы</option>
            {gody.map((g) => (
              <option key={g} value={g}>{g}</option>
            ))}
          </select>
          <label className="flex items-center gap-2 text-sm text-muted cursor-pointer">
            <input
              type="checkbox"
              checked={includeSpisannye}
              onChange={(e) => setIncludeSpisannye(e.target.checked)}
              className="h-4 w-4 rounded border-2 border-pine accent-pine cursor-pointer"
            />
            Показывать списанные / переведённые
          </label>
        </div>

        <div className="flex-1 overflow-y-auto max-h-[calc(100vh-260px)] p-2">
          {loading ? (
            <div className="p-5 flex justify-center">
              <div className="h-5 w-5 rounded-full border-2 border-pine border-t-transparent animate-spin" />
            </div>
          ) : shown.length === 0 ? (
            <div className="p-3">
              <EmptyState icon="🌱" title="Участков пока нет" description="Быстрее всего — «Загрузить книгу л/к» (Excel книги учёта лесных культур): участки заведутся сами. Или «Новый участок» вручную." />
            </div>
          ) : (
            <ul className="flex flex-col gap-1">
              {shown.map((u) => (
                <li key={u.id}>
                  <button
                    onClick={() => setSelectedId(u.id)}
                    className={[
                      "w-full text-left px-3 py-2.5 rounded-md transition-colors",
                      selectedId === u.id ? "bg-mint text-pine font-bold" : "hover:bg-hover",
                    ].join(" ")}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate text-base">Кв. {u.kvartal || "—"} / Выд. {u.vydel || "—"}</span>
                      <StatusBadge status={u.status} dot={false} />
                    </div>
                    <div className="text-xs text-muted mt-0.5 truncate">
                      {u.lesnichestvo || "—"}{u.glavnaya_poroda ? ` · ${u.glavnaya_poroda}` : ""}
                    </div>
                    {u.last_uhod_tip && (
                      <div className="text-xs text-pine mt-0.5 truncate" title={`${u.last_uhod_tip}${u.last_uhod_data ? ` · ${u.last_uhod_data}` : ""}`}>
                        ✅ Уход выполнен{u.last_uhod_data ? ` · ${u.last_uhod_data}` : ""}
                      </div>
                    )}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </Card>

      <div className="flex-1 min-w-0">
        {selectedId ? (
          <UchastokDetail key={selectedId} uchastokId={selectedId} onListChanged={handleListChanged} />
        ) : (
          <Card>
            <EmptyState icon="🌱" title="Выберите участок из списка" description="Или создайте новый — кнопка слева." />
          </Card>
        )}
      </div>

      <KnigaImportModal
        open={importOpen}
        onClose={() => setImportOpen(false)}
        onDone={() => {
          loadList();
          api.get("/lesokultury/gody").then((rows) => setGody(rows || [])).catch(() => {});
        }}
      />
      <KartochkiPerevodaModal open={kartochkiOpen} onClose={() => setKartochkiOpen(false)} onDone={loadList} />
      <CreateUchastokModal open={createOpen} onClose={() => setCreateOpen(false)} onCreated={(id) => { loadList(); setSelectedId(id); }} />
    </div>
  );
}
