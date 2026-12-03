# -*- coding: utf-8 -*-
"""Роутер "Учёт заготовки / Книга расхода леса" (бывшего desktop-экрана расхода (архив: docs/archive/legacy_desktop/screens/raskhod/), экран
RaskhodScreen) — оборачивает legacy/raskhod_v2.py, объединённый и
верифицированный единый источник истины (см. AUDIT.md, раздел 1: старый
корневой raskhod.py и бывшие screens/raskhod/{balance,egais,export}.py (архив в docs/archive/legacy_desktop/) дублировали
друг друга; raskhod_v2.py — точная построчная выгрузка более полной
архивные desktop-версии, без единого изменения логики, см. докстринг
raskhod_v2.py). Старый корневой raskhod.py оставлен нетронутым — им
по-прежнему пользуется telegram_bot.py."""
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Response, UploadFile
from pydantic import BaseModel

from app import legacy_bridge  # noqa: F401
import config as legacy_config
import delyanka
import raskhod_v2 as legacy_raskhod

from app.database import get_conn, get_connection
from app.doc_tasks import new_task_dir, register_document
from app.paths import UPLOADS_DIR
from app.auth import get_current_user, require_permission
from app import svodka_raskhod
from app import korzina, signaly
import webext

router = APIRouter(prefix="/api/raskhod", tags=["raskhod"])


