# -*- coding: utf-8 -*-
"""
Роутер "Делянки" (screens/plots/) — оборачивает delyanka.py, не меняя его
внутреннюю логику.

Генерация документов (Акт/Листки/Техкарты/Акт готовности) — через
BackgroundTasks с сохранением в /backend/storage/documents/<task_id>/ и
записью в таблицу documents (см. app/doc_tasks.py). Статус опрашивается
через GET /api/tasks/{task_id}.
"""
import json
import re
import shutil
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

from app import legacy_bridge  # noqa: F401 — обязателен до import delyanka/db/config
import config as legacy_config
import db as legacy_db
import delyanka
import tehkarta_generator

from app import etap, korzina, storonnyaya
from app.database import get_conn, get_connection
from app.doc_tasks import new_task_dir, register_document
from app.paths import UPLOADS_DIR
from app.auth import get_current_user, map_reader, require_permission
import webext

router = APIRouter(prefix="/api/delyanki", tags=["delyanki"])


# --------------------------------------------------------------------------- #
#   CRUD делянок
# --------------------------------------------------------------------------- #
@router.get("/")
def list_delyanki(status: Optional[str] = None, conn=Depends(get_conn)):
    rows = delyanka.list_delyanki(conn, status=status)
    # «Рубит …» — сторонняя заготовка (app/storonnyaya.py), чтобы любой
    # список делянок на сайте мог пометить чужую делянку.
    st = storonnyaya.load(conn)
    # Этап (В работе / Дорублена / Освидетельствована …) — один бейдж на
    # всех экранах (app/etap.py).
    et = etap.etapy(conn, rows)
    poisk = _dlya_poiska(conn)
    for r in rows:
        r["storonnyaya"] = storonnyaya.kratko(st.get(r["id"]))
        r["etap"] = et.get(r["id"])
        r.update(poisk.get(r["id"], {}))
    return rows


def _dlya_poiska(conn) -> dict:
    """Для поиска и пометки дублей на экране «Делянки»: выделы (квартал,
    выдел, № лесосеки), лесничество, № билета, сколько актов и нарядов.
    Отказоустойчиво: в старой базе без какой-то таблицы — просто без этого."""
    out: Dict[int, Dict[str, Any]] = {}

    def q(sql):
        try:
            return conn.execute(sql).fetchall()
        except Exception:  # noqa: BLE001
            return []

    for did, kv, vd, ls, lesn in q("SELECT delyanka_id, kvartal, vydel, lesoseka_nomer, lesnichestvo "
                                   "FROM delyanka_item ORDER BY delyanka_id, poryadok, id"):
        o = out.setdefault(did, {"vydely": [], "lesnichestvo": ""})
        o["vydely"].append({"kv": str(kv or "").strip(), "vd": str(vd or "").strip(), "ls": str(ls or "").strip()})
        if lesn and not o["lesnichestvo"]:
            o["lesnichestvo"] = str(lesn).strip()
    for did, bilet in q("SELECT id, nomer_lesorubochnogo_bileta FROM delyanka"):
        out.setdefault(did, {})["bilet"] = str(bilet or "").strip()
    for did, n in q("SELECT delyanka_id, COUNT(*) FROM osvidetelstvovanie_acts GROUP BY delyanka_id"):
        out.setdefault(did, {})["n_aktov"] = n
    for did, n in q("SELECT delyanka_id, COUNT(*) FROM raskhod_naryad GROUP BY delyanka_id"):
        out.setdefault(did, {})["n_naryadov"] = n
    return out


class ManualDelyankaIn(BaseModel):
    nazvanie: str
    kvartal: str
    vydel: str
    lesnichestvo: Optional[str] = None


@router.post("/manual")
def create_delyanka_manual(body: ManualDelyankaIn,
                            user=Depends(require_permission("delyanka.edit")),
                            conn=Depends(get_conn)):
    """Создание делянки с карты (Фаза 6 плана доработки) — один выдел, без
    импорта MDO (см. delyanka.create_delyanka_manual). Тот же смысл, что
    и /import-mdo выше, только источник данных — тап по карте в
    приложении, а не .rtf файл."""
    delyanka_id = delyanka.create_delyanka_manual(
        conn, body.nazvanie, body.kvartal, body.vydel, body.lesnichestvo,
    )
    return {"delyanka_id": delyanka_id}


@router.get("/for-map")
def get_delyanki_for_map(conn=Depends(get_conn), _user=Depends(map_reader)):
    """Облегчённый список для подсветки делянок на живой карте (веб и
    мобильное приложение) — см. delyanka.list_delyanka_items_for_map."""
    # skryta — делянку не рисовать на карте (скрыта вручную, закрыта, вид
    # рубки не показывается); из списка не убираем: этим же списком телефон
    # выбирает делянку для отчёта. lesokultury — лежит на лесных культурах
    # (app/karta_pometki.py).
    from app import karta_pometki

    filtr = karta_pometki.Filtr(conn)
    rows = delyanka.list_delyanka_items_for_map(conn)
    for r in rows:
        filtr.razmetit_delyanku(r)
    # Сторонняя заготовка (app/storonnyaya.py): «рубит …» на карте и в
    # выборе делянки для отчёта; nashi_naryady=false — наряды пишет сам
    # заготовитель, телефон не предлагает такую делянку для отчёта.
    chuzhie = storonnyaya.load(conn)
    for r in rows:
        st = chuzhie.get(r["delyanka_id"])
        r["zagotovitel"] = storonnyaya.zagotovitel(st) if st is not None else None
        r["nashi_naryady"] = storonnyaya.vidna_nashim(st)
    return rows


# --------------------------------------------------------------------------- #
#   Импорт геометрии делянок из QGIS — перенесён в app/routers/map.py как
#   самостоятельный слой карты (POST /api/map/import-layer), больше НЕ
#   создаёт делянки. create_delyanka_from_geometry()/GET /geometries ниже
#   оставлены как есть — только для чтения уже существующих делянок с
#   собственным контуром (были заведены так раньше).
# --------------------------------------------------------------------------- #

