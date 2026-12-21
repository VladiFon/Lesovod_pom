# -*- coding: utf-8 -*-
"""
Точка входа backend-слоя "Цифровой помощник лесовода".

Это НОВЫЙ, параллельный слой — main.py и screens/ десктоп-приложения не
менялись и продолжают работать как раньше. Запуск (из папки /backend):

    uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

Документация (автогенерация OpenAPI): http://localhost:8000/docs
"""
import threading

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import legacy_bridge  # noqa: F401 — обязателен до import secrets_store
import secrets_store
import config as legacy_config

from app import signaly
from app.database import get_connection, init_db
from app.routers import chelovek as chelovek_router
from app.routers import zhurnal as zhurnal_rabot_router
from app.routers import poisk as poisk_router
from app.routers import skhema as skhema_router
from app.routers import kniga_lvlr as kniga_lvlr_router
from app.routers import lk_proekty as lk_proekty_router
from app.routers import putevye as putevye_router
from app.routers import dorogi as dorogi_router
from app.routers import karta as karta_router
from app.routers import (
    ai_log,
    archive,
    attendance,
    auth as auth_router,
    bot as bot_router,
    brigady,
    calendar as calendar_router,
    dashboard,
    delyanki,
    documents,
    inspection,
    korzina as korzina_router,
    kvesty,
    tabel_igra,
    uhody_igra,
    front_rabot,
    vyvozka_igra,
    shtab,
    reyting,
    gazeta,
    put_delyanki,
    geroi,
    chellendzhi,
    smena,
    tehnika,
    hvorost,
    igra_bot,
    lesokultury,
    map as map_router,
    notes,
    notifications,
    otsrochka,
    otchety,
    proby,
    raskhod,
    settings as settings_router,
    tabel,
    taxation,
    tasks,
    tekushchie_izmeneniya,
    trelevka,
    uhody,
    work_plan,
    zhdet,
    lk_proekty,
    automation_router,
)

app = FastAPI(
    title="Цифровой помощник лесовода — API",
    description="Backend-слой поверх существующей бизнес-логики "
                 "(delyanka.py, db.py, генераторы документов, парсеры, forest_map.py). "
                 "Автогенерируемая схема доступна на /docs и /openapi.json.",
    version="0.1.0",
)

# На время разработки фронтенда открыто для всех источников — сузьте
# allow_origins до реального домена фронтенда перед продакшн-деплоем.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    init_db()
    secrets_store.apply_saved_secrets_to_env()
    # Прогрев кэша слоёв Живой карты (см. forest_map.warm_layer_cache) —
    # в фоновом потоке, чтобы не задерживать старт сервера чтением/
    # упрощением 55 МБ map_vydela.geojson. Импорт forest_map — здесь, а
    # не в начале файла, чтобы отсутствие geopandas на сервере (для
    # backend'ов без Живой карты) не мешало остальному приложению
    # стартовать вообще.
    def _warm_map_cache():
        try:
            import forest_map
            forest_map.warm_layer_cache(legacy_config.DB_PATH)
        except Exception:  # noqa: BLE001 — прогрев необязателен
            pass

    threading.Thread(target=_warm_map_cache, daemon=True).start()
    # Оповещения: освоение 90/100/110 % и сроки (app/signaly.py).
    signaly.zapustit_fon(get_connection)
    # Автоматические боты по расписанию (app/bot_scheduler_fon.py).
    try:
        from app import bot_scheduler_fon
        bot_scheduler_fon.zapustit_fon(get_connection)
    except Exception:  # noqa: BLE001 — боты не обязательны для старта API
        import logging
        logging.getLogger(__name__).exception("Не удалось запустить планировщик ботов")


@app.get("/api/health")
def health():
    return {"status": "ok"}


app.include_router(auth_router.router)
app.include_router(bot_router.router)
app.include_router(brigady.router)
app.include_router(ai_log.router)
app.include_router(archive.router)
app.include_router(calendar_router.router)
app.include_router(dashboard.router)
app.include_router(delyanki.router)
app.include_router(taxation.router)
app.include_router(lesokultury.router)
app.include_router(raskhod.router)
app.include_router(inspection.router)
app.include_router(map_router.router)
app.include_router(documents.router)
app.include_router(settings_router.router)
app.include_router(tasks.router)
app.include_router(tekushchie_izmeneniya.router)
app.include_router(uhody.router)
app.include_router(work_plan.router)
app.include_router(tabel.router)
app.include_router(attendance.router)
app.include_router(notes.router)
app.include_router(notifications.router)
app.include_router(trelevka.router)
app.include_router(korzina_router.router)
app.include_router(proby.router)
app.include_router(zhdet.router)
from app import requests_xlsx  # регистрирует маршруты заявлений до подключения роутера
app.include_router(otsrochka.router)
app.include_router(otchety.router)
app.include_router(kvesty.router)
app.include_router(tabel_igra.router)
app.include_router(uhody_igra.router)
app.include_router(front_rabot.router)
app.include_router(vyvozka_igra.router)
app.include_router(shtab.router)
app.include_router(reyting.router)
app.include_router(gazeta.router)
app.include_router(put_delyanki.router)
app.include_router(geroi.router)
app.include_router(chellendzhi.router)
app.include_router(smena.router)
app.include_router(smena.web_router)
app.include_router(tehnika.router)
app.include_router(hvorost.router)
app.include_router(igra_bot.router)
app.include_router(chelovek_router.router)
app.include_router(zhurnal_rabot_router.router)
app.include_router(poisk_router.router)
app.include_router(skhema_router.router)
app.include_router(kniga_lvlr_router.router)
app.include_router(lk_proekty_router.router)
app.include_router(putevye_router.router)
app.include_router(dorogi_router.router)
app.include_router(karta_router.router)
app.include_router(automation_router.router)
