# -*- coding: utf-8 -*-
"""Роутер "Таксация" (screens/taxation/) — оборачивает db.build_db/
db.get_vydel_card, без изменения их внутренней логики.

Версии таксации (03.12.2026): у таксации может быть несколько версий
(«старая» / «новая», свои названия). Активная версия одна на всю базу —
её видят все экраны (поиск выдела, делянки, отчёты, книги). Загрузка новой
версии не трогает старую: у каждой версии своё поддерево
лесничество → квартал → выдел → состав (см. db.py, блок «Версии таксации»).
"""
import os
import shutil
from typing import List, Optional
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel

from app import legacy_bridge  # noqa: F401
import config as legacy_config
import db as legacy_db

from app.auth import require_permission
from app import korzina
from app.database import get_conn
from app.paths import UPLOADS_DIR
import webext

router = APIRouter(prefix="/api/taxation", tags=["taxation"])


def _version_vydel_count(conn, version_id: int) -> int:
    try:
        return int(
            conn.execute(
                "SELECT COUNT(*) FROM vydel v JOIN kvartal k ON k.id=v.kvartal_id "
                "JOIN lesnichestvo l ON l.id=k.lesnichestvo_id WHERE l.version_id=?",
                (int(version_id),),
            ).fetchone()[0]
        )
    except Exception:  # noqa: BLE001 — таблиц таксации ещё нет
        return 0


def _run_build_db(task_id: str, docx_paths: List[str], reset: bool,
                  version_id: Optional[int] = None,
                  activate_after: bool = False):
    import sqlite3
    conn = sqlite3.connect(legacy_config.DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        webext.set_task_running(conn, task_id)
    finally:
        conn.close()

    try:
        # build_db открывает СВОЁ собственное соединение на db_path и не
        # закрывает его сама (см. db.py: возвращает conn для интерактивного
        # использования в __main__) — закрываем сами после использования.
        result_conn = legacy_db.build_db(
            docx_paths, db_path=legacy_config.DB_PATH, reset=reset, version_id=version_id
        )
        result_conn.close()
        if activate_after and version_id is not None:
            status_conn = sqlite3.connect(legacy_config.DB_PATH)
            try:
                legacy_db.set_active_taxation_version(status_conn, version_id)
            finally:
                status_conn.close()
        status_conn = sqlite3.connect(legacy_config.DB_PATH)
        try:
            webext.set_task_done(
                status_conn, task_id,
                result={"docx_files": [p for p in docx_paths], "version_id": version_id},
            )
        finally:
            status_conn.close()
    except Exception as e:  # noqa: BLE001
        status_conn = sqlite3.connect(legacy_config.DB_PATH)
        try:
            webext.set_task_error(status_conn, task_id, str(e))
        finally:
            status_conn.close()
    finally:
        for p in docx_paths:
            if os.path.exists(p):
                os.remove(p)


@router.post("/build")
def build_taxation_db(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
    reset: bool = False,
    version_id: Optional[int] = None,
    version_name: Optional[str] = None,
    activate_after: bool = False,
    conn=Depends(get_conn), _user=Depends(require_permission("taxation.edit")),
):
    """Загружает одно или несколько таксационных описаний (.docx) в выбранную
    версию таксации и перестраивает её справочник lesnichestvo/kvartal/vydel/
    sostav в фоне (может быть долгим на больших выгрузках).

    version_name — «Загрузить новую таксацию»: создаёт версию с таким
    названием (или берёт существующую) и пишет туда, НЕ трогая остальные
    версии. activate_after=True сразу переключает на неё весь сайт.

    reset=True (стереть прежнюю таксацию ЭТОЙ версии) — только администратор
    и по умолчанию выключено (01.10.2026: галочка «Заменить справочник»
    стояла включённой и была видна всем). Перед загрузкой — автокопия базы."""
    target_version = version_id
    created_new = False
    if version_name and version_name.strip():
        target_version = legacy_db.create_taxation_version(conn, version_name)
        created_new = True
    if target_version is None:
        target_version = legacy_db.get_active_taxation_version(conn)
    else:
        target_version = int(target_version)
        if conn.execute(
            "SELECT id FROM taxation_version WHERE id=?", (target_version,)
        ).fetchone() is None:
            raise HTTPException(404, "Версия таксации не найдена")

    # Новая/пустая версия — стирать нечего, разрешение «заменить справочник»
    # не требуется. Для версии с данными всё как раньше: только администратор.
    if reset or created_new:
        empty = _version_vydel_count(conn, target_version) == 0
        if not empty and not webext.has_permission(_user, "taxation.replace"):
            raise HTTPException(403, "Заменить весь справочник таксации может только администратор")
        reset = True

    korzina.avtokopiya(conn, "pered_taksaciey")
    saved_paths = []
    for f in files:
        dest = UPLOADS_DIR / f"taksatsia_{uuid4().hex}_{f.filename}"
        with open(dest, "wb") as out:
            shutil.copyfileobj(f.file, out)
        saved_paths.append(str(dest))

    task_id = webext.create_task(conn, "build_taxation_db")
    background_tasks.add_task(
        _run_build_db, task_id, saved_paths, reset, target_version,
        bool(activate_after),
    )
    return {"task_id": task_id, "version_id": target_version}


# --------------------------------------------------------------------------- #
#   Версии таксации
# --------------------------------------------------------------------------- #
class VersionIn(BaseModel):
    nazvanie: str


class VersionRenameIn(BaseModel):
    nazvanie: str


@router.get("/versions")
def list_versions(conn=Depends(get_conn)):
    """Все версии таксации + какая активна (её данные видит весь сайт)."""
    return {
        "versions": legacy_db.list_taxation_versions(conn),
        "active_id": legacy_db.get_active_taxation_version(conn),
    }


@router.post("/versions")
def create_version(body: VersionIn, conn=Depends(get_conn),
                   _user=Depends(require_permission("taxation.edit"))):
    try:
        vid = legacy_db.create_taxation_version(conn, body.nazvanie)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"id": vid, "versions": legacy_db.list_taxation_versions(conn),
            "active_id": legacy_db.get_active_taxation_version(conn)}