def _get_item(conn, item_id: int) -> dict:
    row = conn.execute("SELECT * FROM delyanka_item WHERE id=?", (item_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Выдел делянки не найден")
    cols = [d[0] for d in conn.execute("SELECT * FROM delyanka_item WHERE id=?", (item_id,)).description]
    return dict(zip(cols, row))


@router.get("/obzor")
def obzor_delyanok(zakrytye: bool = False, conn=Depends(get_conn), _user=Depends(get_current_user)):
    """Обзор для экрана «Расход», пока делянка не выбрана (шаг 4 разбора
    03.11.2026): все активные (и по галочке — закрытые) делянки с % освоения
    по нарядам и ЕГАИС, остатком, последним нарядом, этапом и «рубит …».
    Тот же расчёт освоения, что карточка «Освоение делянки»."""
    from app import etap, storonnyaya
    statusy = ("активна", "архив") if zakrytye else ("активна",)
    rows = [r for r in delyanka.list_delyanki(conn) if r.get("status") in statusy]
    ids = [r["id"] for r in rows]
    osv = legacy_raskhod.compute_osvoenie_batch(conn, ids)
    et = etap.etapy(conn, rows)
    st = storonnyaya.load(conn, ids)
    poslednij, n_naryadov = {}, {}
    if ids:
        ph = ",".join("?" * len(ids))
        for did, data in conn.execute(
                f"SELECT delyanka_id, data FROM raskhod_naryad WHERE delyanka_id IN ({ph})", ids).fetchall():
            n_naryadov[did] = n_naryadov.get(did, 0) + 1
            dt = _data_naryada(data)
            if dt and (did not in poslednij or dt > poslednij[did]):
                poslednij[did] = dt
    out = []
    for r in rows:
        o = osv.get(r["id"]) or {}
        limit = o.get("limit") or 0
        fakt = o.get("fakt") or 0
        out.append({
            "id": r["id"],
            "nazvanie": r["nazvanie"],
            "status": r["status"],
            "n_items": r["n_items"],
            "storonnyaya": storonnyaya.kratko(st.get(r["id"])),
            "etap": et.get(r["id"]),
            "limit": round(limit, 2),
            "fakt_naryad": round(o.get("fakt_naryad") or 0, 2),
            "fakt_egais": round(o["fakt_egais"], 2) if o.get("fakt_egais") is not None else None,
            "pct_naryad": o.get("pct_naryad"),
            "pct_egais": o.get("pct_egais"),
            "level": o.get("level"),
            "ostatok": round(limit - fakt, 2) if limit else None,
            "poslednij_naryad": poslednij[r["id"]].strftime("%d.%m.%Y") if r["id"] in poslednij else None,
            "n_naryadov": n_naryadov.get(r["id"], 0),
        })
    return out


def _data_naryada(value):
    from datetime import datetime as _dt
    s = str(value or "").strip()[:10]
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d.%m.%y"):
        try:
            return _dt.strptime(s, fmt)
        except ValueError:
            continue
    return None


@router.get("/items/{item_id}/limits")
def get_limits(item_id: int, conn=Depends(get_conn)):
    item = _get_item(conn, item_id)
    return legacy_raskhod.get_limits(item)


@router.get("/items/{item_id}/balance")
def get_balance(item_id: int, conn=Depends(get_conn)):
    item = _get_item(conn, item_id)
    return legacy_raskhod.compute_balance(conn, item, item_id)


@router.get("/items/{item_id}/ploshad")
def get_ploshad_summary(item_id: int, conn=Depends(get_conn)):
    """Площадь делянки / площадь остаток + знаменатель формулы
    автоподсчёта площади наряда (см. raskhod_v2.compute_ploshad_summary).
    Отдельный эндпоинт, а не поле внутри /balance — там ключи верхнего
    уровня это ПОРОДЫ (BalanceTable делает Object.keys(balance)), мешать
    туда служебные поля значило бы аккуратно ловить их как "породу"."""
    item = _get_item(conn, item_id)
    return legacy_raskhod.compute_ploshad_summary(conn, item, item_id)


@router.get("/items/{item_id}/naryady")
def list_naryady(item_id: int, conn=Depends(get_conn)):
    return legacy_raskhod.list_naryady(conn, item_id)


@router.get("/items/{item_id}/egais")
def get_item_egais(item_id: int, conn=Depends(get_conn)):
    """Расход по данным ПОСЛЕДНЕЙ выгрузки ЕГАИС для этого выдела — читает
    egais_snapshot_detail (см. save_egais_snapshot/load_egais_snapshot в
    raskhod_v2.py) и находит запись(-и) по kvartal/vydel тем же "умным"
    поиском, что и телеграм-бот (find_egais_entry_for_item — умеет
    сливать несколько частей составного выдела).

    Отдаёт {imported_at, nazvanie_sklada, porody} , где porody —
    {порода: {сорт_ЕГАИС_или_"дрова": объём}}. ЕГАИС не различает
    крупную/среднюю/мелкую деловую древесину (только "деловая суммой" +
    реальный сорт внутри неё) — это НЕ то же самое, что колонки KR/SR/ML
    у /balance и /naryady, поэтому формат ответа сознательно другой, а
    не подогнан под тот же SORTIMENT_LABELS."""
    item = _get_item(conn, item_id)
    loaded, imported_at = legacy_raskhod.load_egais_snapshot(conn)
    entry = legacy_raskhod.find_egais_entry_for_item(loaded, item)
    resolution = legacy_raskhod.resolve_egais_sklady(conn)
    return {
        "imported_at": imported_at,
        "nazvanie_sklada": (entry or {}).get("nazvanie_sklada") or "",
        "porody": (entry or {}).get("porody") or {},
        # Склады ЕГАИС, которые подходят к этому выделу, но не привязаны
        # однозначно (несколько лесосек в одном выделе) - их объём сейчас
        # не учитывается, нужна привязка в "Разбор ЕГАИС → Склады ЕГАИС".
        "unresolved_sklady": legacy_raskhod.egais_unresolved_sklady_for_item(resolution, item),
    }


@router.get("/items/{item_id}/egais/journal")
def get_item_egais_journal(item_id: int, conn=Depends(get_conn)):
    """Журнал ЕГАИС (сырые строки, накопительно) по этому выделу — в
    отличие от /items/{item_id}/egais (суммы из ПОСЛЕДНЕГО снимка), это
    полная история всех импортированных строк выгрузки за всё время, см.
    raskhod_v2.list_egais_operations_for_item. Для видимого экрана
    "Журнал ЕГАИС"."""
    item = _get_item(conn, item_id)
    return {"rows": legacy_raskhod.list_egais_operations_for_item(conn, item)}


@router.get("/items/{item_id}/egais/balance-check")
def get_item_egais_balance_check(item_id: int, conn=Depends(get_conn)):
    """Сверка "расход не может быть больше прихода" по накопленному
    журналу ЕГАИС для этого выдела (см. raskhod_v2.compute_egais_balance_check).
    None (has_history=False), если по выделу в журнале вообще нет строк -
    это не дефицит, а просто отсутствие загруженных данных."""
    item = _get_item(conn, item_id)
    check = legacy_raskhod.compute_egais_balance_check(conn, item)
    if check is None:
        return {"has_history": False}
    return {"has_history": True, **check}


@router.delete("/items/{item_id}/egais")
def delete_item_egais(item_id: int, user=Depends(require_permission("egais.delete")),
                       conn=Depends(get_conn)):
    """Удаляет данные последней выгрузки ЕГАИС по этому выделу (см.
    legacy_raskhod.delete_egais_snapshot_for_item) - например, если
    выгрузка была загружена ошибочно или устарела для этой делянки.
    Остальных выделов из того же снапшота не касается."""
    item = _get_item(conn, item_id)
    deleted = legacy_raskhod.delete_egais_snapshot_for_item(conn, item)
    if not deleted:
        raise HTTPException(404, "Данных ЕГАИС по этому выделу нет")
    return {"ok": True}


@router.delete("/delyanki/{delyanka_id}/egais")
def delete_delyanka_egais(delyanka_id: int, user=Depends(require_permission("egais.delete")),
                           conn=Depends(get_conn)):
    """Удаляет данные последней выгрузки ЕГАИС сразу по всем выделам
    делянки. Кнопка «Удалить ЕГАИС по делянке» на сайте звала этот адрес,
    а маршрута не было (терялся при переносе) — кнопка отвечала 404.
    Только администратор; перед удалением — автокопия базы."""
    items = legacy_raskhod.get_delyanka_items(conn, delyanka_id)
    if not items:
        raise HTTPException(404, "Делянка не найдена или в ней нет выделов")
    korzina.avtokopiya(conn, "pered_udaleniem_egais")
    touched = legacy_raskhod.delete_egais_snapshot_for_delyanka(conn, items)
    if not touched:
        raise HTTPException(404, "Данных ЕГАИС по выделам этой делянки нет")
    return {"ok": True, "items_affected": len(touched), "items_total": len(items)}


class NaryadIn(BaseModel):
    data: str = ""
    nomer_naryada: str = ""
    ploshad: str = ""
    primechanie: str = ""
    pozitsii: List[Dict[str, Any]] = []


@router.post("/items/{item_id}/naryady")
def create_naryad(item_id: int, body: NaryadIn, user=Depends(require_permission("raskhod.edit")),
                   conn=Depends(get_conn)):
    item = _get_item(conn, item_id)
    naryad_id = legacy_raskhod.create_naryad(
        conn, item["delyanka_id"], item_id, body.data,
        nomer_naryada=body.nomer_naryada, ploshad=body.ploshad,
        primechanie=body.primechanie, pozitsii=body.pozitsii,
    )
    # Кто занёс — для «кто последний правил» и XP квестов за свои наряды.
    webext.touch_updated_by(conn, "raskhod_naryad", naryad_id, user["login"])
    signaly.proverit(conn)
    return {"id": naryad_id}


class NaryadUpdateIn(BaseModel):
    data: Optional[str] = None
    nomer_naryada: Optional[str] = None
    ploshad: Optional[str] = None
    primechanie: Optional[str] = None
    pozitsii: Optional[List[Dict[str, Any]]] = None


@router.patch("/naryady/{naryad_id}")
def update_naryad(naryad_id: int, body: NaryadUpdateIn,
                   user=Depends(require_permission("raskhod.edit")), conn=Depends(get_conn)):
    legacy_raskhod.update_naryad(
        conn, naryad_id, data=body.data, nomer_naryada=body.nomer_naryada,
        ploshad=body.ploshad, primechanie=body.primechanie, pozitsii=body.pozitsii,
    )
    webext.touch_updated_by(conn, "raskhod_naryad", naryad_id, user["login"])
    return {"ok": True}


@router.delete("/naryady/{naryad_id}")
def delete_naryad(naryad_id: int, user=Depends(require_permission("raskhod.edit")),
                   conn=Depends(get_conn)):
    legacy_raskhod.delete_naryad(conn, naryad_id)
    return {"ok": True}


@router.get("/summary")
def get_species_summary(delyanka_id: Optional[int] = None, conn=Depends(get_conn)):
    """Сводка баланса по породам (B.2 доработок): без delyanka_id — по всем
    активным делянкам сразу, с delyanka_id — только по выделам этой
    делянки. Формат ответа — тот же, что у /items/{item_id}/balance
    (см. compute_balance_totals_multi), рендерится тем же BalanceTable."""
    if delyanka_id is not None:
        items = legacy_raskhod.get_delyanka_items(conn, delyanka_id)
    else:
        items = legacy_raskhod.get_active_delyanka_items(conn)
    return legacy_raskhod.compute_balance_totals_multi(conn, items)


@router.get("/remaining")
def get_remaining(kvartal: str, vydel: str, lesoseka: Optional[str] = None, conn=Depends(get_conn)):
    return legacy_raskhod.get_remaining_volumes_for_bot(conn, kvartal, vydel, lesoseka=lesoseka)


# --------------------------------------------------------------------------- #
#   Импорт выгрузки ЕГАИС (.xlsx) — фоновая задача
# --------------------------------------------------------------------------- #
def _run_import_egais(task_id: str, xlsx_path: str):
    conn = get_connection()
    try:
        webext.set_task_running(conn, task_id)
        loaded = legacy_raskhod.parse_egais_reestr(xlsx_path)
        legacy_raskhod.save_egais_snapshot(conn, loaded)
        # Журнал (egais_operation) — копится отдельно от снимка выше и
        # НИКОГДА не перезаписывается: каждая строка выгрузки сохраняется
        # построчно с дедупликацией по естественному ключу (см. докстринг
        # save_egais_operations), поэтому подходит для ежедневных
        # выгрузок-"дельт" по всем кварталам, в отличие от снимка, который
        # рассчитан на выгрузку "с начала" за один раз.
        operations = legacy_raskhod.extract_egais_operations(xlsx_path)
        save_stats = {}
        added = legacy_raskhod.save_egais_operations(conn, operations, stats=save_stats)
        webext.set_task_done(conn, task_id, result={
            "imported": True,
            "journal_rows_total": len(operations),
            "journal_rows_added": added,
            "journal_rows_replaced": save_stats.get("replaced_rows", 0),
        })
        signaly.proverit(conn)  # новый факт ЕГАИС — проверить пороги освоения
    except Exception as e:  # noqa: BLE001
        webext.set_task_error(conn, task_id, str(e))
    finally:
        Path(xlsx_path).unlink(missing_ok=True)
        conn.close()


@router.post("/egais/import")
def import_egais(background_tasks: BackgroundTasks, file: UploadFile = File(...),
                  user=Depends(require_permission("raskhod.edit")), conn=Depends(get_conn)):
    korzina.avtokopiya(conn, "pered_egais")
    dest = UPLOADS_DIR / f"egais_{uuid4().hex}_{file.filename}"
    with open(dest, "wb") as out:
        shutil.copyfileobj(file.file, out)
    task_id = webext.create_task(conn, "import_egais")
    background_tasks.add_task(_run_import_egais, task_id, str(dest))
    return {"task_id": task_id}


class RobotOtchetIn(BaseModel):
    ok: bool
    text: str


@router.post("/egais/robot-otchet")
def egais_robot_otchet(body: RobotOtchetIn, user=Depends(require_permission("raskhod.edit")),
                       conn=Depends(get_conn)):
    """Итог вечерней автовыгрузки ЕГАИС (робот deploy/egais_avto на ПК с
    программой ЕГАИС) — в колокольчик руководителям и офису: и успех
    (сколько строк, сколько новых), и ошибка (на каком шаге споткнулся).
    Сам импорт идёт обычным POST /egais/import, здесь только сообщение."""
    prefiks = "✅ " if body.ok else "❌ "
    nid = webext.notify(conn, "egais_robot", prefiks + body.text.strip())
    return {"id": nid}


# --------------------------------------------------------------------------- #
#   Склады ЕГАИС и остатки на них (11.11.2026) — см. app/egais_sklady.py
# --------------------------------------------------------------------------- #
@router.post("/egais/sklady/import")
def import_egais_sklady(file: UploadFile = File(...), user=Depends(require_permission("raskhod.edit")),
                        conn=Depends(get_conn)):
    """Файл «Склады» или «Наличие продукции на складах» из ЕГАИС (какой
    именно — сервер понимает по шапке). Заливает робот и кнопка на сайте."""
    from app import egais_sklady
    dest = UPLOADS_DIR / f"egais_sklady_{uuid4().hex}.xlsx"
    with open(dest, "wb") as out:
        shutil.copyfileobj(file.file, out)
    try:
        return egais_sklady.importirovat(conn, str(dest))
    except egais_sklady.SkladyError as e:
        raise HTTPException(400, str(e))
    finally:
        dest.unlink(missing_ok=True)


# ВАЖНО: не «/egais/sklady» — этот адрес занят разбором привязки складов
# (list_egais_sklady ниже). Два GET на одном пути → FastAPI берёт первый,
# и «Разбор ЕГАИС» получал чужой ответ и падал (13.11.2026).
@router.get("/egais/ostatki")
def get_egais_sklady(conn=Depends(get_conn), _user=Depends(get_current_user)):
    from app import egais_sklady
    return egais_sklady.obzor(conn)


@router.get("/egais/sklady/{id_sklada}/sostav")
def get_egais_sklad_sostav(id_sklada: int, conn=Depends(get_conn), _user=Depends(get_current_user)):
    from app import egais_sklady
    return {"stroki": egais_sklady.sostav(conn, id_sklada)}


@router.get("/delyanki/{delyanka_id}/osvoenie")
def get_delyanka_osvoenie(delyanka_id: int, conn=Depends(get_conn)):
    """Освоение лимита по ВСЕЙ делянке (все выделы, все породы,
    деловая+дрова): % по наряду и по ЕГАИС, сколько ещё можно заготовить
    до 100% и 110%, уровень предупреждения - тот же расчёт, что и экран
    "Остатки" мобильного приложения (GET /api/bot/remaining?delyanka_id=),
    чтобы веб и телефон показывали одно и то же."""
    return legacy_raskhod.get_remaining_volumes_grouped_for_bot(conn, "", "", delyanka_id=delyanka_id)


@router.get("/delyanki/{delyanka_id}/egais/balance-check")
def get_delyanka_egais_balance_check(delyanka_id: int, conn=Depends(get_conn)):
    """То же, что /items/{item_id}/egais/balance-check, но сразу по ВСЕМ
    выделам делянки — чтобы проблему было видно, даже не открывая по
    очереди каждый выдел (делянка может состоять из нескольких)."""
    items = legacy_raskhod.get_delyanka_items(conn, delyanka_id)
    results = []
    for item in items:
        check = legacy_raskhod.compute_egais_balance_check(conn, item)
        results.append({
            "item_id": item["id"], "kvartal": item.get("kvartal"), "vydel": item.get("vydel"),
            "has_history": check is not None,
            **(check or {}),
        })
    return {"items": results}


@router.get("/egais/journal")
def get_egais_journal(kvartal: Optional[str] = None, vydel: Optional[str] = None,
                       tip_dokumenta: Optional[str] = None, limit: int = 500,
                       user=Depends(require_permission("raskhod.edit")), conn=Depends(get_conn)):
    """Журнал ЕГАИС без привязки к конкретному выделу — общий просмотр/
    поиск по накопленной истории (см. raskhod_v2.list_egais_operations)."""
    return {"rows": legacy_raskhod.list_egais_operations(
        conn, kvartal=kvartal, vydel=vydel, tip_dokumenta=tip_dokumenta, limit=limit,
    )}


# --------------------------------------------------------------------------- #
#   Экспорт "Книги расхода леса" в Excel — фоновая задача
# --------------------------------------------------------------------------- #
def _run_export_excel(task_id: str, item_id: int, created_by: Optional[str]):
    conn = get_connection()
    task_dir = new_task_dir(task_id)
    try:
        webext.set_task_running(conn, task_id)
        item = _get_item(conn, item_id)
        d, _ = delyanka.get_delyanka_full(conn, item["delyanka_id"])
        if d is None:
            raise ValueError(f"Делянка {item['delyanka_id']} не найдена")
        output_path = task_dir / f"Raskhod_{item_id}.xlsx"
        path = legacy_raskhod.export_to_excel(
            conn, d, item, str(output_path), templates_dir=legacy_config.RESOURCE_DIR
        )
        doc_id = register_document(conn, "raskhod_export", item["delyanka_id"], path, created_by=created_by)
        webext.set_task_done(conn, task_id, result={"document_ids": [doc_id]})
    except Exception as e:  # noqa: BLE001
        register_document(conn, "raskhod_export", None, "", created_by=created_by,
                           status="ошибка", error_text=str(e))
        webext.set_task_error(conn, task_id, str(e))
    finally:
        conn.close()


@router.post("/items/{item_id}/export")
def export_item(item_id: int, background_tasks: BackgroundTasks,
                 user=Depends(require_permission("documents.generate")), conn=Depends(get_conn)):
    _get_item(conn, item_id)  # 404 если выдела нет
    task_id = webext.create_task(conn, "export_raskhod")
    background_tasks.add_task(_run_export_excel, task_id, item_id, user["login"])
    return {"task_id": task_id}


# --------------------------------------------------------------------------- #
#   Расход → ЕГАИС: очереди на ручной разбор при импорте (см. комментарии у
#   egais_korrektirovka_review / egais_unmatched_delyanka /
#   egais_fls_prihod_review в legacy/db.py и _save_egais_review_queues в
#   legacy/raskhod_v2.py). Три независимых механизма, каждый закрывается
#   отдельно от остальных.
# --------------------------------------------------------------------------- #
def _now_str() -> str:
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


@router.get("/egais/review/summary")
def egais_review_summary(user=Depends(require_permission("raskhod.edit")), conn=Depends(get_conn)):
    """Счётчики новых (ещё не разобранных) записей в каждой из трёх
    очередей — для бейджей на вкладках экрана."""
    def count(table):
        return conn.execute(f"SELECT COUNT(*) FROM {table} WHERE status='new'").fetchone()[0]
    resolution = legacy_raskhod.resolve_egais_sklady(conn)
    return {
        "korrektirovki_new": count("egais_korrektirovka_review"),
        "unmatched_delyanka_new": count("egais_unmatched_delyanka"),
        "fls_prihod_new": count("egais_fls_prihod_review"),
        "sklady_problem": sum(
            1 for info in resolution.values() if info["how"] in legacy_raskhod.SKLAD_HOWS_PROBLEM
        ),
    }


@router.get("/egais/review/korrektirovki")
def list_korrektirovki_review(status: str = "new", user=Depends(require_permission("raskhod.edit")),
                               conn=Depends(get_conn)):
    rows = conn.execute(
        "SELECT * FROM egais_korrektirovka_review WHERE status=? ORDER BY data_dok DESC, id DESC",
        (status,),
    ).fetchall()
    cols = [d[0] for d in conn.execute("SELECT * FROM egais_korrektirovka_review LIMIT 0").description]
    return [dict(zip(cols, r)) for r in rows]


class ReviewResolveIn(BaseModel):
    status: str  # "resolved" | "ignored"


@router.post("/egais/review/korrektirovki/{row_id}/resolve")
def resolve_korrektirovka(row_id: int, body: ReviewResolveIn,
                           user=Depends(require_permission("raskhod.edit")), conn=Depends(get_conn)):
    if body.status not in ("resolved", "ignored"):
        raise HTTPException(400, "status должен быть 'resolved' или 'ignored'")
    cur = conn.execute(
        "UPDATE egais_korrektirovka_review SET status=?, resolved_by=?, resolved_at=? "
        "WHERE id=? AND status='new'",
        (body.status, user["login"], _now_str(), row_id),
    )
    conn.commit()
    if cur.rowcount == 0:
        raise HTTPException(404, "Запись не найдена или уже разобрана")
    return {"ok": True}


@router.get("/egais/review/unmatched-delyanka")
def list_unmatched_delyanka(status: str = "new", user=Depends(require_permission("raskhod.edit")),
                             conn=Depends(get_conn)):
    rows = conn.execute(
        "SELECT * FROM egais_unmatched_delyanka WHERE status=? ORDER BY last_seen_at DESC, id DESC",
        (status,),
    ).fetchall()
    cols = [d[0] for d in conn.execute("SELECT * FROM egais_unmatched_delyanka LIMIT 0").description]
    return [dict(zip(cols, r)) for r in rows]


class UnmatchedLinkIn(BaseModel):
    delyanka_id: int


@router.post("/egais/review/unmatched-delyanka/{row_id}/link")
def link_unmatched_delyanka(row_id: int, body: UnmatchedLinkIn,
                             user=Depends(require_permission("raskhod.edit")), conn=Depends(get_conn)):
    exists = conn.execute("SELECT 1 FROM delyanka WHERE id=?", (body.delyanka_id,)).fetchone()
    if exists is None:
        raise HTTPException(404, f"Делянка {body.delyanka_id} не найдена")
    cur = conn.execute(
        "UPDATE egais_unmatched_delyanka SET status='linked', linked_delyanka_id=?, "
        "resolved_by=?, resolved_at=? WHERE id=? AND status='new'",
        (body.delyanka_id, user["login"], _now_str(), row_id),
    )
    conn.commit()
    if cur.rowcount == 0:
        raise HTTPException(404, "Запись не найдена или уже разобрана")
    return {"ok": True}


@router.post("/egais/review/unmatched-delyanka/{row_id}/ignore")
def ignore_unmatched_delyanka(row_id: int, user=Depends(require_permission("raskhod.edit")),
                               conn=Depends(get_conn)):
    cur = conn.execute(
        "UPDATE egais_unmatched_delyanka SET status='ignored', resolved_by=?, resolved_at=? "
        "WHERE id=? AND status='new'",
        (user["login"], _now_str(), row_id),
    )
    conn.commit()
    if cur.rowcount == 0:
        raise HTTPException(404, "Запись не найдена или уже разобрана")
    return {"ok": True}


@router.get("/egais/review/fls-prihod")
def list_fls_prihod_review(status: str = "new", user=Depends(require_permission("raskhod.edit")),
                            conn=Depends(get_conn)):
    rows = conn.execute(
        "SELECT * FROM egais_fls_prihod_review WHERE status=? ORDER BY data_dok DESC, id DESC",
        (status,),
    ).fetchall()
    cols = [d[0] for d in conn.execute("SELECT * FROM egais_fls_prihod_review LIMIT 0").description]
    return [dict(zip(cols, r)) for r in rows]


class FlsPrihodResolveIn(BaseModel):
    status: str  # "schitat_otdelno" | "privyazan_k_pls" | "ignored"


@router.post("/egais/review/fls-prihod/{row_id}/resolve")
def resolve_fls_prihod(row_id: int, body: FlsPrihodResolveIn,
                        user=Depends(require_permission("raskhod.edit")), conn=Depends(get_conn)):
    if body.status not in ("schitat_otdelno", "privyazan_k_pls", "ignored"):
        raise HTTPException(400, "status должен быть 'schitat_otdelno', 'privyazan_k_pls' или 'ignored'")

    row = conn.execute(
        "SELECT kvartal, vydel, poroda, sortiment, obyom, sklad FROM egais_fls_prihod_review "
        "WHERE id=? AND status='new'",
        (row_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(404, "Запись не найдена или уже разобрана")
    kvartal, vydel, poroda, sortiment, obyom, sklad = row

    if body.status == "schitat_otdelno":
        # Лесничий подтвердил: это ОТДЕЛЬНАЯ заготовка (не часть уже
        # посчитанной цепочки ФЛС→ПЛС) - добавляем объём через
        # add_fls_prihod_to_egais_snapshot(), которая пишет СРАЗУ в ОБА
        # снимка ЕГАИС: плоский egais_snapshot (для обратной совместимости)
        # И структурный egais_snapshot_detail, который реально читает
        # баланс "Учёт заготовки" (compute_balance_batch) и бот
        # (get_remaining_volumes_for_bot) - см. докстринг
        # raskhod_v2.add_fls_prihod_to_egais_snapshot. Раньше этот
        # обработчик писал только в egais_snapshot и объём "считать
        # отдельно" физически попадал в БД, но нигде в балансе не
        # появлялся - особенно заметно, если в выгрузке ЕГАИС вообще нет
        # обычных приходов на ПЛС и весь факт делянки только из ФЛС.
        # review_row_id=row_id сразу помечает строку applied_to_snapshot_detail=1,
        # чтобы разовый backfill в db.py:migrate_schema() не пытался
        # применить её ещё раз при следующем старте.
        legacy_raskhod.add_fls_prihod_to_egais_snapshot(
            conn, kvartal, vydel, poroda, sortiment, obyom, sklad, review_row_id=row_id,
        )
    # "privyazan_k_pls" и "ignored" не трогают egais_snapshot - объём либо
    # уже учтён соответствующим приходом на ПЛС, либо сознательно пропущен.

    conn.execute(
        "UPDATE egais_fls_prihod_review SET status=?, resolved_by=?, resolved_at=? WHERE id=?",
        (body.status, user["login"], _now_str(), row_id),
    )
    conn.commit()
    return {"ok": True}


# --------------------------------------------------------------------------- #
#   Склады ЕГАИС -> выделы делянок (см. raskhod_v2.resolve_egais_sklady):
#   один склад = одна лесосека. Автоматически, а где несколько лесосек в
#   одном квартале/выделе не различить - разовая ручная привязка.
# --------------------------------------------------------------------------- #
@router.get("/egais/sklady")
def list_egais_sklady(scope: str = "problems", user=Depends(require_permission("raskhod.edit")),
                       conn=Depends(get_conn)):
    """scope=problems - только склады, требующие привязки (несколько
    подходящих выделов / номер лесосеки не совпал / нет подходящего
    выдела); scope=all - все склады журнала с тем, куда они отнесены."""
    resolution = legacy_raskhod.resolve_egais_sklady(conn)
    items = legacy_raskhod._load_items_for_sklad_match(conn)
    labels = {it["id"]: legacy_raskhod.egais_item_label(it) for it in items}

    prihod = {}
    for sklad, kvartal, vydel, obyom in conn.execute(
        "SELECT sklad, kvartal, vydel, SUM(obyom) FROM egais_operation "
        "WHERE tip_dokumenta='Приход' GROUP BY sklad, kvartal, vydel"
    ).fetchall():
        key = legacy_raskhod.egais_sklad_key(sklad, kvartal, vydel)
        prihod[key] = prihod.get(key, 0.0) + (obyom or 0.0)

    order = {h: i for i, h in enumerate(legacy_raskhod.SKLAD_HOWS_PROBLEM)}
    rows = []
    for key, info in resolution.items():
        if scope != "all" and info["how"] not in legacy_raskhod.SKLAD_HOWS_PROBLEM:
            continue
        rows.append({
            "sklad": key,
            "kvartal": ", ".join(sorted(info["kvartaly"], key=lambda x: (len(x), x))),
            "vydel": "; ".join(sorted(info["vydely"])),
            "lesnichestvo": ", ".join(sorted(info["lesnichestva"])),
            "lesoseka": info["parsed"]["lesoseka"],
            "rows": info["rows"],
            "prihod_obyom": round(prihod.get(key, 0.0), 3),
            "how": info["how"],
            "item_id": info["item_id"],
            "item_label": labels.get(info["item_id"]) if info["item_id"] else None,
            "candidates": [{"item_id": c, "label": labels.get(c, str(c))} for c in info["candidates"]],
        })
    rows.sort(key=lambda r: (order.get(r["how"], 99), r["kvartal"].zfill(6), r["sklad"]))
    return {
        "sklady": rows,
        "items": [
            {"item_id": it["id"], "kvartal": legacy_raskhod._egais_clean_number(it.get("kvartal")),
             "label": labels[it["id"]]}
            for it in sorted(items, key=lambda it: (str(it.get("kvartal") or "").zfill(6), str(it.get("vydel") or "")))
        ],
    }


class SkladLinkIn(BaseModel):
    sklad: str
    item_id: Optional[int] = None


@router.post("/egais/sklady/link")
def link_egais_sklad(body: SkladLinkIn, user=Depends(require_permission("raskhod.edit")),
                      conn=Depends(get_conn)):
    """Разовая привязка склада ЕГАИС к выделу делянки - весь приход/расход
    этого склада (и в прошлых, и в будущих выгрузках) относится к нему."""
    if body.item_id is None or conn.execute(
        "SELECT 1 FROM delyanka_item WHERE id=?", (body.item_id,)
    ).fetchone() is None:
        raise HTTPException(404, "Выдел делянки не найден")
    conn.execute(
        "INSERT INTO egais_sklad_link (sklad, delyanka_item_id, status, linked_by, linked_at) "
        "VALUES (?, ?, 'linked', ?, ?) ON CONFLICT(sklad) DO UPDATE SET "
        "delyanka_item_id=excluded.delyanka_item_id, status='linked', "
        "linked_by=excluded.linked_by, linked_at=excluded.linked_at",
        (body.sklad, body.item_id, user["login"], _now_str()),
    )
    conn.commit()
    return {"ok": True}


@router.post("/egais/sklady/ignore")
def ignore_egais_sklad(body: SkladLinkIn, user=Depends(require_permission("raskhod.edit")),
                        conn=Depends(get_conn)):
    """Склад не относится ни к одной делянке приложения (например, чужое
    лесничество) - больше не показывать как требующий привязки."""
    conn.execute(
        "INSERT INTO egais_sklad_link (sklad, delyanka_item_id, status, linked_by, linked_at) "
        "VALUES (?, NULL, 'ignored', ?, ?) ON CONFLICT(sklad) DO UPDATE SET "
        "delyanka_item_id=NULL, status='ignored', "
        "linked_by=excluded.linked_by, linked_at=excluded.linked_at",
        (body.sklad, user["login"], _now_str()),
    )
    conn.commit()
    return {"ok": True}


@router.post("/egais/sklady/reset")
def reset_egais_sklad(body: SkladLinkIn, user=Depends(require_permission("raskhod.edit")),
                       conn=Depends(get_conn)):
    """Снять ручную привязку/игнорирование - склад снова сопоставляется
    автоматически."""
    conn.execute("DELETE FROM egais_sklad_link WHERE sklad=?", (body.sklad,))
    conn.commit()
    return {"ok": True}


# --------------------------------------------------------------------------- #
#   Сводки: расход/приход по ЕГАИС и приход по нарядам (30.09.2026) —
#   см. app/svodka_raskhod.py. Итоги по деловой, дровам и общий итог
#   считает клиент по полю "group" каждой строки.
# --------------------------------------------------------------------------- #
@router.get("/svodka/egais")
def svodka_egais(napravlenie: str = "raskhod", date_from: Optional[str] = None,
                 date_to: Optional[str] = None, bez_povtornogo_prihoda: bool = True,
                 user=Depends(get_current_user), conn=Depends(get_conn)):
    if napravlenie not in ("raskhod", "prihod"):
        raise HTTPException(400, "napravlenie: raskhod или prihod")
    return svodka_raskhod.egais_svodka(
        conn, napravlenie=napravlenie, date_from=date_from or None, date_to=date_to or None,
        bez_povtornogo_prihoda=bez_povtornogo_prihoda,
    )


@router.get("/svodka/naryady")
def svodka_naryady(date_from: Optional[str] = None, date_to: Optional[str] = None,
                   user=Depends(get_current_user), conn=Depends(get_conn)):
    return svodka_raskhod.naryady_svodka(conn, date_from=date_from or None, date_to=date_to or None)


class SvodkaExcelIn(BaseModel):
    title: str
    subtitle: str = ""
    columns: List[Dict[str, Any]]
    sections: List[Dict[str, Any]]


@router.post("/svodka/excel")
def svodka_excel(body: SvodkaExcelIn, user=Depends(get_current_user)):
    data = svodka_raskhod.svodka_to_xlsx(body.title, body.subtitle, body.columns, body.sections)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=svodka.xlsx"},
    )