@router.get("/geometries")
def get_delyanka_geometries(lesnichestvo: Optional[str] = None, conn=Depends(get_conn)):
    """FeatureCollection собственных контуров делянок (не выделов) — для
    показа на карте (веб LiveMap и мобильное приложение) поверх/вместо
    слоя выделов, там где делянка была заведена через импорт из QGIS и
    несёт свою геометрию (см. delyanka.list_delyanka_geometries)."""
    import json as _json

    rows = delyanka.list_delyanka_geometries(conn, lesnichestvo=lesnichestvo)
    features = []
    for row in rows:
        try:
            geom = _json.loads(row["geom_geojson"])
        except (TypeError, ValueError):
            continue
        features.append({
            "type": "Feature",
            "geometry": geom,
            "properties": {
                "item_id": row["item_id"],
                "delyanka_id": row["delyanka_id"],
                "nazvanie": row["nazvanie"],
                "status_rabot": row["status_rabot"],
                "kvartal": row["kvartal"],
                "vydel": row["vydel"],
                "lesnichestvo": row["lesnichestvo"],
                "ploshad": row["ploshad"],
            },
        })
    return {"type": "FeatureCollection", "features": features}


@router.get("/by-location")
def get_delyanki_by_location(kvartal: str, vydel: str, lesnichestvo: Optional[str] = None,
                              conn=Depends(get_conn)):
    """Ищет делянки, у которых есть выдел с таким кварталом/выделом — нужно
    Блоку 2 (живая карта): клик по полигону выдела на карте показывает
    карточку участка (GET /api/taxation/vydel — уже было готово), а этот
    эндпоинт добавляет к ней "это ещё и делянка №N, статус ...", если
    делянка на этот выдел уже заведена в системе.

    ВАЖНО: должен быть объявлен раньше "/{delyanka_id}" ниже — иначе
    FastAPI попытается прочитать "by-location" как delyanka_id: int и
    ответит 422 вместо вызова этого обработчика.

    Возвращает список (обычно 0 или 1 элемент, но delyanka_item не имеет
    уникального ограничения на kvartal+vydel+lesnichestvo, поэтому в
    принципе их может быть несколько — например, старая архивная делянка
    и новая на тот же выдел)."""
    q = """
        SELECT d.id AS delyanka_id, d.nazvanie, d.status AS delyanka_status,
               i.id AS item_id, i.status_rabot, i.ispolnitel_fio, i.data_vypolneniya
        FROM delyanka_item i
        JOIN delyanka d ON d.id = i.delyanka_id
        WHERE i.kvartal = ? AND i.vydel = ?
    """
    params = [kvartal, vydel]
    if lesnichestvo:
        q += " AND i.lesnichestvo LIKE ?"
        params.append(f"%{lesnichestvo}%")
    rows = conn.execute(q, params).fetchall()
    cols = ["delyanka_id", "nazvanie", "delyanka_status", "item_id", "status_rabot",
            "ispolnitel_fio", "data_vypolneniya"]
    return [dict(zip(cols, r)) for r in rows]


@router.get("/{delyanka_id}/foto")
def get_delyanka_foto(delyanka_id: int, conn=Depends(get_conn), _user=Depends(get_current_user)):
    """Фотолента делянки: отчёты, работы и метки с фото (app/fotolenta.py)."""
    from app import fotolenta
    return fotolenta.foto_delyanki(conn, delyanka_id)


@router.get("/{delyanka_id}")
def get_delyanka(delyanka_id: int, conn=Depends(get_conn)):
    d, items = delyanka.get_delyanka_full(conn, delyanka_id)
    if d is None:
        raise HTTPException(404, "Делянка не найдена")
    from app import vidy

    for it in items:
        # что карта покажет без ручного выбора — подсказка рядом с выпадающим списком
        avto = vidy.vid_rubki_info(None, it.get("mdo_raw_json"), d.get("meropriyatiya"),
                                   d.get("listok_namechaemoe_meropriyatie"))
        it["vid_rubki_avto_kod"] = avto["vid_rubki_kod"]
        it["gruppa_avto"] = avto["gruppa_label"] if avto["gruppa"] else ""
    d["storonnyaya"] = storonnyaya.kratko(storonnyaya.load(conn, [delyanka_id]).get(delyanka_id))
    d["etap"] = etap.odna(conn, delyanka_id)
    return {"delyanka": d, "items": items}


@router.patch("/{delyanka_id}")
def update_delyanka(delyanka_id: int, fields: Dict[str, Any],
                     user=Depends(require_permission("delyanka.edit")), conn=Depends(get_conn)):
    d, _ = delyanka.get_delyanka_full(conn, delyanka_id)
    if d is None:
        raise HTTPException(404, "Делянка не найдена")
    try:
        delyanka.update_delyanka_fields(conn, delyanka_id, **fields)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    webext.touch_updated_by(conn, "delyanka", delyanka_id, user["login"])
    return {"ok": True}


@router.delete("/{delyanka_id}")
def delete_delyanka(delyanka_id: int, user=Depends(require_permission("delyanka.delete")),
                     conn=Depends(get_conn)):
    d, _ = delyanka.get_delyanka_full(conn, delyanka_id)
    if d is None:
        raise HTTPException(404, "Делянка не найдена")
    # Сначала в корзину (можно вернуть 30 дней), потом прежнее удаление.
    snap = korzina.snapshot_delyanka(conn, delyanka_id)
    korzina_id = korzina.polozhit(conn, "delyanka", delyanka_id, d.get("nazvanie"),
                     snap, user["login"])
    korzina.otvyazat(conn, snap)
    delyanka.delete_delyanka(conn, delyanka_id)
    return {"ok": True, "v_korzine": True, "korzina_id": korzina_id}


@router.post("/{delyanka_id}/archive")
def archive_delyanka(delyanka_id: int, user=Depends(require_permission("delyanka.edit")),
                      conn=Depends(get_conn)):
    d, _ = delyanka.get_delyanka_full(conn, delyanka_id)
    if d is None:
        raise HTTPException(404, "Делянка не найдена")
    # Склады ЕГАИС закрепить за делянкой ДО закрытия (raskhod_v2).
    import raskhod_v2
    raskhod_v2.zamorozit_sklady_delyanki(conn, delyanka_id, user["login"])
    delyanka.archive_delyanka(conn, delyanka_id)
    webext.touch_updated_by(conn, "delyanka", delyanka_id, user["login"])
    return {"ok": True}


class ActivateDelyankaIn(BaseModel):
    nomer_lesorubochnogo_bileta: str
    data_lesorubochnogo_bileta: str
    # Сроки окончания заготовки/вывозки — переписываются из того же
    # лесорубочного билета прямо при активации (2026-11-02), чтобы не
    # вбивать их потом отдельно в Инспекции. Пустые — не трогаем.
    srok_zagotovki: Optional[str] = None
    srok_vyvozki: Optional[str] = None