@router.post("/versions/{version_id}/activate")
def activate_version(version_id: int, conn=Depends(get_conn),
                     _user=Depends(require_permission("taxation.edit"))):
    try:
        legacy_db.set_active_taxation_version(conn, version_id)
    except ValueError as e:
        raise HTTPException(404, str(e))
    return {"ok": True, "active_id": legacy_db.get_active_taxation_version(conn)}


@router.post("/versions/{version_id}/rename")
def rename_version(version_id: int, body: VersionRenameIn, conn=Depends(get_conn),
                   _user=Depends(require_permission("taxation.edit"))):
    try:
        legacy_db.rename_taxation_version(conn, version_id, body.nazvanie)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"ok": True, "versions": legacy_db.list_taxation_versions(conn),
            "active_id": legacy_db.get_active_taxation_version(conn)}


@router.delete("/versions/{version_id}")
def delete_version(version_id: int, conn=Depends(get_conn),
                   _user=Depends(require_permission("taxation.edit"))):
    try:
        legacy_db.delete_taxation_version(conn, version_id)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"ok": True, "versions": legacy_db.list_taxation_versions(conn),
            "active_id": legacy_db.get_active_taxation_version(conn)}


# --------------------------------------------------------------------------- #
#   Данные таксации
# --------------------------------------------------------------------------- #
@router.get("/lesnichestva")
def list_lesnichestva(version: Optional[int] = None, conn=Depends(get_conn)):
    """Список лесничеств выбранной версии таксации (по умолчанию — активной),
    ORDER BY name — тот же запрос, что был в load_lesnichestva()
    (screens/taxation/screen_data.py, раньше жил прямо в экране, отдельного
    backend-эндпоинта под него не было)."""
    try:
        vid = int(version) if version is not None else legacy_db.get_active_taxation_version(conn)
        rows = conn.execute(
            "SELECT name FROM lesnichestvo WHERE version_id=? ORDER BY name", (vid,)
        ).fetchall()
    except Exception:  # noqa: BLE001 — таблицы ещё нет, пока не загружена таксация
        return []
    return [r[0] for r in rows if r and r[0]]


@router.get("/vydel")
def get_vydel(kvartal: str, vydel: str, lesnichestvo: Optional[str] = None,
              version: Optional[int] = None, conn=Depends(get_conn)):
    card = legacy_db.get_vydel_card(
        conn, kvartal, vydel, lesnichestvo_name=lesnichestvo,
        version_id=(int(version) if version is not None else None),
    )
    if card is None:
        raise HTTPException(404, "Выдел не найден в таксации")
    return card


@router.get("/vydel-history")
def get_vydel_history(kvartal: str, vydel: str, lesnichestvo: Optional[str] = None,
                      conn=Depends(get_conn)):
    """Что было на выделе (делянки, лесные культуры и мероприятия,
    выполненные работы) — для карточки Таксации. Та же история, что в
    приложении (map_features.vydel_history), но лесничество — по названию,
    как его выбирают на этом экране."""
    from app import map_features

    num = legacy_config.LCH_MAP.get(lesnichestvo) if lesnichestvo else None
    return map_features.vydel_history(conn, str(num) if num is not None else None, kvartal, vydel)
