# -*- coding: utf-8 -*-
"""
Фоновый планировщик ботов — bot_scheduler_fon.py

Запускает боты по расписанию в фоновом потоке.
Написан в стиле signaly.py (используемый паттерн в Lesovod_pom).

Запуск в main.py:
    from app import bot_scheduler_fon
    
    @app.on_event("startup")
    def on_startup():
        # ... остальной startup код ...
        bot_scheduler_fon.zapustit_fon(get_connection)

Расписания:
    - SyncGISBot     — каждый час (синхронизация QGIS)
    - GenerateReport — каждый день в 7:00 UTC (пн-пт)
    - ImportExcel    — каждый день в 8:00 UTC (пн-пт)
"""

import threading
import time
import logging
from datetime import timezone
from typing import Callable, Optional

from app.bots.base_bot import _now
from app.bots.scheduler import BotRegistry, TaskDatabase, BotExecutor

logger = logging.getLogger(__name__)

# Интервал главного цикла (проверяем расписание каждые 60 секунд)
TICK_SEC = 60

# Расписания ботов
# Формат: (bot_name, params, час_UTC, минута_UTC, дни_недели)
# час_UTC = None → запускать каждый час
# дни_недели = None → каждый день; или множество {0,1,2,3,4} = пн-пт
SCHEDULES = [
    {
        "id": "sync-gis-hourly",
        "bot_name": "SyncGIS",
        "params": {
            "qgis_server_url": "https://lesovodapipom.store",
            "qgis_layer_name": "delyanki",
            "sync_direction": "both",
        },
        "hour": None,    # каждый час
        "minute": 0,
        "weekdays": None,  # каждый день
    },
    {
        "id": "report-daily",
        "bot_name": "GenerateReport",
        "params": {
            "report_type": "daily_summary",
            "format": "pdf",
            "output_path": "/tmp/reports",
        },
        "hour": 7,
        "minute": 0,
        "weekdays": {0, 1, 2, 3, 4},  # пн-пт
    },
    {
        "id": "import-excel-daily",
        "bot_name": "ImportExcel",
        "params": {
            "file_path": "/uploads/lesovod_export.xlsx",
            "sheet_name": "Делянки",
        },
        "hour": 8,
        "minute": 0,
        "weekdays": {0, 1, 2, 3, 4},  # пн-пт
    },
]


def _should_run(schedule: dict, now) -> bool:
    """
    Проверяет, нужно ли запускать бота сейчас.

    Запускаем если:
    - Текущая минута совпадает с расписанием
    - Текущий час совпадает (или hour=None → каждый час)
    - Текущий день недели в разрешённых (или weekdays=None → каждый день)
    """
    if now.minute != schedule["minute"]:
        return False

    if schedule["hour"] is not None and now.hour != schedule["hour"]:
        return False

    if schedule["weekdays"] is not None and now.weekday() not in schedule["weekdays"]:
        return False

    return True


def _run_bot(executor: BotExecutor, schedule: dict):
    """Запускает одного бота и логирует результат."""
    bot_name = schedule["bot_name"]
    sched_id = schedule["id"]
    try:
        logger.info(f"[{sched_id}] Starting bot: {bot_name}")
        task = executor.execute(bot_name, schedule["params"])
        logger.info(
            f"[{sched_id}] Bot {bot_name} done: status={task.status.value}"
        )
    except Exception as exc:
        logger.error(f"[{sched_id}] Bot {bot_name} error: {exc}", exc_info=True)


def zapustit_fon(get_connection: Optional[Callable] = None):
    """
    Запускает фоновый планировщик в daemon-потоке.

    Args:
        get_connection: Опционально — SQLite get_connection из database.py.
                        Если передан, TaskDatabase будет использовать его
                        вместо in-memory хранилища.

    Пример в main.py:
        from app import bot_scheduler_fon
        from app.database import get_connection

        @app.on_event("startup")
        def on_startup():
            bot_scheduler_fon.zapustit_fon(get_connection)
    """
    registry = BotRegistry()
    task_db = TaskDatabase()
    executor = BotExecutor(registry, task_db)

    # Флаг — какие расписания уже сработали в этой минуте
    # (чтобы не запускать дважды за одну минуту)
    fired_this_minute: set = set()
    last_minute = -1

    def loop():
        nonlocal last_minute, fired_this_minute

        # Небольшая задержка при старте (как в signaly.py)
        time.sleep(10)
        logger.info("Bot scheduler started")

        while True:
            try:
                now = _now()

                # Новая минута — сбрасываем флаги
                if now.minute != last_minute:
                    fired_this_minute = set()
                    last_minute = now.minute

                for schedule in SCHEDULES:
                    sched_id = schedule["id"]

                    # Уже сработало в этой минуте
                    if sched_id in fired_this_minute:
                        continue

                    # Бот не зарегистрирован — пропускаем
                    if not registry.get(schedule["bot_name"]):
                        continue

                    if _should_run(schedule, now):
                        fired_this_minute.add(sched_id)
                        # Запускаем в отдельном потоке, чтобы не блокировать цикл
                        t = threading.Thread(
                            target=_run_bot,
                            args=(executor, schedule),
                            daemon=True,
                            name=f"bot-{sched_id}",
                        )
                        t.start()

            except Exception as exc:
                logger.error(f"Scheduler loop error: {exc}", exc_info=True)

            time.sleep(TICK_SEC)

    threading.Thread(target=loop, daemon=True, name="bot_scheduler").start()
    logger.info("Bot scheduler thread launched")
