# -*- coding: utf-8 -*-
"""Книга учёта площадей лесовосстановления и лесоразведения (Влад, 09.11.2026).

Форма — приложение 6 к Положению о порядке ЛВ и ЛР (ред. 2024). Бумажная
книга ведётся ручкой, распечатку можно вклеивать. В раскрытой книге слева
часть 1 (графы 1–19), справа часть 2 (графы 20–29), строка идёт поперёк
разворота, на развороте 19 строк по 6 мм.

Строка книги = запись kniga_lvlr. Графы 2–29 хранятся текстом — снимком того,
что попало (или попадёт) на бумагу, поэтому правка делянки задним числом
строку не двигает: вместо этого экран показывает «в делянке теперь другое».
Автозаполнение берёт данные из делянки (билет, МДО, акт освидетельствования,
техкарта), таксации выдела и участка лесных культур (журнал: техприёмка,
перевод, списание).

«На бумаге» (na_bumage_json) — какие значения граф уже вписаны/вклеены в
бумажную книгу; всё, что отличается, попадает в «Перенести на бумагу» с
адресом «разворот N, строка K».
"""
import json
import re
import sqlite3
from datetime import date, datetime
from typing import Dict, List, Optional

from app import legacy_bridge  # noqa: F401
import db as legacy_db

GRAFY = list(range(2, 30))
CHAST_1 = list(range(1, 20))
CHAST_2 = list(range(20, 30))
STROK_NA_RAZVOROTE = 19  # Влад 09.11: на страницу книги влезает 19 строк по 6 мм

# Ширины граф, см — замеры Влада по его книге (09.11.2026).
SHIRINY_1 = [0.9, 1.25, 2.5, 1, 1.75, 1, 1.5, 1.5, 1.5, 1.25, 1.25, 1.5, 1.25, 1.25, 1.25, 1.5, 1.4, 1.25, 1.2]
SHIRINY_2 = [0.9, 1, 3.9, 4, 4.8, 2, 2, 1.65, 2.8, 3.1]

NASTROYKI_DEFAULT = {
    "nachalo_nomer": 847,      # первый № п/п, который ведёт программа (2026 год)
    "nachalo_razvorot": 1,     # где он стоит в бумажной книге
    "nachalo_stroka": 1,
    "kultury_s_goda": 2026,    # билеты и списания раньше этого года — не предлагать (уже в бумажной книге)
    "shiriny_1": SHIRINY_1,
    "shiriny_2": SHIRINY_2,
    "shrift_pt": 7,
    # Своё лесничество / лесхоз: делянки и культуры чужих (рубим у соседей)
    # в книгу не идут. Пусто — лесничество из Настроек (вход), лесхоз — самый
    # частый в делянках.
    "nazvanie_lesnichestva": "",
    "nazvanie_leshoza": "",
}

# Названия граф (коротко — для экрана и подсказок).
NAZVANIYA = {
    1: "№ п/п",
    2: "Квартал, выдел, участок (лесосека)",
    3: "Вид земель",
    4: "Площадь прогалин, пустырей — ТЛУ",
    5: "№ лесорубочного билета, год рубки",
    6: "Площадь лесосеки, га",
    7: "Состав вырубаемого древостоя",
    8: "Тип леса, ТЛУ",
    9: "Подрост ценных пород: га, тыс. шт/га",
    10: "Вырублено всего, га",
    11: "в т.ч. с сохранением подроста, га",
    12: "Сохранившийся подрост: тыс/га, состав, высота, возраст",
    13: "Оставлено семенников: шт/га, порода",
    14: "Проект: лесные культуры (га, порода)",
    15: "Проект: сохранение подроста",
    16: "Проект: сопутствующее возобновление",
    17: "Проект: ест. возобновление без мер содействия",
    18: "Проект: ест. возобновление с мерами содействия",
    19: "Проект: перевод в другой вид земель",
    20: "ЛК: сезон и год закладки",
    21: "ЛК: площадь, главная порода",
    22: "ЛК: перевод в покрытые лесом (га, порода, документ, дата); при гибели — проект",
    23: "Сохранение подроста: перевод (га, порода, документ, дата)",
    24: "Сопутствующее возобновление: перевод",
    25: "Содействие ЕВ: год работ",
    26: "Содействие ЕВ: метод",
    27: "Содействие ЕВ: площадь, га",
    28: "Содействие ЕВ: переведено (га, порода, документ, дата)",
    29: "Ест. возобновление: перевод в покрытые лесом / другие виды земель",
}
# Что программа умеет подставлять сама (остальное — вручную).
AVTO_GRAFY = {2, 3, 4, 5, 6, 7, 8, 9, 10, 14, 20, 21, 22}

VIDY_ZEMEL = ["вырубка", "гарь", "прогалина", "пустырь", "редина", "погибшие насаждения",
              "погибшие лесные культуры", "несомкнувшиеся культуры", "земли сельхозназначения"]
SPLOSHNYE_KODY = {"СПЛ", "ССР", "РСП", "РР"}
# Какие рубки идут в книгу (Влад, 09.11.2026): все, кроме выборочных — сплошные
# главного пользования, сплошные санитарные, с сохранением подроста,
# реконструкции, постепенные. Рубки ухода, выборочные санитарные и прочие — нет.
# Вид не распознан — тоже предлагаем (с пометкой), пусть решит человек.
V_KNIGU_KODY = SPLOSHNYE_KODY | {"ПСТ"}
VID_SPISANIE = "spisanie"
VID_ZAMAZANA = "zamazana"
MESTO_FLAGI = ("", "chuzhaya", "svoya")

SCHEMA = """
CREATE TABLE IF NOT EXISTS kniga_lvlr (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nomer INTEGER NOT NULL UNIQUE,
    god INTEGER,
    strok INTEGER NOT NULL DEFAULT 1,
    delyanka_id INTEGER REFERENCES delyanka(id),
    uchastok_id INTEGER REFERENCES lesokultury_uchastok(id),
    grafy_json TEXT NOT NULL DEFAULT '{}',
    na_bumage_json TEXT NOT NULL DEFAULT '{}',
    primechanie TEXT,
    vid TEXT,
    taxation_version_id INTEGER,
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_kniga_lvlr_delyanka ON kniga_lvlr(delyanka_id);
CREATE INDEX IF NOT EXISTS idx_kniga_lvlr_uchastok ON kniga_lvlr(uchastok_id);
CREATE TABLE IF NOT EXISTS kniga_lvlr_nastroyki (
    klyuch TEXT PRIMARY KEY,
    znachenie TEXT
);
"""

PORODY = [
    ("сосн", "С"), ("ел", "Е"), ("берез", "Б"), ("берёз", "Б"), ("дуб", "Д"), ("ольх", "Олч"),
    ("осин", "Ос"), ("лиственниц", "Лц"), ("клен", "Кл"), ("клён", "Кл"), ("ясен", "Яс"),
    ("липа", "Лп"), ("пихт", "П"), ("граб", "Г"), ("тополь", "Т"), ("кедр", "К"),
]