@router.post("/{delyanka_id}/activate")
def activate_delyanka(delyanka_id: int, body: ActivateDelyankaIn,
                       user=Depends(require_permission("delyanka.edit")), conn=Depends(get_conn)):
    """Переводит делянку (обычно черновик после импорта МДО) в статус
    'активна' — только после этого она попадает в расход и акты
    освидетельствования (см. status= фильтр в list_delyanki)."""
    d, _ = delyanka.get_delyanka_full(conn, delyanka_id)
    if d is None:
        raise HTTPException(404, "Делянка не найдена")
    try:
        delyanka.activate_delyanka(
            conn, delyanka_id, body.nomer_lesorubochnogo_bileta, body.data_lesorubochnogo_bileta,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
    if (body.srok_zagotovki or "").strip() or (body.srok_vyvozki or "").strip():
        old_zag, old_vyv = legacy_db.get_delyanka_sroki(conn, delyanka_id)
        legacy_db.set_delyanka_sroki(conn, delyanka_id,
                                     (body.srok_zagotovki or "").strip() or old_zag,
                                     (body.srok_vyvozki or "").strip() or old_vyv)
    webext.touch_updated_by(conn, "delyanka", delyanka_id, user["login"])
    return {"ok": True}


@router.patch("/items/{item_id}")
def update_item(item_id: int, fields: Dict[str, Any],
                 user=Depends(require_permission("delyanka.edit")), conn=Depends(get_conn)):
    try:
        if "vid_rubki_kod" in fields:
            from app import vidy

            fields["vid_rubki_kod"] = vidy.proverit_vid_rubki(fields["vid_rubki_kod"])
        delyanka.update_delyanka_item(conn, item_id, **fields)
    except ValueError as e:
        raise HTTPException(400, str(e))
    webext.touch_updated_by(conn, "delyanka_item", item_id, user["login"])
    return {"ok": True}


@router.post("/items/{item_id}/abris")
def upload_abris(item_id: int, file: UploadFile = File(...), proekt: Optional[str] = Form(None),
                  user=Depends(require_permission("delyanka.edit")), conn=Depends(get_conn)):
    """Сохраняет PNG абриса, привязанный к выделу — заменяет мост
    QWebChannel (AbrisBridge) десктоп-версии обычной загрузкой файла.

    Блок 5 плана доработки отмечал баг: item_id раньше не проверялся —
    несуществующий выдел не давал ошибки, просто "терял" файл на диске
    (save_abris_image молча ничего не обновляет, если UPDATE не находит
    строку). Проверяем явно и отдаём 404, как везде в этом роутере
    (в delyanka.py нет отдельного get_delyanka_item — запрос напрямую,
    без изменения существующей бизнес-логики)."""
    exists = conn.execute("SELECT 1 FROM delyanka_item WHERE id=?", (item_id,)).fetchone()
    if exists is None:
        raise HTTPException(404, "Выдел делянки не найден")
    dest = UPLOADS_DIR / f"abris_{item_id}_{uuid4().hex}_{file.filename}"
    with open(dest, "wb") as f:
        shutil.copyfileobj(file.file, f)
    delyanka.save_abris_image(conn, item_id, str(dest))
    # Весь абрис (знаки, пасеки, зона, настройки печати) — чтобы открыть и
    # поправить. version >= 2 значит, что картинка — только поле чертежа
    # для листа 5.10 по шаблону (см. app/skhema_docx.py).
    if proekt is not None:
        if len(proekt) > 5_000_000:
            raise HTTPException(400, "Абрис слишком большой")
        try:
            json.loads(proekt)
        except ValueError:
            raise HTTPException(400, "Абрис: неверный формат данных")
        conn.execute("UPDATE delyanka_item SET abris_proekt_json = ? WHERE id = ?", (proekt, item_id))
        conn.commit()
    return {"ok": True, "abris_image_path": str(dest)}


@router.get("/items/{item_id}/skhema.docx")
def download_skhema_docx(item_id: int, conn=Depends(get_conn), _user=Depends(get_current_user)):
    """Лист «5.10. Схема разработки лесосеки» Word-файлом строго по шаблону."""
    from app import skhema_docx

    row = conn.execute("SELECT abris_image_path, abris_proekt_json, kvartal, vydel FROM delyanka_item WHERE id=?",
                       (item_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Выдел делянки не найден")
    image_path, proekt, kvartal, vydel = row
    if not image_path or not Path(image_path).exists() or not skhema_docx.is_template_drawing(proekt):
        raise HTTPException(409, "Откройте абрис и сохраните его заново — старый абрис сохранён целым листом")
    data = skhema_docx.build_docx(image_path, legacy_config.RESOURCE_DIR)
    from urllib.parse import quote

    name = f"Схема_5.10_кв{kvartal or ''}_выд{vydel or ''}.docx"
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


def _get_item_full(conn, item_id: int):
    row = conn.execute("SELECT * FROM delyanka_item WHERE id=?", (item_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Выдел делянки не найден")
    cols = [d[1] for d in conn.execute("PRAGMA table_info(delyanka_item)").fetchall()]
    item = dict(zip(cols, row))
    delyanka = conn.execute("SELECT * FROM delyanka WHERE id=?", (item["delyanka_id"],)).fetchone()
    dcols = [d[1] for d in conn.execute("PRAGMA table_info(delyanka)").fetchall()]
    d = dict(zip(dcols, delyanka)) if delyanka else {}
    return item, d


@router.get("/items/{item_id}/perechet.docx")
def download_perechet_docx(item_id: int, conn=Depends(get_conn), _user=Depends(get_current_user)):
    """Вариант A: ведомость перечета (DOCX-шаблон), заполненная из МДО/делянки."""
    from app import perechet_doc
    from urllib.parse import quote

    item, d = _get_item_full(conn, item_id)
    data = perechet_doc.build_docx(item, d)
    name = f"Перечетная_ведомость_кв{item.get('kvartal') or ''}_в{item.get('vydel') or ''}.docx"
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


@router.get("/items/{item_id}/perechet-blank.pdf")
def download_perechet_blank_pdf(item_id: int, conn=Depends(get_conn), _user=Depends(get_current_user)):
    """Вариант B: ведомость перечета, напечатанная поверх скана бланка (PDF)."""
    from app import perechet_doc
    from urllib.parse import quote

    item, d = _get_item_full(conn, item_id)
    blank = Path(__file__).resolve().parent.parent / "shablony" / perechet_doc.BLANK_PDF_NAME
    data = perechet_doc.build_pdf_overlay(item, d, blank_pdf_path=str(blank))
    name = f"Перечетная_ведомость_кв{item.get('kvartal') or ''}_в{item.get('vydel') or ''}_на_бланке.pdf"
    return Response(data, media_type="application/pdf",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


# Собственный контур лесосеки (delyanka_item.geom_geojson, WGS84): из QGIS,
# JSON «Лесного стража» или сохранённый из абриса. На карте лесосека тогда
# рисуется им, а абрис открывается с ним вместо примера.
def _item_for_kontur(conn, item_id: int):
    row = conn.execute("SELECT kvartal, vydel, lesnichestvo, ploshad, geom_geojson FROM delyanka_item WHERE id=?",
                       (item_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Выдел делянки не найден")
    return row


@router.get("/items/{item_id}/sosedi")
def get_item_sosedi(item_id: int, bbox: str, conn=Depends(get_conn), _user=Depends(get_current_user)):
    """Соседние выдела и кварталы для абриса — окно bbox="minx,miny,maxx,maxy"
    в метрах UTM 35N (как рисует редактор), см. app/abris_sosedi.py.
    Нет границ / лесничества — не ошибка, а {"found": false, "prichina"}."""
    from app import abris_sosedi

    lesnichestvo = _item_for_kontur(conn, item_id)[2]
    try:
        minx, miny, maxx, maxy = (float(x) for x in bbox.split(","))
    except ValueError:
        raise HTTPException(400, "bbox: четыре числа через запятую")
    try:
        return {"found": True, **abris_sosedi.okno(legacy_config.LCH_MAP.get(lesnichestvo or ""), minx, miny, maxx, maxy)}
    except abris_sosedi.SosediError as e:
        return {"found": False, "prichina": str(e)}
    except Exception as e:  # noqa: BLE001 — битый файл границ не должен ронять абрис
        return {"found": False, "prichina": f"границы не прочитались: {e}"}


@router.get("/items/{item_id}/kontur")
def get_item_kontur(item_id: int, conn=Depends(get_conn), _user=Depends(get_current_user)):
    """{"geometry", "ploshad_kontura", "abris"} — abris: точки для абриса (UTM 35N)."""
    from app import kontur as kontur_mod

    kvartal, vydel, lesnichestvo, ploshad, geom = _item_for_kontur(conn, item_id)
    proekt_row = conn.execute("SELECT abris_proekt_json FROM delyanka_item WHERE id=?", (item_id,)).fetchone()
    try:
        proekt = json.loads(proekt_row[0]) if proekt_row and proekt_row[0] else None
    except ValueError:
        proekt = None
    if not geom:
        return {"geometry": None, "ploshad_kontura": None, "abris": None, "proekt": proekt}
    try:
        geometry = json.loads(geom)
    except ValueError:
        return {"geometry": None, "ploshad_kontura": None, "abris": None, "proekt": proekt}
    meta = {"item_id": item_id, "num_kv": kvartal, "num_vds": vydel, "lesnich_text": lesnichestvo,
            "num_lch": legacy_config.LCH_MAP.get(lesnichestvo or "")}
    return {"geometry": geometry, "ploshad_kontura": kontur_mod.area_ha(geometry),
            "abris": kontur_mod.to_abris(geometry, meta), "proekt": proekt}


@router.post("/items/{item_id}/kontur")
async def upload_item_kontur(item_id: int, file: UploadFile = File(...), conn=Depends(get_conn),
                             user=Depends(require_permission("delyanka.edit"))):
    """Файл контура лесосеки: GeoJSON, shp в .zip, KML, GPKG или JSON «Лесного стража»."""
    from app import kontur as kontur_mod

    ploshad = _item_for_kontur(conn, item_id)[3]
    try:
        geometry, area = kontur_mod.parse(await file.read(), file.filename or "")
    except kontur_mod.KonturError as exc:
        raise HTTPException(400, str(exc))
    conn.execute("UPDATE delyanka_item SET geom_geojson = ? WHERE id = ?",
                 (json.dumps(geometry, ensure_ascii=False), item_id))
    conn.commit()
    webext.touch_updated_by(conn, "delyanka_item", item_id, user["login"])
    try:
        own = float(str(ploshad).replace(",", "."))
    except (TypeError, ValueError):
        own = None
    warning = None
    if own and abs(own - area) > max(0.1, own * 0.1):
        warning = f"Площадь контура {area} га, у лесосеки записано {own} га — проверьте"
    return {"ok": True, "ploshad_kontura": area, "warning": warning}


@router.delete("/items/{item_id}/kontur")
def delete_item_kontur(item_id: int, conn=Depends(get_conn), user=Depends(require_permission("delyanka.edit"))):
    _item_for_kontur(conn, item_id)
    conn.execute("UPDATE delyanka_item SET geom_geojson = NULL WHERE id = ?", (item_id,))
    conn.commit()
    return {"ok": True}


# --------------------------------------------------------------------------- #
#   Импорт МДО (.rtf) — фоновая задача (парсинг + сверка с таксацией)
# --------------------------------------------------------------------------- #
# Блок C.2 плана доработки ("нет окна выбора главного выдела"): раньше
# ask_vydel был заглушкой, всегда возвращавшей "отмена" — delyanka.py молча
# брал первое найденное число как главный выдел, без участия пользователя.
#
# Теперь ask_vydel(text, title) реально показывает диалог, но не через
# Tkinter/Qt (на headless-сервере это невозможно), а через двухшаговый
# веб-флоу: задача переводится в статус 'needs_vydel_choice' с вариантами,
# а этот СИНХРОННЫЙ колбэк (таким его ожидает delyanka.py) блокирует
# фоновый поток на threading.Event, пока фронт не пришлёт ответ через
# POST /api/delyanki/import-mdo/{task_id}/resolve-vydel. Блокировка потока
# безопасна: BackgroundTasks выполняет синхронные функции в отдельном
# потоке threadpool'а (run_in_threadpool), а не в основном event loop'е —
# остальные запросы к API (включая сам resolve-vydel) обрабатываются
# независимо. VYDEL_CHOICE_TIMEOUT_SECONDS — защита от того, чтобы поток
# не завис навсегда, если пользователь закрыл вкладку и не ответил.
VYDEL_CHOICE_TIMEOUT_SECONDS = 20 * 60  # 20 минут

# task_id -> {"event": threading.Event, "answer": Optional[str]}
_pending_vydel_choices: Dict[str, Dict[str, Any]] = {}
_pending_vydel_lock = threading.Lock()

_VYDEL_CANDIDATES_RE = re.compile(r"Указано несколько выделов:\s*(.+)")


def _extract_vydel_candidates(text: str) -> List[str]:
    """Достаёт номера-кандидаты из текста вопроса, который формирует
    delyanka.py (см. create_delyanka_from_mdo) — сам текст туда передаётся
    как есть, отдельного канала для структурированных данных у колбэка
    ask_vydel(text, title) нет, поэтому парсим ту же строку, что видел бы
    пользователь в диалоге."""
    m = _VYDEL_CANDIDATES_RE.search(text)
    raw = m.group(1).splitlines()[0] if m else text
    return re.findall(r"\d+", raw)


def _klyuchi_vydelov(conn, delyanka_id: int) -> set:
    """Набор (лесничество, квартал, выдел, № лесосеки) делянки — по нему
    узнаём повторный импорт того же МДО."""
    norm = lambda v: re.sub(r"\s+", "", str(v or "")).lower()  # noqa: E731
    return {
        (norm(r[0]), norm(r[1]), norm(r[2]), norm(r[3]))
        for r in conn.execute(
            "SELECT lesnichestvo, kvartal, vydel, lesoseka_nomer FROM delyanka_item WHERE delyanka_id = ?",
            (delyanka_id,),
        ).fetchall()
    }



def _norm_key(v):
    return re.sub(r"\s+", "", str(v or "")).lower()


def _item_match_key(it):
    return (_norm_key(it.get("lesnichestvo")), _norm_key(it.get("kvartal")), _norm_key(it.get("vydel")), _norm_key(it.get("lesoseka_nomer")))


def _safe_float(v):
    try:
        if v is None or v == "":
            return None
        return float(str(v).replace(",", "."))
    except Exception:
        return None


def _item_hvorost_porody(item):
    raw = item.get("mdo_raw_json")
    try:
        mdo = json.loads(raw) if raw else {}
    except Exception:
        mdo = {}
    vol = (mdo or {}).get("poroda_volumes") or {}
    out = {}
    for p, v in vol.items():
        if p == "Итого по лесосеке" or not isinstance(v, dict):
            continue
        nel = _safe_float(v.get("nelikvid")) or 0.0
        krona = _safe_float(v.get("likvid_iz_krony")) or 0.0
        if nel > 0 or krona > 0:
            out[p] = {"nelikvid": round(nel, 4), "likvid_iz_krony": round(krona, 4)}
    return out


def _item_snapshot(it):
    return {
        "ploshad": _safe_float(it.get("ploshad")),
        "vyrubaemyy_zapas": _safe_float(it.get("vyrubaemyy_zapas")),
        "sostav": it.get("sostav") or "",
        "vozrast": it.get("vozrast") or "",
        "hvorost_porody": _item_hvorost_porody(it),
        "mdo_source_file": it.get("mdo_source_file") or "",
    }


def _build_import_conflict(conn, new_id: int, existing_id: int, existing_nazv: str):
    """Сравнить импортированную (новую) делянку с существующей и вернуть предложение обновления."""
    _nd, new_items = delyanka.get_delyanka_full(conn, new_id)
    _ed, ex_items = delyanka.get_delyanka_full(conn, existing_id)
    new_by_key = {_item_match_key(it): it for it in new_items}
    ex_by_key = {_item_match_key(it): it for it in ex_items}
    diffs = []
    all_keys = list(dict.fromkeys([_item_match_key(it) for it in new_items] + [_item_match_key(it) for it in ex_items]))
    for k in all_keys:
        ni = new_by_key.get(k)
        ei = ex_by_key.get(k)
        label = f"кв.{(ni or ei or {}).get('kvartal','?')} выд.{(ni or ei or {}).get('vydel','?')}"
        if ni and not ei:
            diffs.append({
                "type": "new_item",
                "label": label,
                "incoming": _item_snapshot(ni),
                "existing_item_id": None,
                "incoming_mdo_raw_json": ni.get("mdo_raw_json"),
                "incoming_fields": {f: ni.get(f) for f in ["lesxoz","lesnichestvo","kvartal","vydel","lesoseka_nomer","kategoriya_lesov","ploshad","zapas_na_ga","vyrubaemyy_zapas","proishozhdenie","sostav","vozrast","polnota","tip_lesa","bonitet","krasnaya_kniga","mdo_source_file","mdo_raw_json"]},
            })
            continue
        if ei and not ni:
            continue
        ns = _item_snapshot(ni)
        es = _item_snapshot(ei)
        changes = []
        for field, name in [("ploshad","Площадь"), ("vyrubaemyy_zapas","Вырубаемый запас"), ("sostav","Состав"), ("vozrast","Возраст")]:
            if str(ns.get(field) or "") != str(es.get(field) or ""):
                changes.append({"field": field, "name": name, "old": es.get(field), "new": ns.get(field)})
        np = ns.get("hvorost_porody") or {}
        ep = es.get("hvorost_porody") or {}
        hv_changes = []
        for por in sorted(set(np.keys()) | set(ep.keys())):
            nnel = (np.get(por) or {}).get("nelikvid", 0.0)
            enel = (ep.get(por) or {}).get("nelikvid", 0.0)
            if abs(float(nnel) - float(enel)) > 0.001:
                hv_changes.append({"poroda": por, "old_nelikvid": enel, "new_nelikvid": nnel, "new_likvid_iz_krony": (np.get(por) or {}).get("likvid_iz_krony", 0.0)})
        if changes or hv_changes or (ni.get("mdo_raw_json") and ni.get("mdo_raw_json") != ei.get("mdo_raw_json")):
            diffs.append({
                "type": "changed_item",
                "label": label,
                "existing_item_id": ei.get("id"),
                "existing": es,
                "incoming": ns,
                "changes": changes,
                "hvorost_changes": hv_changes,
                "incoming_mdo_raw_json": ni.get("mdo_raw_json"),
                "incoming_fields": {f: ni.get(f) for f in ["ploshad","vyrubaemyy_zapas","sostav","vozrast","polnota","tip_lesa","mdo_source_file","mdo_raw_json"]},
            })
    has_changes = any(d.get("type") == "new_item" or d.get("changes") or d.get("hvorost_changes") or ((d.get("incoming") or {}).get("mdo_source_file") != (d.get("existing") or {}).get("mdo_source_file")) for d in diffs)
    has_hvorost = any((d.get("incoming") or {}).get("hvorost_porody") for d in diffs)
    return {
        "existing_delyanka_id": existing_id,
        "existing_nazvanie": existing_nazv,
        "has_changes": has_changes,
        "has_hvorost": has_hvorost,
        "diffs": diffs,
    }

def _ubrat_povtory(conn, new_ids: List[int]) -> tuple:
    """Удалить только что созданные дубли такой же делянки.
    Возвращает (оставленные, уже_есть, конфликты_для_обновления)."""
    ostavleny, uzhe_est, conflicts = [], [], []
    for i, new_id in enumerate(new_ids):
        klyuchi = _klyuchi_vydelov(conn, new_id)
        twin = None
        ne_smotret = new_ids[i:]
        if klyuchi and all(k[1] and k[2] for k in klyuchi):
            for (other_id, nazv) in conn.execute(
                "SELECT id, nazvanie FROM delyanka WHERE id NOT IN (%s) ORDER BY id"
                % ",".join("?" * len(ne_smotret)), ne_smotret,
            ).fetchall():
                if _klyuchi_vydelov(conn, other_id) == klyuchi:
                    twin = (other_id, nazv)
                    break
        if twin:
            try:
                conflict = _build_import_conflict(conn, new_id, twin[0], twin[1])
            except Exception:
                conflict = {"existing_delyanka_id": twin[0], "existing_nazvanie": twin[1], "has_changes": False, "has_hvorost": False, "diffs": []}
            delyanka.delete_delyanka(conn, new_id)
            uzhe_est.append({"id": twin[0], "nazvanie": twin[1]})
            conflicts.append(conflict)
        else:
            ostavleny.append(new_id)
    return ostavleny, uzhe_est, conflicts


def _run_import_mdo(task_id: str, rtf_paths: List[str], merge_into_one: bool):
    conn = get_connection()
    try:
        webext.set_task_running(conn, task_id, progress=f"0/{len(rtf_paths)}")

        def ask_vydel(text: str, title: str) -> str:
            candidates = _extract_vydel_candidates(text)
            event = threading.Event()
            with _pending_vydel_lock:
                _pending_vydel_choices[task_id] = {"event": event, "answer": None}
            webext.set_task_needs_input(
                conn, task_id, "needs_vydel_choice",
                {"question": text, "title": title, "candidates": candidates},
            )
            answered = event.wait(timeout=VYDEL_CHOICE_TIMEOUT_SECONDS)
            with _pending_vydel_lock:
                entry = _pending_vydel_choices.pop(task_id, {})
            if not answered:
                raise TimeoutError(
                    "Не получен ответ на выбор главного выдела в течение "
                    f"{VYDEL_CHOICE_TIMEOUT_SECONDS // 60} минут — запустите импорт заново."
                )
            # Возвращаемся в 'running', чтобы фронт (pollTask) вышел из
            # режима диалога и снова показывал обычный индикатор загрузки —
            # актуально при merge_into_one=True/пачке файлов, где ask_vydel
            # может быть вызван ещё раз для следующего составного выдела.
            webext.set_task_running(conn, task_id, progress=f"0/{len(rtf_paths)}")
            return entry.get("answer") or ""

        if merge_into_one:
            delyanka_id, not_found = delyanka.create_delyanka_from_mdo(conn, rtf_paths, ask_vydel=ask_vydel)
            result = {"delyanka_ids": [delyanka_id], "not_found_in_taxation": not_found, "errors": []}
        else:
            results, errors = delyanka.create_delyanki_from_mdo_batch(conn, rtf_paths, ask_vydel=ask_vydel)
            result = {
                "delyanka_ids": [r[1] for r in results],
                "not_found_in_taxation": [nf for r in results for nf in r[2]],
                "errors": [{"file": e[0], "error": e[1]} for e in errors],
            }
        result["delyanka_ids"], result["uzhe_est"], result["conflicts"] = _ubrat_povtory(conn, result["delyanka_ids"])
        webext.set_task_done(conn, task_id, result=result)
    except Exception as e:  # noqa: BLE001
        webext.set_task_error(conn, task_id, str(e))
    finally:
        for p in rtf_paths:
            Path(p).unlink(missing_ok=True)
        conn.close()


@router.post("/import-mdo")
def import_mdo(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
    merge_into_one: bool = False,
    user=Depends(require_permission("delyanka.edit")),
    conn=Depends(get_conn),
):
    """Загружает один или несколько файлов МДО (.rtf).
    merge_into_one=false (по умолчанию) — штатный сценарий: КАЖДЫЙ файл
    становится ОТДЕЛЬНОЙ делянкой (create_delyanki_from_mdo_batch).
    merge_into_one=true — все файлы объединяются в ОДНУ делянку с
    несколькими выделами (create_delyanka_from_mdo)."""
    saved_paths = []
    for f in files:
        dest = UPLOADS_DIR / f"mdo_{uuid4().hex}_{f.filename}"
        with open(dest, "wb") as out:
            shutil.copyfileobj(f.file, out)
        saved_paths.append(str(dest))

    task_id = webext.create_task(conn, "import_mdo")
    background_tasks.add_task(_run_import_mdo, task_id, saved_paths, merge_into_one)
    return {"task_id": task_id}


class ResolveVydelIn(BaseModel):
    answer: str = ""


class ApplyImportIn(BaseModel):
    existing_delyanka_id: int
    existing_item_id: int | None = None
    incoming_fields: dict = {}
    apply_fields: list[str] = []
    add_hvorost_porody: list[str] = []  # породы хвороста (из МДО) добавить в учёт/лимит
    set_hvorost_source_mdo: bool = True


@router.post("/import-mdo/apply-update")
def apply_import_update(payload: ApplyImportIn,
                        user=Depends(require_permission("delyanka.edit")),
                        conn=Depends(get_conn)):
    """Применить обновление существующей делянки по данным нового МДО (из конфликта импорта)."""
    d, items = delyanka.get_delyanka_full(conn, payload.existing_delyanka_id)
    if d is None:
        raise HTTPException(404, "Делянка не найдена")

    item = None
    if payload.existing_item_id:
        item = next((it for it in items if it.get("id") == payload.existing_item_id), None)
    if item is None and items:
        item = items[0]
    if item is None:
        raise HTTPException(404, "Выдел делянки не найден")

    allowed = {"ploshad","vyrubaemyy_zapas","sostav","vozrast","polnota","tip_lesa","mdo_source_file","mdo_raw_json","kategoriya_lesov","zapas_na_ga","proishozhdenie","bonitet","krasnaya_kniga","lesoseka_nomer","lesxoz","lesnichestvo","kvartal","vydel"}
    fields = {}
    for k in (payload.apply_fields or []):
        if k in allowed and k in (payload.incoming_fields or {}):
            fields[k] = payload.incoming_fields.get(k)
    # always allow mdo_raw_json if asked explicitly or if any field applied and present
    if "mdo_raw_json" in (payload.apply_fields or []) and payload.incoming_fields.get("mdo_raw_json"):
        fields["mdo_raw_json"] = payload.incoming_fields.get("mdo_raw_json")
    if "mdo_source_file" in (payload.apply_fields or []) and payload.incoming_fields.get("mdo_source_file"):
        fields["mdo_source_file"] = payload.incoming_fields.get("mdo_source_file")

    if fields:
        delyanka.update_delyanka_item(conn, item["id"], **fields)

    hvorost_info = None
    if payload.add_hvorost_porody:
        try:
            import hvorost as _h
            _h.ensure(conn)
            if payload.set_hvorost_source_mdo:
                # merge with existing selected porody
                existing = _h.vybrannye_porody(conn, [payload.existing_delyanka_id]).get(payload.existing_delyanka_id)
                if existing is None:
                    # None means "all available" - keep as all by including new + existing available
                    # compute available from updated item
                    d2, items2 = delyanka.get_delyanka_full(conn, payload.existing_delyanka_id)
                    avail = []
                    for it in items2:
                        avail.extend(list(_h.mdo_porody_options(it).keys()))
                    merged = list(dict.fromkeys(avail))
                else:
                    merged = list(dict.fromkeys(list(existing) + list(payload.add_hvorost_porody)))
                _h.set_istochnik(conn, payload.existing_delyanka_id, "mdo", porody=merged)
            else:
                existing = _h.vybrannye_porody(conn, [payload.existing_delyanka_id]).get(payload.existing_delyanka_id) or []
                merged = list(dict.fromkeys(list(existing) + list(payload.add_hvorost_porody)))
                _h.set_porody(conn, payload.existing_delyanka_id, merged)
            hvorost_info = {"selected_porody": merged}
        except Exception as e:
            raise HTTPException(400, f"Не удалось обновить хворост: {e}") from e

    return {"ok": True, "delyanka_id": payload.existing_delyanka_id, "updated_item_id": item["id"], "updated_fields": list(fields.keys()), "hvorost": hvorost_info}


@router.post("/import-mdo/{task_id}/resolve-vydel")
def resolve_vydel_choice(task_id: str, payload: ResolveVydelIn,
                          user=Depends(require_permission("delyanka.edit"))):
    """Отвечает на диалог "выбор главного выдела", которым ask_vydel()
    внутри _run_import_mdo() (см. выше) блокирует фоновый поток при
    составной записи выдела в МДО (Блок C.2 плана доработки).

    payload.answer — номер выдела, который выбрал/ввёл пользователь, либо
    "" (эквивалент нажатия "Отмена" в старом Tkinter-диалоге — delyanka.py
    в этом случае сам берёт первое найденное число как главный выдел, см.
    default_match в create_delyanka_from_mdo)."""
    with _pending_vydel_lock:
        entry = _pending_vydel_choices.get(task_id)
        if entry is None:
            raise HTTPException(
                409,
                "Задача не ожидает выбора выдела (уже отвечена, ещё не дошла "
                "до диалога или истёк таймаут ожидания — запустите импорт заново)",
            )
        entry["answer"] = payload.answer
        entry["event"].set()
    return {"ok": True}


# --------------------------------------------------------------------------- #
#   Пресеты составов комиссии
# --------------------------------------------------------------------------- #
class PresetIn(BaseModel):
    nazvanie: str
    fields: Dict[str, Any] = {}


@router.get("/presets/komissiya")
def list_komissiya_presets(conn=Depends(get_conn)):
    """Составы комиссий делянки + комиссии из пресетов акта
    освидетельствования (Инспекция) — один общий справочник."""
    own = delyanka.list_komissiya_presets(conn)
    names = {p["nazvanie"] for p in own}
    for p in legacy_db.list_osvidetelstvovanie_presets(conn):
        if p["nazvanie"] in names or not (p.get("predsedatel_fio") or p.get("chleny")):
            continue
        own.append({"id": None, "nazvanie": p["nazvanie"], "predsedatel_dolzhnost": p.get("predsedatel_dolzhnost") or "",
                    "predsedatel_fio": p.get("predsedatel_fio") or "", "chleny": p.get("chleny") or [],
                    "iz_inspekcii": True})
    return sorted(own, key=lambda p: p["nazvanie"])


@router.post("/presets/komissiya")
def save_komissiya_preset(preset: PresetIn, user=Depends(require_permission("delyanka.edit")),
                           conn=Depends(get_conn)):
    delyanka.save_komissiya_preset(conn, preset.nazvanie, **preset.fields)
    return {"ok": True}


@router.delete("/presets/komissiya/{preset_id}")
def delete_komissiya_preset(preset_id: int, user=Depends(require_permission("delyanka.edit")),
                             conn=Depends(get_conn)):
    delyanka.delete_komissiya_preset(conn, preset_id)
    return {"ok": True}


@router.get("/presets/listok")
def list_listok_presets(conn=Depends(get_conn)):
    return delyanka.list_listok_komissiya_presets(conn)


@router.post("/presets/listok")
def save_listok_preset(preset: PresetIn, user=Depends(require_permission("delyanka.edit")),
                        conn=Depends(get_conn)):
    delyanka.save_listok_komissiya_preset(conn, preset.nazvanie, **preset.fields)
    return {"ok": True}


@router.delete("/presets/listok/{preset_id}")
def delete_listok_preset(preset_id: int, user=Depends(require_permission("delyanka.edit")),
                          conn=Depends(get_conn)):
    delyanka.delete_listok_komissiya_preset(conn, preset_id)
    return {"ok": True}


@router.get("/presets/tehkarta")
def list_tehkarta_presets(conn=Depends(get_conn)):
    return delyanka.list_tehkarta_komissiya_presets(conn)


@router.post("/presets/tehkarta")
def save_tehkarta_preset(preset: PresetIn, user=Depends(require_permission("delyanka.edit")),
                          conn=Depends(get_conn)):
    delyanka.save_tehkarta_komissiya_preset(conn, preset.nazvanie, **preset.fields)
    return {"ok": True}


@router.delete("/presets/tehkarta/{preset_id}")
def delete_tehkarta_preset(preset_id: int, user=Depends(require_permission("delyanka.edit")),
                            conn=Depends(get_conn)):
    delyanka.delete_tehkarta_komissiya_preset(conn, preset_id)
    return {"ok": True}


# --------------------------------------------------------------------------- #
#   Генерация документов делянки (фоновые задачи)
# --------------------------------------------------------------------------- #
def _run_generate_akt(task_id: str, delyanka_id: int, created_by: Optional[str]):
    conn = get_connection()
    task_dir = new_task_dir(task_id)
    try:
        webext.set_task_running(conn, task_id)
        output_path = task_dir / f"Akt_{delyanka_id}.xlsx"
        path = delyanka.generate_akt_for_delyanka(
            conn, delyanka_id, templates_dir=legacy_config.RESOURCE_DIR, output_path=str(output_path)
        )
        doc_id = register_document(conn, "akt", delyanka_id, path, created_by=created_by)
        webext.set_task_done(conn, task_id, result={"document_ids": [doc_id]})
    except Exception as e:  # noqa: BLE001
        register_document(conn, "akt", delyanka_id, "", created_by=created_by,
                           status="ошибка", error_text=str(e))
        webext.set_task_error(conn, task_id, str(e))
    finally:
        conn.close()


def _run_generate_listki(task_id: str, delyanka_id: int, created_by: Optional[str]):
    conn = get_connection()
    task_dir = new_task_dir(task_id)
    try:
        webext.set_task_running(conn, task_id)
        paths = delyanka.generate_listki_for_delyanka(
            conn, delyanka_id, templates_dir=legacy_config.RESOURCE_DIR, output_dir=str(task_dir)
        )
        doc_ids = [register_document(conn, "listok", delyanka_id, p, created_by=created_by) for p in paths]
        webext.set_task_done(conn, task_id, result={"document_ids": doc_ids})
    except Exception as e:  # noqa: BLE001
        register_document(conn, "listok", delyanka_id, "", created_by=created_by,
                           status="ошибка", error_text=str(e))
        webext.set_task_error(conn, task_id, str(e))
    finally:
        conn.close()


def _run_generate_tehkarty(task_id: str, delyanka_id: int, created_by: Optional[str]):
    conn = get_connection()
    task_dir = new_task_dir(task_id)
    try:
        webext.set_task_running(conn, task_id)
        paths = delyanka.generate_tehkarty_for_delyanka(
            conn, delyanka_id, output_dir=str(task_dir), templates_dir=legacy_config.RESOURCE_DIR
        )
        doc_ids = [register_document(conn, "tehkarta", delyanka_id, p, created_by=created_by) for p in paths]
        webext.set_task_done(conn, task_id, result={"document_ids": doc_ids})
    except Exception as e:  # noqa: BLE001
        register_document(conn, "tehkarta", delyanka_id, "", created_by=created_by,
                           status="ошибка", error_text=str(e))
        webext.set_task_error(conn, task_id, str(e))
    finally:
        conn.close()


def _run_generate_akt_gotovnosti(task_id: str, delyanka_id: int, created_by: Optional[str]):
    conn = get_connection()
    task_dir = new_task_dir(task_id)
    try:
        webext.set_task_running(conn, task_id)
        d, items = delyanka.get_delyanka_full(conn, delyanka_id)
        if d is None:
            raise ValueError(f"Делянка {delyanka_id} не найдена")
        import json as _json
        d = dict(d)
        d["gotovnost_komissiya"] = _json.loads(d.get("gotovnost_komissiya_json") or "[]")
        output_path = task_dir / f"Akt_gotovnosti_{delyanka_id}.docx"
        path = tehkarta_generator.generate_akt_gotovnosti(d, str(output_path))
        doc_id = register_document(conn, "akt_gotovnosti", delyanka_id, path, created_by=created_by)
        webext.set_task_done(conn, task_id, result={"document_ids": [doc_id]})
    except Exception as e:  # noqa: BLE001
        register_document(conn, "akt_gotovnosti", delyanka_id, "", created_by=created_by,
                           status="ошибка", error_text=str(e))
        webext.set_task_error(conn, task_id, str(e))
    finally:
        conn.close()


@router.post("/{delyanka_id}/documents/akt")
def generate_akt(delyanka_id: int, background_tasks: BackgroundTasks,
                  user=Depends(require_permission("documents.generate")), conn=Depends(get_conn)):
    d, _ = delyanka.get_delyanka_full(conn, delyanka_id)
    if d is None:
        raise HTTPException(404, "Делянка не найдена")
    task_id = webext.create_task(conn, "generate_akt")
    background_tasks.add_task(_run_generate_akt, task_id, delyanka_id, user["login"])
    return {"task_id": task_id}


@router.post("/{delyanka_id}/documents/listki")
def generate_listki(delyanka_id: int, background_tasks: BackgroundTasks,
                     user=Depends(require_permission("documents.generate")), conn=Depends(get_conn)):
    d, _ = delyanka.get_delyanka_full(conn, delyanka_id)
    if d is None:
        raise HTTPException(404, "Делянка не найдена")
    task_id = webext.create_task(conn, "generate_listki")
    background_tasks.add_task(_run_generate_listki, task_id, delyanka_id, user["login"])
    return {"task_id": task_id}


@router.post("/{delyanka_id}/documents/tehkarty")
def generate_tehkarty(delyanka_id: int, background_tasks: BackgroundTasks,
                       user=Depends(require_permission("documents.generate")), conn=Depends(get_conn)):
    d, _ = delyanka.get_delyanka_full(conn, delyanka_id)
    if d is None:
        raise HTTPException(404, "Делянка не найдена")
    task_id = webext.create_task(conn, "generate_tehkarty")
    background_tasks.add_task(_run_generate_tehkarty, task_id, delyanka_id, user["login"])
    return {"task_id": task_id}


@router.post("/{delyanka_id}/documents/akt-gotovnosti")
def generate_akt_gotovnosti_endpoint(delyanka_id: int, background_tasks: BackgroundTasks,
                                      user=Depends(require_permission("documents.generate")),
                                      conn=Depends(get_conn)):
    d, _ = delyanka.get_delyanka_full(conn, delyanka_id)
    if d is None:
        raise HTTPException(404, "Делянка не найдена")
    task_id = webext.create_task(conn, "generate_akt_gotovnosti")
    background_tasks.add_task(_run_generate_akt_gotovnosti, task_id, delyanka_id, user["login"])
    return {"task_id": task_id}
