# Контракт Lesovod_pom с Android, QGIS и веб-интерфейсом

Здесь описаны ключевые операции со стороны сервера. Реализации [LesovodMobile](https://github.com/VladiFon/LesovodMobile) и [Qgisconnectlesovodmodul](https://github.com/VladiFon/Qgisconnectlesovodmodul) требуют отдельной сверки. Полный перечень операций FastAPI доступен при запуске в `/openapi.json` и `/docs`.

## Вход и идентификаторы

[Маршруты авторизации](backend/app/routers/auth.py) разделяют офисных пользователей и полевых сотрудников. Веб-интерфейс передаёт login и password в `POST /api/auth/login`, затем использует схему Bearer. Текущий пользователь доступен через `GET /api/auth/me`.

Android передаёт строки login и pin в `POST /api/auth/worker-login`. Ответ содержит token, expires_at и worker. При отказе в авторизации сервер возвращает 401. Поле worker.app_identity имеет формат `app:<id>`. Для исторических операций с telegram_id сохраняй это строковое значение целиком. Не заменяй его числом. У разных операций источник идентификатора различается, сверяй сигнатуру обработчика.

## Полевые операции

[Мобильный маршрутизатор](backend/app/routers/bot.py) обслуживает Android независимо от Telegram.

| Метод и путь | Смысл |
|---|---|
| GET /api/bot/my-delyanki | Делянки сотрудника |
| GET /api/bot/reports/duplicate | Проверка повторного отчёта |
| POST /api/bot/photo | Загрузка фотографии |
| POST /api/bot/reports | Производственный отчёт |
| GET /api/bot/tasks | Список заданий |
| POST /api/bot/tasks/{task_id}/complete | Завершение задания |
| POST /api/bot/attendance | Отметка присутствия |
| POST /api/bot/geo-notes | Геометка |
| POST /api/bot/tracks | Точки обхода в порядке [долгота, широта] |

В RawReportIn обязательны строки telegram_id и tip_raboty. Необязательны kvartal, список строк vydels, photo_path, opisanie, координаты lat и lon, целочисленные delyanka_id и lesokultury_uchastok_id. Сохраняй различие между отдельными именованными координатами отчёта и массивом точек трека.

## Обновление приложений

[LesovodMobile 0.21.1](https://github.com/VladiFon/LesovodMobile/blob/v0.21.1/app/src/main/java/com/lesovod/mobile/data/update/AppUpdateManager.kt) сравнивает версию с последним выпуском GitHub. Кубатурник 1.1.0 отбирает свои выпуски с префиксом kubaturnik-v. Не назначать их последним выпуском основного приложения. [Серверный манифест](frontend/public/app/version.json) относится к старой схеме. Сохранять его до проверки установленных клиентов.

Дополнительный запрос GET /api/izdanie отсутствует в выбранной версии сервера. Android при ответе 404 использует режим лесничества. Отдельную линию «Лесопункт» из PR №49 нужно проверять отдельно от основных вызовов Retrofit.

## Обмен с QGIS

[Карты](backend/app/routers/map.py) и [пометки](backend/app/routers/karta.py) используют отдельные операции моста. Параметр token в запросах моста содержит секрет. Не сохраняй полные рабочие URL в документации и отчётах.

| Метод и путь | Формат и назначение |
|---|---|
| GET /api/map/qgis/delyanki.geojson | Контуры делянок |
| GET /api/map/qgis/lesokultury.geojson | Лесные культуры |
| GET /api/map/qgis/tracks.geojson | Треки |
| GET /api/map/qgis/proby.geojson | Пробные площади |
| GET /api/map/geo-notes.geojson | Геометки работников, путь без сегмента qgis |
| POST /api/map/qgis/delyanka | Привязка или создание контура |
| POST /api/map/qgis/lesokultury | Передача лесных культур |
| POST /api/map/qgis/granicy | Передача границ с указанием sloy |
| GET /api/map/qgis/pometki.json | Чтение пометок |
| POST /api/map/qgis/pometki | Применение пометки |
| PUT /api/map/qgis/karta-nastroyki | Настройки карты |

Для DelyankaIzQgis передаются geometry в GeoJSON WGS84 и строка kvartal. Координаты идут в порядке долгота, широта. При наличии item_id контур привязывается к выделу. Один delyanka_id без item_id добавляет выдел в существующую делянку. Без обоих идентификаторов создаётся новая делянка.

Отдельный импорт `POST /api/map/import-layer` принимает файл в поле file через multipart. Один импорт образует пакет batch_id. Сохраняй различие между пакетом слоя и идентификаторами делянки и выдела.

## Изменение контракта

Сравни схему OpenAPI до и после правки, включая обязательность полей. Проверь реальные формы ответов на синтетических примерах, в том числе геометрию и идентификаторы. При несовместимости сначала добавь переходный вариант на сервере, затем проверь обе версии клиента. Срок снятия старого формата согласуй с владельцем. Зафиксируй проверенные версии в [статусе](PROJECT_STATUS.md).

## Замена лесосек в черновиках №71 и №21

Базовый путь /api/map/import-layer. Нужна авторизация с правом map.import. До чтения источника выполнить GET /revision и получить protocol=1 и revision. При отсутствии поддержки остановиться. Для лесосеки_qgis и qgis_lesoseki запрещено заменять данные старой парой удаления и импорта.

POST /replace принимает JSON с revision, operation_id (новый UUID на команду), count (общее число объектов) и groups (код лесничества → непустой список GeoJSON Feature с Polygon или MultiPolygon WGS84). Передавать num_lch или однозначный lesnich_text в properties. Успех возвращает operation_id, revision, published по кодам и replayed. Повтор после потери ответа должен сохранить весь запрос. Изменение тела с тем же номером либо конфликт ревизии даёт 409. Перед новой попыткой перечитать состояние и сверить данные.

POST /restore с текущей revision однократно отменяет последнюю замену всех затронутых групп. Перед откатом убедиться, что отменяется нужная публикация. Подробности и ограничения в [отчёте №4](docs/REPORT_04.md).