def ensure(conn) -> None:
    conn.executescript(SCHEMA)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(kniga_lvlr)").fetchall()}
    if "vid" not in cols:  # 'spisanie' — из списания культур, 'zamazana' — замазана в книге
        conn.execute("ALTER TABLE kniga_lvlr ADD COLUMN vid TEXT")
    if "taxation_version_id" not in cols:
        # Версия таксации, по которой заполнена строка книги (снимок на момент
        # внесения). Иначе после загрузки новой таксации старые строки начали
        # бы «видеть» новые ТЛУ/типы леса в графе 8 и в расхождениях.
        conn.execute("ALTER TABLE kniga_lvlr ADD COLUMN taxation_version_id INTEGER")
        try:
            old = conn.execute("SELECT MIN(id) FROM taxation_version").fetchone()
        except sqlite3.Error:
            old = None
        if old and old[0] is not None:
            # Все существующие строки заведены до появления версий — это
            # самая первая (старая) таксация.
            conn.execute(
                "UPDATE kniga_lvlr SET taxation_version_id=? WHERE taxation_version_id IS NULL",
                (int(old[0]),),
            )
        conn.commit()
    dcols = {r[1] for r in conn.execute("PRAGMA table_info(delyanka)").fetchall()}
    if dcols and "kniga_lvlr_mesto" not in dcols:
        # '' — по лесничеству/лесхозу; 'chuzhaya' — не вносить; 'svoya' — вносить всегда
        conn.execute("ALTER TABLE delyanka ADD COLUMN kniga_lvlr_mesto TEXT")


# --------------------------------------------------------------------------- #
#   Мелочи
# --------------------------------------------------------------------------- #
def _num(v) -> Optional[float]:
    s = str(v if v is not None else "").strip().replace(",", ".")
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        m = re.search(r"\d+(?:\.\d+)?", s)
        return float(m.group()) if m else None


def fmt(v) -> str:
    """3.40 → «3,4»; None → «»."""
    if v is None:
        return ""
    v = round(float(v), 2)
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


def _d(s) -> Optional[date]:
    s = str(s or "").strip()[:10]
    for f in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, f).date()
        except ValueError:
            continue
    return None


def _god(s) -> Optional[int]:
    d = _d(s)
    if d:
        return d.year
    m = re.search(r"(19|20)\d{2}", str(s or ""))
    return int(m.group()) if m else None


def god_dokumenta_delyanki(d: Optional[dict], akt: Optional[dict] = None, st: Optional[dict] = None) -> Optional[int]:
    """??? ?????????-????????? ??? ?????? ?????.

    ?????????: ???? ????????????? ?????? -> ???? ???? ???????????????????
    -> ???? ??????? ????????? ?????????. ??? ??? ?????/?????????, ? ??
    ??? ???????????? ???????? ?????? ? ?????.
    """
    d = d or {}
    akt = akt or {}
    st = st or {}
    return (_god(d.get("data_lesorubochnogo_bileta"))
            or _god(akt.get("act_date"))
            or _god(st.get("spravka_data")))



def _kd(s) -> str:
    """Дата коротко для узкой графы: 03.10.2026 → 03.10.26."""
    d = _d(s)
    return d.strftime("%d.%m.%y") if d else str(s or "").strip()


def poroda_kratko(p) -> str:
    s = str(p or "").strip()
    if not s:
        return ""
    low = s.lower()
    for kor, kod in PORODY:
        if low.startswith(kor):
            return kod
    return s


def _json(s, default):
    try:
        v = json.loads(s) if s else default
    except ValueError:
        return default
    return v if isinstance(v, type(default)) else default


# --------------------------------------------------------------------------- #
#   Настройки
# --------------------------------------------------------------------------- #
def nastroyki(conn) -> dict:
    ensure(conn)
    out = json.loads(json.dumps(NASTROYKI_DEFAULT))
    for k, v in conn.execute("SELECT klyuch, znachenie FROM kniga_lvlr_nastroyki").fetchall():
        if k in out:
            out[k] = _json(v, out[k]) if isinstance(out[k], list) else (json.loads(v) if v else out[k])
    return out


def sohranit_nastroyki(conn, polya: dict) -> dict:
    tek = nastroyki(conn)
    for k, v in polya.items():
        if k not in NASTROYKI_DEFAULT or v is None:
            continue
        if k in ("shiriny_1", "shiriny_2"):
            nado = len(CHAST_1) if k == "shiriny_1" else len(CHAST_2)
            if not isinstance(v, list) or len(v) != nado or any(_num(x) is None or _num(x) <= 0 for x in v):
                raise ValueError(f"Ширины: нужно {nado} положительных чисел (см)")
            v = [_num(x) for x in v]
        elif k in ("nachalo_nomer", "nachalo_razvorot", "nachalo_stroka", "kultury_s_goda", "shrift_pt"):
            v = int(v)
            if v < 1 or (k == "nachalo_stroka" and v > STROK_NA_RAZVOROTE) or (k == "shrift_pt" and v > 12):
                raise ValueError(f"Недопустимое значение: {k}")
        else:
            v = str(v)
        tek[k] = v
        conn.execute("INSERT OR REPLACE INTO kniga_lvlr_nastroyki(klyuch, znachenie) VALUES (?, ?)",
                     (k, json.dumps(v, ensure_ascii=False)))
    conn.commit()
    return tek


# --------------------------------------------------------------------------- #
#   Источники данных
# --------------------------------------------------------------------------- #
def _vydel(conn, lesnichestvo, kvartal, vydel, version_id=None) -> dict:
    """Таксация выдела (ТЛУ, тип леса, вид земель, целевая порода).

    version_id — версия таксации конкретной строки книги; если не указана,
    берётся активная (для ещё не сохранённых строк / предпросмотра)."""
    kv = _num(kvartal)
    vyd = str(vydel or "").strip()
    if kv is None or not vyd:
        return {}
    q = ("SELECT v.tlu, v.tip_lesa, v.tip_obekta, v.tselevaya_poroda, v.ploshad, l.name "
         "FROM vydel v JOIN kvartal k ON k.id = v.kvartal_id JOIN lesnichestvo l ON l.id = k.lesnichestvo_id "
         "WHERE k.nomer = ? AND v.nomer = ?")
    params = [int(kv), vyd]
    try:
        if version_id is not None:
            q += " AND l.version_id = ?"
            params.append(int(version_id))
        else:
            clause, clause_params = legacy_db._taxation_version_clause(conn, "l")
            q += clause
            params.extend(clause_params)
        rows = conn.execute(q, params).fetchall()
    except Exception:  # noqa: BLE001 — таксации может не быть в базе
        return {}
    if not rows:
        return {}
    lesn = str(lesnichestvo or "").strip().lower()
    row = next((r for r in rows if lesn and lesn in str(r[5] or "").lower()), rows[0])
    return {"tlu": row[0] or "", "tip_lesa": row[1] or "", "tip_obekta": row[2] or "",
            "tselevaya_poroda": row[3] or "", "ploshad": row[4]}


def _delyanka(conn, did) -> Optional[dict]:
    cur = conn.execute("SELECT * FROM delyanka WHERE id = ?", (did,))
    r = cur.fetchone()
    if not r:
        return None
    d = dict(zip([c[0] for c in cur.description], r))
    cur = conn.execute("SELECT * FROM delyanka_item WHERE delyanka_id = ? ORDER BY poryadok, id", (did,))
    cols = [c[0] for c in cur.description]
    d["items"] = [dict(zip(cols, x)) for x in cur.fetchall()]
    return d


def _akt(conn, did) -> Optional[dict]:
    r = conn.execute("SELECT act_date, data_json FROM osvidetelstvovanie_acts WHERE delyanka_id = ? "
                     "ORDER BY id DESC LIMIT 1", (did,)).fetchone()
    if not r:
        return None
    data = _json(r[1], {})
    data.setdefault("act_date", r[0])
    return data


