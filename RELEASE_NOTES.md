# WrtMonitor 1.1.0 · WebUI

- Обзор сети, карта подключённых устройств с поиском и мониторинг с графиками температуры и памяти.
- Переключение VPN-туннелей, поиск сетевых правил по зоне и порту. Обновления, копии, службы и диагностика разнесены по вкладкам.
- Восстановлены страница групп, создание групп и назначение роутеров из браузера. Групповые действия применяются к выбранным устройствам.
- Включены исправления 1.0.2. Подписанный Android APK: versionCode 129.

[Скриншоты и руководство](https://github.com/shurshick/wrtmonitor/blob/v1.1.0/docs/webui-1.1.md). Образ: `ghcr.io/shurshick/wrtmonitor:1.1.0`. В TrueNAS используйте YAML этого выпуска, сохранив параметры БД и тома. Перед обновлением сделайте резервную копию. Агент получает подписанное обновление с сервера.

Проверки WebUI выполнялись на тестовом стенде PostgreSQL и Playwright. Физический E2E на этом выпуске не проводился. [Разовое решение владельца для 1.1.0](https://github.com/shurshick/wrtmonitor/blob/v1.1.0/certification/stable-readiness-v1.1.0.json).

WrtMonitor предоставляется «как есть», без гарантий. [Apache License 2.0](https://github.com/shurshick/wrtmonitor/blob/main/LICENSE) · [Ответственность](https://github.com/shurshick/wrtmonitor#лицензия-и-ответственность) · [Сторонние лицензии](https://github.com/shurshick/wrtmonitor/blob/main/docs/third-party-licenses.md).
