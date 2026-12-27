# Сторонние компоненты и лицензии

Собственный код WrtMonitor распространяется по [Apache License 2.0](../LICENSE). Эта лицензия не заменяет условия сторонних компонентов. Ниже перечислены основные компоненты; список не заменяет лицензионные файлы и уведомления конкретной версии и не является полным списком транзитивных зависимостей.

## Web и сервер

Значки WebUI: [Lucide, условия лицензии и авторство](../backend/app/static/lucide-LICENSE.txt).

| Компонент | Лицензия или условия |
| --- | --- |
| xterm.js | [MIT, копия в репозитории](../backend/app/static/vendor/xterm/LICENSE) · [оригинал](https://github.com/xtermjs/xterm.js/blob/master/LICENSE) |
| xterm-addon-fit | [MIT, копия в репозитории](../backend/app/static/vendor/xterm-addon-fit/LICENSE) |
| FastAPI | [MIT](https://github.com/fastapi/fastapi/blob/master/LICENSE) |
| Starlette и Uvicorn | [BSD-3-Clause (Starlette)](https://github.com/Kludex/starlette/blob/main/LICENSE.md) · [BSD-3-Clause (Uvicorn)](https://github.com/Kludex/uvicorn/blob/main/LICENSE.md) |
| SQLAlchemy и Alembic | [MIT (SQLAlchemy)](https://github.com/sqlalchemy/sqlalchemy/blob/main/LICENSE) · [MIT (Alembic)](https://github.com/sqlalchemy/alembic/blob/main/LICENSE) |
| Jinja | [BSD-3-Clause](https://github.com/pallets/jinja/blob/main/LICENSE.txt) |
| Psycopg | [LGPL-3.0-only](https://github.com/psycopg/psycopg/blob/3.3.4/LICENSE.txt) |
| PostgreSQL | [PostgreSQL License](https://www.postgresql.org/about/licence/) |

Версии прямых серверных зависимостей указаны в [requirements-runtime.txt](../backend/requirements-runtime.txt). У Python, системных пакетов и компонентов базового контейнерного образа есть собственные лицензии. При распространении образа учитывайте уведомления соответствующих пакетов, а не только лицензию WrtMonitor.

## Android

| Компонент | Лицензия или условия |
| --- | --- |
| AndroidX (в том числе Compose и CameraX) | [Apache-2.0](https://github.com/androidx/androidx/blob/androidx-main/LICENSE.txt) |
| Kotlin Coroutines | [Apache-2.0](https://github.com/Kotlin/kotlinx.coroutines/blob/1.9.0/LICENSE.txt) |
| OkHttp | [Apache-2.0](https://github.com/square/okhttp/blob/parent-4.12.0/LICENSE.txt) |
| ZXing | [Apache-2.0](https://github.com/zxing/zxing/blob/master/LICENSE) |
| Google ML Kit Barcode Scanning | [Условия использования и конфиденциальность Google ML Kit](https://developers.google.com/ml-kit/terms) |

Версии зависимостей приложения указаны в [build.gradle.kts](../android/app/build.gradle.kts). Для сканирования QR используется Google ML Kit: по документации Google содержимое кадра обрабатывается на устройстве, но SDK может связываться с Google за обновлениями и отправлять метрики своей работы. Отсутствие облака WrtMonitor не означает отсутствие обращений сторонних SDK к их сервисам.

## Совместимые платформы

- [Лицензии компонентов исходного дерева OpenWrt](https://github.com/openwrt/openwrt/tree/main/LICENSES). Агент WrtMonitor не является прошивкой OpenWrt; прошивки и пакеты роутера распространяются по своим лицензиям.
- [Лицензия TrueNAS Middleware](https://github.com/truenas/middleware/blob/master/LICENSE). TrueNAS — отдельная платформа развёртывания, а не часть WrtMonitor.

Упоминание платформ, продуктов и производителей не означает принадлежности, спонсорства или одобрения с их стороны. Права на товарные знаки остаются у их владельцев.