def _storonnyaya(d) -> dict:
    if not d.get("zagotovka_storonnyaya"):
        return {}
    return _json(d.get("storonnyaya_json"), {})


def vid_rubki_kody(d) -> List[str]:
    from app.vidy import vid_rubki_info
    out = []
    for it in d.get("items") or []:
        kod = vid_rubki_info(it.get("vid_rubki_kod"), it.get("mdo_raw_json"))["vid_rubki_kod"]
        if kod and kod not in out:
            out.append(kod)
    return out


def _mesto_delyanki(d) -> str:
    items = d.get("items") or []
    if not items:
        return d.get("nazvanie") or ""
    po_kv: Dict[str, List[str]] = {}
    lesoseki: List[str] = []
    for it in items:
        kv = str(it.get("kvartal") or "").strip()
        po_kv.setdefault(kv, [])
        for v in re.split(r"[,\s]+", str(it.get("vydel") or "")):
            if v and v not in po_kv[kv]:
                po_kv[kv].append(v)
        ls = str(it.get("lesoseka_nomer") or "").strip()
        if ls and ls not in lesoseki:
            lesoseki.append(ls)
    chasti = [f"кв.{kv} в.{','.join(v)}" if v else f"кв.{kv}" for kv, v in po_kv.items()]
    s = "; ".join(chasti)
    if lesoseki:
        s += " л." + ",".join(lesoseki)
    return s


def _mesto_uchastka(u) -> str:
    vyd = str(u.get("vydel") or "").strip()
    if u.get("podvydel"):
        vyd = f"{vyd}({u['podvydel']})" if vyd else str(u["podvydel"])
    return f"кв.{u.get('kvartal') or ''}" + (f" в.{vyd}" if vyd else "")


def _uchastok(conn, uid) -> Optional[dict]:
    cur = conn.execute("SELECT * FROM lesokultury_uchastok WHERE id = ?", (uid,))
    r = cur.fetchone()
    if not r:
        return None
    u = dict(zip([c[0] for c in cur.description], r))
    cols = ["id", "tip", "data", "sostav_fakt", "primechaniya", "dannye_json"]
    est = {row[1] for row in conn.execute("PRAGMA table_info(lesokultury_meropriyatiya)").fetchall()}
    sel = ", ".join(c if c in est else f"NULL AS {c}" for c in cols)
    u["zhurnal"] = [dict(zip(cols, x)) for x in conn.execute(
        f"SELECT {sel} FROM lesokultury_meropriyatiya WHERE uchastok_id = ? ORDER BY id", (uid,)).fetchall()]
    for m in u["zhurnal"]:
        m["dannye"] = _json(m.pop("dannye_json"), {})
    return u


def _sezon(u) -> str:
    """«весна 2027» — по дате техприёмки (или первой записи журнала)."""
    prm = [m for m in u["zhurnal"] if "приёмк" in (m["tip"] or "").lower() or "приемк" in (m["tip"] or "").lower()]
    d = _d(prm[0]["data"]) if prm else None
    god = d.year if d else _god(u.get("god_sozdaniya"))
    if not god:
        return ""
    if d:
        if 2 <= d.month <= 6:
            return f"весна {god}"
        if 8 <= d.month <= 12:
            return f"осень {god}"
    tekst = str(u.get("god_sozdaniya") or "").lower()
    if "весн" in tekst:
        return f"весна {god}"
    if "осен" in tekst:
        return f"осень {god}"
    return str(god)


def _grafy_kultur(u) -> Dict[int, str]:
    pl = _num(u.get("ploshad"))
    por = poroda_kratko(u.get("glavnaya_poroda"))
    g: Dict[int, str] = {}
    g[20] = _sezon(u)
    g[21] = " ".join(x for x in (fmt(pl), por) if x)
    perevod = [m for m in u["zhurnal"] if (m["tip"] or "").startswith("Перевод в покрытые")]
    spisanie = [m for m in u["zhurnal"] if (m["tip"] or "") == "Списание"]
    if perevod:
        m = perevod[-1]
        t = m["dannye"].get("taksatsiya") or {}
        ppl = _num(t.get("ploshad")) or pl
        sostav = t.get("sostav") or m.get("sostav_fakt") or ""
        dok = m["dannye"].get("kartochka") or ""
        dok = dok.replace("полевая карточка", "карт.").strip()
        g[22] = ", ".join(x for x in (
            " ".join(x for x in (fmt(ppl), sostav.strip() or por) if x),
            dok, _kd(m["data"])) if x)
    elif spisanie:
        m = spisanie[-1]
        d = m["dannye"]
        spl = _num(d.get("ploshad")) or pl
        akt = " ".join(x for x in (f"акт №{d['akt_nomer']}" if d.get("akt_nomer") else "акт",
                                    f"от {_kd(d.get('akt_data') or m['data'])}") if x)
        g[22] = f"списано {fmt(spl)} га, {akt}"
    return {k: v for k, v in g.items() if v}


def avto_iz_delyanki(conn, did, version_id=None) -> Dict[int, str]:
    d = _delyanka(conn, did)
    if d is None:
        return {}
    items = d["items"]
    g: Dict[int, str] = {2: _mesto_delyanki(d)}
    kody = vid_rubki_kody(d)
    if set(kody) & SPLOSHNYE_KODY:
        g[3] = "???????"
    akt = _akt(conn, did) or {}
    st = _storonnyaya(d)
    god = god_dokumenta_delyanki(d, akt, st)
    bilet = str(d.get("nomer_lesorubochnogo_bileta") or "").strip()
    if bilet or god:
        g[5] = " / ".join(x for x in (f"?{bilet}" if bilet else "", str(god or "")) if x)
    pl = sum(_num(it.get("ploshad")) or 0 for it in items)
    if pl:
        g[6] = fmt(pl)
    sostavy = []
    for it in sorted(items, key=lambda x: -(_num(x.get("ploshad")) or 0)):
        s = str(it.get("sostav") or "").strip()
        if s and s not in sostavy:
            sostavy.append(s)
    if sostavy:
        g[7] = "; ".join(sostavy[:2])
    tl = []
    for it in items:
        tlu = _vydel(conn, it.get("lesnichestvo"), it.get("kvartal"),
                     re.split(r"[,\s]+", str(it.get("vydel") or "").strip())[0],
                     version_id=version_id).get("tlu") or ""
        s = " / ".join(x for x in (str(it.get("tip_lesa") or "").strip(), tlu) if x)
        if s and s not in tl:
            tl.append(s)
    if tl:
        g[8] = "; ".join(tl[:2])
    pp, pt = _num(d.get("podrost_ploshad")), _num(d.get("podrost_tys_sht"))
    if pp or pt:
        g[9] = " / ".join((fmt(pp) or "—", fmt(pt) or "—"))
    fakt = _num(akt.get("ploshad_fakt")) or _num(st.get("ploshad_fakt"))
    if fakt:
        g[10] = fmt(fakt)
    # Лесные культуры на месте делянки — графы 14 и 20–22.
    u = privyazannyy_uchastok(conn, did)
    if u:
        uu = _uchastok(conn, u)
        if uu:
            g[14] = " ".join(x for x in (fmt(_num(uu.get("ploshad"))), poroda_kratko(uu.get("glavnaya_poroda"))) if x)
            g.update(_grafy_kultur(uu))
    return {k: v for k, v in g.items() if v}


