# Архитектура «Цифрового помощника лесовода»

Lesovod_pom объединяет веб-интерфейс и сервер с общей SQLite. Android и QGIS разрабатываются отдельно и обмениваются данными через [HTTP API](API_CONTRACT.md).

## Путь запроса

1. В офисе пользователь работает в React. [App.jsx](frontend/src/App.jsx) собирает экраны и вкладки. [Клиент API](frontend/src/api/client.js) отправляет относительные запросы к `/api`.
2. В разработке [Vite](frontend/vite.config.js) на порту 5173 проксирует API на порт 8000. В схеме для Windows [Caddy](deploy/Caddyfile) отдаёт `frontend/dist` и передаёт запросы API в Uvicorn. NSSM управляет службой.
3. [FastAPI](backend/app/main.py) подключает [маршрутизаторы](backend/app/routers). Обработчики используют модели Pydantic, зависимости [авторизации](backend/app/auth.py) и соединения с БД.
4. Предметная логика распределена между [app](backend/app) и [legacy](backend/legacy). Модуль [legacy_bridge](backend/app/legacy_bridge.py) обеспечивает импорт существующих генераторов, парсеров, картографии и доступа к БД.

## Данные и запуск

[Конфигурация](backend/legacy/config.py) задаёт пути через LESOVOD_DB_PATH, LESOVOD_APP_DIR и LESOVOD_RESOURCE_DIR. [Файловое хранилище](backend/app/paths.py) использует LESOVOD_STORAGE_DIR для документов, загрузок и кеша предпросмотра.

[database.py](backend/app/database.py) включает внешние ключи, WAL и ожидание блокировки до 5000 мс. Зависимость get_conn закрывает соединение после запроса. При старте init_db вызывает migrate_schema из [db.py](backend/legacy/db.py), инициализацию [webext](backend/legacy/webext.py) и процедуры отдельных модулей. При изменении схемы проверяй и чистую базу, и повторный запуск на тестовой копии старой схемы.

Сервер также загружает сохранённые настройки, прогревает кеш карты, запускает оповещения и планировщик. Перед тестовым запуском изолируй данные и внешние действия. Ответ health подтверждает доступность обработчика. Состояние карты, БД и фоновых задач проверяй отдельно.

## Где искать реализацию

| Задача | Точки входа |
|---|---|
| Делянки и таксация | [Делянки](backend/app/routers/delyanki.py), [таксация](backend/app/routers/taxation.py) |
| Карта | [Слои и bbox](backend/app/routers/map.py), [пометки](backend/app/routers/karta.py), [обработка геоданных](backend/legacy/forest_map.py) |
| Документы | [Регистрация файлов](backend/app/doc_tasks.py), [выдача и архив](backend/app/routers/documents.py), [книга ЛВ и ЛР](backend/app/kniga_lvlr_docx.py) |
| Полевые работы | [Мобильные операции](backend/app/routers/bot.py), [план работ](backend/app/routers/work_plan.py) |
| Сборка | [Зависимости Python](backend/requirements.txt), [команды npm](frontend/package.json), [точные версии npm](frontend/package-lock.json) |
| Эксплуатация | [Развёртывание](deploy/README.md), [резервирование](deploy/backup_lesovod.bat), [отдельная автоматизация ЕГАИС для Windows](deploy/egais_avto/README.txt) |

При восстановлении сверяй ссылки в SQLite с файлами хранилища. Конфигурация с секретами резервируется отдельно. Текущее состояние проверок см. в [статусе](PROJECT_STATUS.md).

## Связанные приложения

В [Android](https://github.com/VladiFon/LesovodMobile/tree/v0.21.1) модули app и kubaturnik собираются отдельно. Сохранены [README из открытого PR №48](https://github.com/VladiFon/LesovodMobile/blob/9448e52d1c311248c5c04ac250b0d7067cab7777/README.md) и его исходная ревизия в реестре. Не считать этот PR объединённым.

Карты ведутся в [QGIS 0.19.0](https://github.com/VladiFon/Qgisconnectlesovodmodul/blob/7076c16982c016c26f41b863cabdbc7d457d5596/lesovod_bridge/RUKOVODSTVO.md). Сохранить [раннее описание из PR №14](https://github.com/VladiFon/Qgisconnectlesovodmodul/blob/05e1bed98aceb7db7108c4151041bbb23cb7f846/lesovod_bridge/README.md) для сравнения. Официальная база ГИСлесхоз служит источником только для чтения. Загруженные в Lesovod_pom контуры хранятся отдельно в SQLite.

## Мобильная доставка в черновиках этапа 9

Идентификатор действия передаётся из корутины в фабрику вызовов Retrofit до смены потока OkHttp. Для отчёта и каждого фото используются разные устойчивые UUID. При сетевой ошибке Android сохраняет элемент в частном каталоге queue-v1 с атомарной заменой файла. Серверный обработчик после проверки доступа выполняет запись через соединение с отложенной фиксацией. Итог и квитанция фиксируются совместно. Границы защиты приведены в [контракте](API_CONTRACT.md) и [отчёте №7](docs/REPORT_07.md).

## Этап 10 в черновиках

Приложение записывает действие и приватные копии вложений до первой отправки. Обработка на экране и повтор через WorkManager используют общий номер действия и отдельные номера слотов фотографий. Прежняя квитанция хранит исходный путь для сопоставления повторов. После переноса сервер определяет текущее расположение файла в своём каталоге загрузок. Границы проверок приведены в [отчёте №8](docs/REPORT_08.md).
