# WrtMonitor 1.2.0

- WebUI и Android: на обзоре теперь главный график трафика с раздельными линиями приёма и передачи. На карте сети можно раскрывать группы клиентов.
- Android: обновлены навигация, светлая и тёмная темы, значок приложения.
- При смене источника счётчиков сервер не вычисляет скорость по несопоставимым значениям.
- Агент не требует iw и iwinfo на OpenWrt без Wi-Fi, в том числе на виртуальных машинах x86.

[Обзор WebUI и Android](https://github.com/shurshick/wrtmonitor/blob/v1.2.0/docs/interfaces-1.2.md)

## Обновление

Сохраните резервную копию PostgreSQL и конфигурацию роутера. Обновите сервер до `ghcr.io/shurshick/wrtmonitor:1.2.0`, сохранив тома и параметры подключения. Затем проверьте обновление агента в «Обслуживании» и установите подписанный APK (versionCode 130) поверх приложения.

Физический E2E не проводился. [Разовое решение владельца для 1.2.0](https://github.com/shurshick/wrtmonitor/blob/v1.2.0/certification/stable-readiness-v1.2.0.json).

WrtMonitor предоставляется «как есть», без гарантий. [Apache License 2.0](https://github.com/shurshick/wrtmonitor/blob/main/LICENSE) · [Ответственность](https://github.com/shurshick/wrtmonitor#лицензия-и-ответственность) · [Сторонние лицензии](https://github.com/shurshick/wrtmonitor/blob/main/docs/third-party-licenses.md).