def avto_iz_uchastka(conn, uid, version_id=None) -> Dict[int, str]:
    u = _uchastok(conn, uid)
    if u is None:
        return {}
    g: Dict[int, str] = {2: _mesto_uchastka(u)}
    t = _vydel(conn, u.get("lesnichestvo"), u.get("kvartal"),
               u.get("vydel_staryy") or u.get("vydel"), version_id=version_id)
    kat = str(u.get("kategoriya_ploshadi") or "").strip().lower()
    vid = next((v for v in VIDY_ZEMEL if v.split()[0][:6] in kat), "") if kat else ""
    if not vid and t.get("tip_obekta") and str(t["tip_obekta"]).lower() != "лес":
        vid = str(t["tip_obekta"]).lower()
    if vid:
        g[3] = vid
    tlu = u.get("tlu") or t.get("tlu") or ""
    if vid and vid != "вырубка":
        g[4] = " — ".join(x for x in (fmt(_num(u.get("ploshad"))), tlu) if x)
    g[14] = " ".join(x for x in (fmt(_num(u.get("ploshad"))), poroda_kratko(u.get("glavnaya_poroda"))) if x)
    g.update(_grafy_kultur(u))
    return {k: v for k, v in g.items() if v}


def spisanie_uchastka(u) -> Optional[dict]:
    """Последняя запись «Списание» в журнале участка (или None)."""
    sp = [m for m in u["zhurnal"] if (m["tip"] or "") == "Списание"]
    return sp[-1] if sp else None


def avto_iz_spisaniya(conn, uid, version_id=None) -> Dict[int, str]:
    """Списанные лесные культуры — новая строка книги: участок снова ждёт
    лесовосстановления (вид земель «погибшие лесные культуры»)."""
    u = _uchastok(conn, uid)
    if u is None:
        return {}
    m = spisanie_uchastka(u) or {}
    d = m.get("dannye") or {}
    pl = _num(d.get("ploshad")) or _num(u.get("ploshad"))
    t = _vydel(conn, u.get("lesnichestvo"), u.get("kvartal"),
               u.get("vydel_staryy") or u.get("vydel"), version_id=version_id)
    tlu = u.get("tlu") or t.get("tlu") or ""
    g: Dict[int, str] = {2: _mesto_uchastka(u), 3: d.get("vid_zemel") or "погибшие лесные культуры",
                         4: " — ".join(x for x in (fmt(pl), tlu) if x)}
    return {k: v for k, v in g.items() if v}


def privyazannyy_uchastok(conn, did) -> Optional[int]:
    r = conn.execute("SELECT id FROM lesokultury_uchastok WHERE delyanka_id = ? "
                     "AND (status IS NULL OR status != 'удалён') ORDER BY id LIMIT 1", (did,)).fetchone()
    return r[0] if r else None


def avto(conn, z: dict) -> Dict[int, str]:
    """Что программа подставила бы в графы этой строки сейчас.

    Для уже сохранённой строки берётся та версия таксации, при которой она
    внесена (taxation_version_id) — иначе загрузка новой таксации «переписала»
    бы графу 8 и расхождения у старых записей книги."""
    version_id = z.get("taxation_version_id")
    if version_id is not None:
        version_id = int(version_id)
    else:
        version_id = legacy_db.get_active_taxation_version(conn)
    if z.get("vid") == VID_SPISANIE and z.get("uchastok_id"):
        return avto_iz_spisaniya(conn, z["uchastok_id"], version_id)
    if z.get("delyanka_id"):
        g = avto_iz_delyanki(conn, z["delyanka_id"], version_id)
        if z.get("uchastok_id") and z["uchastok_id"] != privyazannyy_uchastok(conn, z["delyanka_id"]):
            uu = _uchastok(conn, z["uchastok_id"])
            if uu:
                g[14] = " ".join(x for x in (fmt(_num(uu.get("ploshad"))), poroda_kratko(uu.get("glavnaya_poroda"))) if x)
                g.update(_grafy_kultur(uu))
        return g
    if z.get("uchastok_id"):
        return avto_iz_uchastka(conn, z["uchastok_id"], version_id)
    return {}


# --------------------------------------------------------------------------- #
#   Записи книги и их адрес на бумаге
# --------------------------------------------------------------------------- #
_COLS = ["id", "nomer", "god", "strok", "delyanka_id", "uchastok_id", "grafy_json", "na_bumage_json",
         "primechanie", "created_at", "updated_at", "vid", "taxation_version_id"]


def _zapis(r) -> dict:
    z = dict(zip(_COLS, r))
    z["grafy"] = {int(k): v for k, v in _json(z.pop("grafy_json"), {}).items()}
    z["na_bumage"] = {int(k): v for k, v in _json(z.pop("na_bumage_json"), {}).items()}
    return z


def _versii_taksacii(conn) -> Dict[int, str]:
    try:
        rows = conn.execute("SELECT id, nazvanie FROM taxation_version").fetchall()
    except Exception:
        return {}
    return {int(r[0]): (r[1] or f"?????? {r[0]}") for r in rows}


def zapisi(conn) -> List[dict]:
    ensure(conn)
    rows = [_zapis(r) for r in conn.execute(f"SELECT {', '.join(_COLS)} FROM kniga_lvlr ORDER BY nomer").fetchall()]
    n = nastroyki(conn)
    versii = _versii_taksacii(conn)
    active_ver = None
    try:
        active_ver = legacy_db.get_active_taxation_version(conn)
    except Exception:
        active_ver = None
    kursor = (n["nachalo_razvorot"] - 1) * STROK_NA_RAZVOROTE + (n["nachalo_stroka"] - 1)
    for z in rows:
        vid = z.get("taxation_version_id")
        if vid is not None:
            z["taksaciya_versiya_id"] = int(vid)
            z["taksaciya_versiya"] = versii.get(int(vid), f"?????? {int(vid)}")
            z["taksaciya_aktivnaya"] = bool(active_ver is not None and int(vid) == int(active_ver))
        else:
            z["taksaciya_versiya_id"] = None
            z["taksaciya_versiya"] = None
            z["taksaciya_aktivnaya"] = False
        if z["nomer"] < n["nachalo_nomer"]:
            z["razvorot"] = z["stroka"] = None
            continue
        strok = max(1, min(int(z["strok"] or 1), 3))
        # ??????? ?? ????????? ????????, ???? ?????? ?? ?????????? ? ?????.
        if kursor % STROK_NA_RAZVOROTE + strok > STROK_NA_RAZVOROTE:
            kursor += STROK_NA_RAZVOROTE - kursor % STROK_NA_RAZVOROTE
        z["razvorot"] = kursor // STROK_NA_RAZVOROTE + 1
        z["stroka"] = kursor % STROK_NA_RAZVOROTE + 1
        kursor += strok
    return rows


def zapis(conn, zid) -> Optional[dict]:
    return next((z for z in zapisi(conn) if z["id"] == zid), None)


def sleduyushchiy_nomer(conn) -> int:
    ensure(conn)
    n = nastroyki(conn)
    r = conn.execute("SELECT MAX(nomer) FROM kniga_lvlr").fetchone()
    return max((r[0] or 0) + 1, n["nachalo_nomer"])


def _god_zapisi_delyanki(conn, did: int) -> Optional[int]:
    d = _delyanka(conn, did)
    if d is None:
        return None
    return god_dokumenta_delyanki(d, _akt(conn, did), _storonnyaya(d))


def _god_zapisi_spisaniya(conn, uid: int) -> Optional[int]:
    u = _uchastok(conn, uid)
    if u is None:
        return None
    m = spisanie_uchastka(u) or {}
    return (_god((m.get("dannye") or {}).get("akt_data"))
            or _god(m.get("data"))
            or _god(u.get("god_sozdaniya")))


def sozdat(conn, delyanka_id=None, uchastok_id=None, grafy=None, god=None, vid=None) -> dict:
    ensure(conn)
    version_id = legacy_db.get_active_taxation_version(conn)
    if vid == VID_SPISANIE:
        if not uchastok_id:
            raise ValueError("??? ?????? ???????? ????? ??????? ??")
        if conn.execute("SELECT 1 FROM kniga_lvlr WHERE uchastok_id = ? AND vid = ?", (uchastok_id, vid)).fetchone():
            raise ValueError("???????? ????? ??????? ??? ???? ? ?????")
        g = avto_iz_spisaniya(conn, uchastok_id, version_id)
        for k, v in (grafy or {}).items():
            if int(k) in GRAFY:
                g[int(k)] = str(v or "").strip()
        nomer = sleduyushchiy_nomer(conn)
        god_zapisi = _god(god) or (int(god) if str(god or "").strip().isdigit() else None) or _god_zapisi_spisaniya(conn, uchastok_id) or date.today().year
        cur = conn.execute(
            "INSERT INTO kniga_lvlr(nomer, god, uchastok_id, vid, grafy_json, taxation_version_id) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (nomer, god_zapisi, uchastok_id, vid,
             json.dumps({str(k): v for k, v in g.items() if v}, ensure_ascii=False), version_id))
        conn.commit()
        return zapis(conn, cur.lastrowid)
    if delyanka_id and conn.execute("SELECT 1 FROM kniga_lvlr WHERE delyanka_id = ?", (delyanka_id,)).fetchone():
        raise ValueError("??? ??????? ??? ???? ? ?????")
    if uchastok_id and conn.execute("SELECT 1 FROM kniga_lvlr WHERE uchastok_id = ? AND COALESCE(vid, '') != ?",
                                    (uchastok_id, VID_SPISANIE)).fetchone():
        raise ValueError("???? ??????? ?? ??? ???? ? ?????")
    g = {}
    if delyanka_id or uchastok_id:
        g = avto(conn, {"delyanka_id": delyanka_id, "uchastok_id": uchastok_id,
                        "taxation_version_id": version_id})
        if delyanka_id and not uchastok_id:
            uchastok_id = privyazannyy_uchastok(conn, delyanka_id)
    for k, v in (grafy or {}).items():
        k = int(k)
        if k in GRAFY:
            g[k] = str(v or "").strip()
    nomer = sleduyushchiy_nomer(conn)
    god_zapisi = _god(god) or (int(god) if str(god or "").strip().isdigit() else None)
    if god_zapisi is None and delyanka_id:
        god_zapisi = _god_zapisi_delyanki(conn, delyanka_id)
    if god_zapisi is None and uchastok_id:
        god_zapisi = _god_zapisi_spisaniya(conn, uchastok_id)
    if god_zapisi is None:
        god_zapisi = date.today().year
    cur = conn.execute(
        "INSERT INTO kniga_lvlr(nomer, god, delyanka_id, uchastok_id, grafy_json, taxation_version_id) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (nomer, god_zapisi, delyanka_id, uchastok_id,
         json.dumps({str(k): v for k, v in g.items() if v}, ensure_ascii=False), version_id))
    conn.commit()
    return zapis(conn, cur.lastrowid)


def obnovit(conn, zid, grafy=None, strok=None, primechanie=None, uchastok_id=...) -> dict:
    z = zapis(conn, zid)
    if z is None:
        raise KeyError(zid)
    g = dict(z["grafy"])
    for k, v in (grafy or {}).items():
        k = int(k)
        if k not in GRAFY:
            continue
        v = str(v or "").strip()
        if v:
            g[k] = v
        else:
            g.pop(k, None)
    sets, params = ["grafy_json = ?", "updated_at = datetime('now', 'localtime')"], \
        [json.dumps({str(k): v for k, v in g.items()}, ensure_ascii=False)]
    if strok is not None:
        sets.append("strok = ?")
        params.append(max(1, min(int(strok), 3)))
    if primechanie is not None:
        sets.append("primechanie = ?")
        params.append(primechanie)
    if uchastok_id is not ...:
        if uchastok_id and conn.execute("SELECT 1 FROM kniga_lvlr WHERE uchastok_id = ? AND id != ? "
                                        "AND COALESCE(vid, '') != ?", (uchastok_id, zid, VID_SPISANIE)).fetchone():
            raise ValueError("Этот участок культур уже привязан к другой строке книги")
        sets.append("uchastok_id = ?")
        params.append(uchastok_id)
    conn.execute(f"UPDATE kniga_lvlr SET {', '.join(sets)} WHERE id = ?", (*params, zid))
    conn.commit()
    return zapis(conn, zid)


def otmetit_na_bumage(conn, zid, grafy: Optional[List[int]] = None) -> dict:
    """Вписал/вклеил: запомнить текущие значения граф (все или выбранные)."""
    z = zapis(conn, zid)
    if z is None:
        raise KeyError(zid)
    nb = dict(z["na_bumage"])
    for k in (grafy or GRAFY):
        if k in z["grafy"]:
            nb[k] = z["grafy"][k]
        else:
            nb.pop(k, None)
    conn.execute("UPDATE kniga_lvlr SET na_bumage_json = ? WHERE id = ?",
                 (json.dumps({str(k): v for k, v in nb.items()}, ensure_ascii=False), zid))
    conn.commit()
    return zapis(conn, zid)


def udalit(conn, zid, chuzhaya: bool = False) -> dict:
    """Убрать строку из книги.

    Пока ни эта строка, ни следующие не перенесены на бумагу — строка
    удаляется, номера ниже сдвигаются вверх. Если на бумаге уже что-то
    есть — строка «замазывается»: место и № остаются (как замазанная
    корректором строка в книге), графы очищаются, делянка/участок
    отвязываются; в «Перенести на бумагу» появится «замазать гр. …».
    chuzhaya=True — заодно пометить делянку «чужая», чтобы её больше не
    предлагало."""
    z = zapis(conn, zid)
    if z is None:
        raise KeyError(zid)
    if chuzhaya and z.get("delyanka_id"):
        conn.execute("UPDATE delyanka SET kniga_lvlr_mesto = 'chuzhaya' WHERE id = ?", (z["delyanka_id"],))
    dalshe = [q for q in zapisi(conn) if q["nomer"] >= z["nomer"]]
    if not any(q["na_bumage"] for q in dalshe):
        conn.execute("DELETE FROM kniga_lvlr WHERE id = ?", (zid,))
        sdvig = [q for q in dalshe if q["id"] != zid]
        for q in sorted(sdvig, key=lambda x: x["nomer"]):
            conn.execute("UPDATE kniga_lvlr SET nomer = nomer - 1 WHERE id = ?", (q["id"],))
        conn.commit()
        return {"kak": "udalena", "sdvinuto": len(sdvig)}
    conn.execute("UPDATE kniga_lvlr SET grafy_json = '{}', delyanka_id = NULL, uchastok_id = NULL, vid = ?, "
                 "primechanie = TRIM(COALESCE(primechanie, '') || ' замазана: ' || ?), "
                 "updated_at = datetime('now', 'localtime') WHERE id = ?",
                 (VID_ZAMAZANA, z["grafy"].get(2) or "", zid))
    conn.commit()
    return {"kak": "zamazana", "sdvinuto": 0}


def mesto_delyanki(conn, did) -> dict:
    """Для карточки делянки: в книге ли она, своя/чужая и почему."""
    ensure(conn)
    r = conn.execute("SELECT kniga_lvlr_mesto, nomer_lesorubochnogo_bileta FROM delyanka WHERE id = ?", (did,)).fetchone()
    if r is None:
        raise KeyError(did)
    d = _delyanka(conn, did)
    sv = svoe(conn)
    avto_chuzh = chuzhoe(sv, [(it.get("lesxoz"), it.get("lesnichestvo")) for it in d["items"]])
    z = next((q for q in zapisi(conn) if q["delyanka_id"] == did), None)
    flag = r[0] or ""
    return {"flag": flag, "avto_chuzhaya": avto_chuzh, "chuzhaya": flag == "chuzhaya" or (flag != "svoya" and avto_chuzh),
            "svoe": sv, "est_bilet": bool(str(r[1] or "").strip()),
            "v_knige": {"id": z["id"], "nomer": z["nomer"], "razvorot": z["razvorot"], "stroka": z["stroka"]} if z else None}


def otmetit_mesto(conn, did, flag: str) -> dict:
    if flag not in MESTO_FLAGI:
        raise ValueError("flag: '', 'chuzhaya' или 'svoya'")
    ensure(conn)
    conn.execute("UPDATE delyanka SET kniga_lvlr_mesto = ? WHERE id = ?", (flag or None, did))
    conn.commit()
    return mesto_delyanki(conn, did)


# --------------------------------------------------------------------------- #
#   Своё / чужое лесничество
# --------------------------------------------------------------------------- #
def _norm_mesto(s) -> str:
    s = str(s or "").lower().replace("ё", "е")
    s = re.sub(r"\b(лесничество|лесхоз|гослесхоз|глхуп|гсухп|гу|гоу)\b", " ", s)
    s = re.sub(r"[^а-яa-z0-9]+", " ", s).strip()
    return s


def _sovpadaet(a, b) -> bool:
    a, b = _norm_mesto(a), _norm_mesto(b)
    if not a or not b:
        return True  # не указано — не считаем чужим
    if re.findall(r"\d+", a) != re.findall(r"\d+", b):
        return False  # «Лесопункт №1» ≠ «Лесопункт №2»
    return a[:6] == b[:6] or a in b or b in a


def lesnichestva(conn) -> List[dict]:
    """Какие лесничества / лесхозы встречаются в делянках (для выбора в настройках)."""
    out = []
    for lx, ln, k in conn.execute(
            "SELECT COALESCE(lesxoz, ''), COALESCE(lesnichestvo, ''), COUNT(DISTINCT delyanka_id) FROM delyanka_item "
            "GROUP BY 1, 2 ORDER BY 3 DESC").fetchall():
        if lx or ln:
            out.append({"leshoz": lx, "lesnichestvo": ln, "delyanok": k})
    return out


# Лесничества Влада (Настройки сайта → «Лесничество по умолчанию»).
SPISOK_LESNICHESTV = [
    "Болбасовское лесничество", "Дубровенское лесничество", "Кленовское лесничество",
    "Клюковское лесничество", "Копысское лесничество", "Лесопункт №1", "Лесопункт №2",
    "Ореховское лесничество", "Оршанское лесничество", "Осинторфское лесничество",
]


def nazvanie_lesnichestva(znach) -> str:
    """Номер («5») или любое написание → название из списка; иначе как есть."""
    t = str(znach or "").strip()
    if not t:
        return ""
    if t.isdigit():
        try:
            from app import map_features
            t = map_features.canonical_lesnichestvo(t) or t
        except Exception:  # noqa: BLE001
            pass
    for x in SPISOK_LESNICHESTV:
        if _norm_mesto(x) and _norm_mesto(x) == _norm_mesto(t):
            return x
    return t


def svoe(conn, n: Optional[dict] = None) -> dict:
    """Своё лесничество — главное (Влад 09.11: решаем по лесничеству, не по
    лесхозу). Из настроек книги, иначе из Настроек (вход), иначе самое
    частое в делянках. Лесхоз сверяется, только если задан в настройках книги."""
    n = n or nastroyki(conn)
    ln = (n.get("nazvanie_lesnichestva") or "").strip()
    if not ln:
        try:
            r = conn.execute("SELECT lesnichestvo FROM app_login WHERE id = 1").fetchone()
            ln = nazvanie_lesnichestva((r[0] if r else "") or "")
        except Exception:  # noqa: BLE001
            ln = ""
    if not ln:
        po_ln: Dict[str, int] = {}
        for x in lesnichestva(conn):
            if x["lesnichestvo"]:
                po_ln[x["lesnichestvo"]] = po_ln.get(x["lesnichestvo"], 0) + x["delyanok"]
        ln = max(po_ln, key=po_ln.get) if po_ln else ""
    return {"lesnichestvo": ln, "leshoz": (n.get("nazvanie_leshoza") or "").strip()}


def chuzhoe(sv: dict, mesta) -> bool:
    """mesta — [(лесхоз, лесничество), …] частей делянки / участка. Чужое —
    если ни одна часть не в своём лесничестве. Лесничество не указано — своё.
    Лесхоз проверяется, только если свой лесхоз задан в настройках."""
    if not sv.get("lesnichestvo") and not sv.get("leshoz"):
        return False
    for lx, ln in mesta:
        ln_ok = not str(ln or "").strip() or not sv.get("lesnichestvo") or _sovpadaet(ln, sv["lesnichestvo"])
        lx_ok = not sv.get("leshoz") or not str(lx or "").strip() or _sovpadaet(lx, sv["leshoz"])
        if ln_ok and lx_ok:
            return False
    return bool(mesta)


def ne_na_bumage(z: dict) -> List[int]:
    """Графы, где значение в программе отличается от вписанного на бумагу."""
    return [k for k in GRAFY if (z["grafy"].get(k) or "") != (z["na_bumage"].get(k) or "")]


# --------------------------------------------------------------------------- #
#   «Что вписать»
# --------------------------------------------------------------------------- #
def chto_vpisat(conn, vse_rubki: bool = False) -> dict:
    ensure(conn)
    n = nastroyki(conn)
    vse = zapisi(conn)
    v_knige_d = {z["delyanka_id"] for z in vse if z["delyanka_id"]}
    v_knige_u = {z["uchastok_id"] for z in vse if z["uchastok_id"]}

    # 1) ???????: ?????? ?????????? ???????? ????? (?? ?????????) ? ?? ? ?????.
    #    ??? ??????????????????? ????? ????? ?? ????????? (??. ????????? 10).
    novye = []
    chuzhie = []
    skryto_po_godu = []
    sv = svoe(conn, n)
    s_goda = n["kultury_s_goda"]
    for did, bilet, data_b, status in conn.execute(
            "SELECT id, nomer_lesorubochnogo_bileta, data_lesorubochnogo_bileta, status FROM delyanka "
            "WHERE TRIM(COALESCE(nomer_lesorubochnogo_bileta, '')) != ''").fetchall():
        if did in v_knige_d or (status or '').strip().lower() == '???????':
            continue
        d = _delyanka(conn, did)
        if d is None:
            continue
        akt = _akt(conn, did) or {}
        st = _storonnyaya(d)
        god_b = god_dokumenta_delyanki(d, akt, st)
        flag = d.get("kniga_lvlr_mesto") or ""
        if flag == "chuzhaya" or (flag != "svoya" and chuzhoe(sv, [(it.get("lesxoz"), it.get("lesnichestvo"))
                                                                    for it in d["items"]])):
            it0 = d["items"][0] if d["items"] else {}
            chuzhie.append({"tip": "delyanka", "id": did, "mesto": _mesto_delyanki(d), "vruchnuyu": flag == "chuzhaya",
                            "gde": ", ".join(x for x in (it0.get("lesnichestvo"), it0.get("lesxoz")) if x),
                            "god": god_b})
            continue
        if god_b and god_b < s_goda:
            skryto_po_godu.append({"tip": "delyanka", "id": did, "mesto": _mesto_delyanki(d),
                                   "bilet": f"?{bilet} ?? {data_b}" if data_b else f"?{bilet}",
                                   "god": god_b, "god_istochnik": "?????/???/???????"})
            continue
        kody = vid_rubki_kody(d)
        v_knigu = bool(set(kody) & V_KNIGU_KODY)
        neizvesten = not kody
        if not (v_knigu or neizvesten or vse_rubki):
            continue
        g = avto_iz_delyanki(conn, did)
        novye.append({"tip": "delyanka", "delyanka_id": did, "mesto": g.get(2) or d.get("nazvanie"),
                      "akt_data": akt.get("act_date") or "",
                      "bilet": f"?{bilet} ?? {data_b}" if data_b else f"?{bilet}",
                      "god": god_b, "sploshnaya": v_knigu, "vid_neizvesten": neizvesten,
                      "storonnyaya": bool(d.get("zagotovka_storonnyaya")),
                      "vid_rubki": ", ".join(kody), "grafy": g})
    # 2) ????????? ??????? ?? (???????? ???????? ??????????? ????????).
    spisany = {z["uchastok_id"] for z in vse if z.get("vid") == VID_SPISANIE}
    for (uid,) in conn.execute("SELECT DISTINCT uchastok_id FROM lesokultury_meropriyatiya WHERE tip = '????????'").fetchall():
        if uid in spisany:
            continue
        u = _uchastok(conn, uid)
        if u is None:
            continue
        if chuzhoe(sv, [("", u.get("lesnichestvo"))]):
            chuzhie.append({"tip": "spisanie", "id": uid, "mesto": _mesto_uchastka(u), "gde": u.get("lesnichestvo") or ""})
            continue
        m = spisanie_uchastka(u) or {}
        god_s = _god((m.get("dannye") or {}).get("akt_data")) or _god(m.get("data"))
        if god_s and god_s < s_goda:
            skryto_po_godu.append({"tip": "spisanie", "id": uid, "mesto": _mesto_uchastka(u),
                                   "bilet": f"??? ?? {_kd(m.get('data'))}" if m.get('data') else "????????",
                                   "god": god_s})
            continue
        g = avto_iz_spisaniya(conn, uid)
        novye.append({"tip": "spisanie", "uchastok_id": uid, "delyanka_id": u.get("delyanka_id"), "mesto": g.get(2),
                      "akt_data": _kd(m.get("data")), "god": god_s, "sploshnaya": False, "vid_rubki": "", "grafy": g})

    # 3) ? ??????? ?????: ????????? ????? ??????, ??? ???????? (????? -> ????).
    dopisat, rashozhdeniya, na_bumagu = [], [], []
    for z in vse:
        a = avto(conn, z)
        ver_id = z.get("taksaciya_versiya_id")
        ver_name = z.get("taksaciya_versiya")
        for k, v in a.items():
            tek = z["grafy"].get(k) or ""
            if not tek:
                dopisat.append({"id": z["id"], "nomer": z["nomer"], "razvorot": z["razvorot"], "stroka": z["stroka"],
                                "grafa": k, "nazvanie": NAZVANIYA[k], "znachenie": v,
                                "taksaciya_versiya_id": ver_id, "taksaciya_versiya": ver_name})
            elif tek != v and k not in (2,):
                rashozhdeniya.append({"id": z["id"], "nomer": z["nomer"], "grafa": k, "nazvanie": NAZVANIYA[k],
                                      "v_knige": tek, "seychas": v,
                                      "taksaciya_versiya_id": ver_id, "taksaciya_versiya": ver_name})
        raz = ne_na_bumage(z)
        if raz:
            na_bumagu.append({"id": z["id"], "nomer": z["nomer"], "razvorot": z["razvorot"], "stroka": z["stroka"],
                              "mesto": z["grafy"].get(2) or "", "grafy": [
                                  {"grafa": k, "nazvanie": NAZVANIYA[k], "znachenie": z["grafy"].get(k) or "",
                                   "bylo": z["na_bumage"].get(k) or ""} for k in raz], "vsya": len(raz) >= 10})
    novye.sort(key=lambda x: (-int(x["sploshnaya"]), x["mesto"]))
    return {"novye": novye, "dopisat": dopisat, "rashozhdeniya": rashozhdeniya, "na_bumagu": na_bumagu,
            "chuzhie": chuzhie, "skryto_po_godu": skryto_po_godu,
            "s_goda": s_goda, "svoe": sv, "sleduyushchiy_nomer": sleduyushchiy_nomer(conn)}


def _sovpadaet(a, b) -> bool:
    a, b = _norm_mesto(a), _norm_mesto(b)
    if not a or not b:
        return True  # не указано — не считаем чужим
    if re.findall(r"\d+", a) != re.findall(r"\d+", b):
        return False  # «Лесопункт №1» ≠ «Лесопункт №2»
    return a[:6] == b[:6] or a in b or b in a


def lesnichestva(conn) -> List[dict]:
    """Какие лесничества / лесхозы встречаются в делянках (для выбора в настройках)."""
    out = []
    for lx, ln, k in conn.execute(
            "SELECT COALESCE(lesxoz, ''), COALESCE(lesnichestvo, ''), COUNT(DISTINCT delyanka_id) FROM delyanka_item "
            "GROUP BY 1, 2 ORDER BY 3 DESC").fetchall():
        if lx or ln:
            out.append({"leshoz": lx, "lesnichestvo": ln, "delyanok": k})
    return out


# Лесничества Влада (Настройки сайта → «Лесничество по умолчанию»).
SPISOK_LESNICHESTV = [
    "Болбасовское лесничество", "Дубровенское лесничество", "Кленовское лесничество",
    "Клюковское лесничество", "Копысское лесничество", "Лесопункт №1", "Лесопункт №2",
    "Ореховское лесничество", "Оршанское лесничество", "Осинторфское лесничество",
]


def nazvanie_lesnichestva(znach) -> str:
    """Номер («5») или любое написание → название из списка; иначе как есть."""
    t = str(znach or "").strip()
    if not t:
        return ""
    if t.isdigit():
        try:
            from app import map_features
            t = map_features.canonical_lesnichestvo(t) or t
        except Exception:  # noqa: BLE001
            pass
    for x in SPISOK_LESNICHESTV:
        if _norm_mesto(x) and _norm_mesto(x) == _norm_mesto(t):
            return x
    return t


def svoe(conn, n: Optional[dict] = None) -> dict:
    """Своё лесничество — главное (Влад 09.11: решаем по лесничеству, не по
    лесхозу). Из настроек книги, иначе из Настроек (вход), иначе самое
    частое в делянках. Лесхоз сверяется, только если задан в настройках книги."""
    n = n or nastroyki(conn)
    ln = (n.get("nazvanie_lesnichestva") or "").strip()
    if not ln:
        try:
            r = conn.execute("SELECT lesnichestvo FROM app_login WHERE id = 1").fetchone()
            ln = nazvanie_lesnichestva((r[0] if r else "") or "")
        except Exception:  # noqa: BLE001
            ln = ""
    if not ln:
        po_ln: Dict[str, int] = {}
        for x in lesnichestva(conn):
            if x["lesnichestvo"]:
                po_ln[x["lesnichestvo"]] = po_ln.get(x["lesnichestvo"], 0) + x["delyanok"]
        ln = max(po_ln, key=po_ln.get) if po_ln else ""
    return {"lesnichestvo": ln, "leshoz": (n.get("nazvanie_leshoza") or "").strip()}


def chuzhoe(sv: dict, mesta) -> bool:
    """mesta — [(лесхоз, лесничество), …] частей делянки / участка. Чужое —
    если ни одна часть не в своём лесничестве. Лесничество не указано — своё.
    Лесхоз проверяется, только если свой лесхоз задан в настройках."""
    if not sv.get("lesnichestvo") and not sv.get("leshoz"):
        return False
    for lx, ln in mesta:
        ln_ok = not str(ln or "").strip() or not sv.get("lesnichestvo") or _sovpadaet(ln, sv["lesnichestvo"])
        lx_ok = not sv.get("leshoz") or not str(lx or "").strip() or _sovpadaet(lx, sv["leshoz"])
        if ln_ok and lx_ok:
            return False
    return bool(mesta)


def ne_na_bumage(z: dict) -> List[int]:
    """Графы, где значение в программе отличается от вписанного на бумагу."""
    return [k for k in GRAFY if (z["grafy"].get(k) or "") != (z["na_bumage"].get(k) or "")]


# --------------------------------------------------------------------------- #
#   «Что вписать»
# --------------------------------------------------------------------------- #
def chto_vpisat(conn, vse_rubki: bool = False) -> dict:
    ensure(conn)
    n = nastroyki(conn)
    vse = zapisi(conn)
    v_knige_d = {z["delyanka_id"] for z in vse if z["delyanka_id"]}
    v_knige_u = {z["uchastok_id"] for z in vse if z["uchastok_id"]}

    # 1) ???????: ?????? ?????????? ???????? ????? (?? ?????????) ? ?? ? ?????.
    #    ??? ??????????????????? ????? ????? ?? ????????? (??. ????????? 10).
    novye = []
    chuzhie = []
    skryto_po_godu = []
    sv = svoe(conn, n)
    s_goda = n["kultury_s_goda"]
    for did, bilet, data_b, status in conn.execute(
            "SELECT id, nomer_lesorubochnogo_bileta, data_lesorubochnogo_bileta, status FROM delyanka "
            "WHERE TRIM(COALESCE(nomer_lesorubochnogo_bileta, '')) != ''").fetchall():
        if did in v_knige_d or (status or '').strip().lower() == '???????':
            continue
        god_b = _god(data_b)
        d = _delyanka(conn, did)
        if d is None:
            continue
        flag = d.get("kniga_lvlr_mesto") or ""
        if flag == "chuzhaya" or (flag != "svoya" and chuzhoe(sv, [(it.get("lesxoz"), it.get("lesnichestvo"))
                                                                    for it in d["items"]])):
            it0 = d["items"][0] if d["items"] else {}
            chuzhie.append({"tip": "delyanka", "id": did, "mesto": _mesto_delyanki(d), "vruchnuyu": flag == "chuzhaya",
                            "gde": ", ".join(x for x in (it0.get("lesnichestvo"), it0.get("lesxoz")) if x),
                            "god": god_b})
            continue
        if god_b and god_b < s_goda:
            skryto_po_godu.append({"tip": "delyanka", "id": did, "mesto": _mesto_delyanki(d),
                                   "bilet": f"?{bilet} ?? {data_b}" if data_b else f"?{bilet}",
                                   "god": god_b})
            continue
        kody = vid_rubki_kody(d)
        v_knigu = bool(set(kody) & V_KNIGU_KODY)
        neizvesten = not kody
        if not (v_knigu or neizvesten or vse_rubki):
            continue
        akt = _akt(conn, did) or {}
        g = avto_iz_delyanki(conn, did)
        novye.append({"tip": "delyanka", "delyanka_id": did, "mesto": g.get(2) or d.get("nazvanie"),
                      "akt_data": akt.get("act_date") or "",
                      "bilet": f"?{bilet} ?? {data_b}" if data_b else f"?{bilet}",
                      "god": god_b, "sploshnaya": v_knigu, "vid_neizvesten": neizvesten,
                      "storonnyaya": bool(d.get("zagotovka_storonnyaya")),
                      "vid_rubki": ", ".join(kody), "grafy": g})
    # 2) ????????? ??????? ?? (???????? ???????? ??????????? ????????).
    spisany = {z["uchastok_id"] for z in vse if z.get("vid") == VID_SPISANIE}
    for (uid,) in conn.execute("SELECT DISTINCT uchastok_id FROM lesokultury_meropriyatiya WHERE tip = '????????'").fetchall():
        if uid in spisany:
            continue
        u = _uchastok(conn, uid)
        if u is None:
            continue
        if chuzhoe(sv, [("", u.get("lesnichestvo"))]):
            chuzhie.append({"tip": "spisanie", "id": uid, "mesto": _mesto_uchastka(u), "gde": u.get("lesnichestvo") or ""})
            continue
        m = spisanie_uchastka(u) or {}
        god_s = _god((m.get("dannye") or {}).get("akt_data")) or _god(m.get("data"))
        if god_s and god_s < s_goda:
            skryto_po_godu.append({"tip": "spisanie", "id": uid, "mesto": _mesto_uchastka(u),
                                   "bilet": f"??? ?? {_kd(m.get('data'))}" if m.get('data') else "????????",
                                   "god": god_s})
            continue
        g = avto_iz_spisaniya(conn, uid)
        novye.append({"tip": "spisanie", "uchastok_id": uid, "delyanka_id": u.get("delyanka_id"), "mesto": g.get(2),
                      "akt_data": _kd(m.get("data")), "god": god_s, "sploshnaya": False, "vid_rubki": "", "grafy": g})

    # 3) В строках книги: программа знает больше, чем записано (пусто → есть).
    dopisat, rashozhdeniya, na_bumagu = [], [], []
    for z in vse:
        a = avto(conn, z)
        for k, v in a.items():
            tek = z["grafy"].get(k) or ""
            if not tek:
                dopisat.append({"id": z["id"], "nomer": z["nomer"], "razvorot": z["razvorot"], "stroka": z["stroka"],
                                "grafa": k, "nazvanie": NAZVANIYA[k], "znachenie": v})
            elif tek != v and k not in (2,):
                rashozhdeniya.append({"id": z["id"], "nomer": z["nomer"], "grafa": k, "nazvanie": NAZVANIYA[k],
                                      "v_knige": tek, "seychas": v})
        raz = ne_na_bumage(z)
        if raz:
            na_bumagu.append({"id": z["id"], "nomer": z["nomer"], "razvorot": z["razvorot"], "stroka": z["stroka"],
                              "mesto": z["grafy"].get(2) or "", "vsya": not z["na_bumage"],
                              "grafy": [{"grafa": k, "znachenie": z["grafy"].get(k) or "",
                                         "bylo": z["na_bumage"].get(k) or ""} for k in raz]})
    return {"novye": novye, "dopisat": dopisat, "rashozhdeniya": rashozhdeniya, "na_bumagu": na_bumagu,
            "chuzhie": chuzhie, "svoe": sv, "sleduyushchiy_nomer": sleduyushchiy_nomer(conn)}
