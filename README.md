# WrtMonitor

Copyright (c) 2026 Alexandr Kovalenko. [Apache License 2.0](LICENSE) · [Лицензии сторонних компонентов](docs/third-party-licenses.md)

WrtMonitor - self-hosted контроллер OpenWrt для дома, homelab и небольших сетей. Один Web UI и Android-приложение показывают состояние нескольких роутеров и позволяют управлять ими, включая удалённые устройства через исходящее соединение агента. Облако производителя и входящие порты на роутере не нужны.

**Self-hosted · Web UI · Android · Несколько роутеров · Исходящий агент · Без vendor cloud · Docker / NAS / TrueNAS**

Повседневные задачи: посмотреть клиентов и трафик, настроить Wi-Fi и гостевую сеть, проверить WAN/DNS, перезагрузить устройство, обновить пакеты, сохранить резервную копию или открыть Web SSH. Изменения конфигурации проходят проверки результата; для предусмотренных контрактом операций есть backup и rollback. Это не гарантия восстановления после любой аварии или ошибки прошивки.

## Лицензия и ответственность

> [!IMPORTANT]
> WrtMonitor предоставляется «как есть», без явно выраженных или подразумеваемых гарантий. Ограничения ответственности описаны в разделах 7–8 [Apache License 2.0](LICENSE) и действуют в пределах, допускаемых применимым законом.

Обновление прошивки или пакетов и изменение сетевых настроек могут привести к потере доступа, конфигурации или данных. Перед такими операциями сохраните резервную копию вне роутера и убедитесь, что у вас есть локальный доступ для восстановления. Управляйте только устройствами, которыми вам разрешено управлять.

WrtMonitor — независимый проект, не связанный с OpenWrt, TrueNAS, Google или производителями упомянутого оборудования и не одобренный ими. Названия используются для обозначения совместимости или зависимостей. [Официальный текст Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0) · [Условия сторонних компонентов и сервисов](docs/third-party-licenses.md).

## Для кого WrtMonitor

Один владелец и небольшая сеть, ориентировочно 1–20 OpenWrt-устройств: дом, homelab, небольшой офис, дача, роутеры родственников или несколько удалённых объектов. Это целевой сценарий, не подтверждённый нагрузочным тестом предел в 20 устройств.

Модель `single-owner` выбрана сознательно. WrtMonitor не является ISP ACS, enterprise NMS или multi-tenant controller и не заменяет OpenWISP для большой организации.

Вместо переключения между несколькими LuCI здесь общий список устройств, мониторинг, история операций и мобильный клиент. LuCI остаётся полезным для специфичных настроек, SSH - для ручной диагностики. [Сравнение с LuCI, SSH/Ansible и OpenWISP](docs/comparison.md).

## С чего начать

Нужны сервер с Docker Compose или NAS/TrueNAS с Docker, PostgreSQL 16, OpenWrt с root-доступом для установки агента и исходящим доступом к серверу. Для удалённого доступа нужен HTTPS и корректный сертификат; Android требует Android 8.0+.

**[Quick Start: от установки до первой telemetry](docs/quick-start.md)** · [Проверенное оборудование](docs/hardware-compatibility.md) · [Поддерживаемые функции](docs/supported-features.md)

## Текущая версия

[WrtMonitor 1.1.0](https://github.com/shurshick/wrtmonitor/releases/tag/v1.1.0) обновляет WebUI и включает исправления 1.0.2. На главной показаны состояние сети и трафик. В меню появились карта подключений и мониторинг. [Обзор изменений](docs/webui-1.1.md) · [История версий](CHANGELOG.md).

Для воспроизводимой установки укажите `ghcr.io/shurshick/wrtmonitor:1.1.0`. Канал `latest` обновляется отдельно после проверок. Переустановка версионированной базы не нужна. [Обновление и восстановление](docs/database-upgrades.md).

Для 1.1.0 владелец [разрешил выпуск без физического E2E](certification/stable-readiness-v1.1.0.json). Скриншоты и браузерные тесты используют тестового агента, а не физический роутер.

Основа публичного выпуска `1.0.0`:

- оформлена Apache License 2.0;
- публичные отчёты ограничены разрешёнными полями, без конфигурационных секретов;
- усилены проверки JWT, архивов восстановления и временных файлов backup;
- выпуск получает подписанный inventory с версиями и digest контейнера;
- исправлены проверки Wi-Fi на BusyBox и запуск коротких PTY-сессий;
- обновлены инструкции первого запуска и границы аппаратной поддержки. Подробности в [описании выпуска](RELEASE_NOTES.md).

Полная история изменений: [CHANGELOG.md](CHANGELOG.md).
Матрица доступных функций: [docs/supported-features.md](docs/supported-features.md).

## Что уже есть

- сервер `FastAPI + PostgreSQL + Alembic`;
- текущая модель доступа: `single-owner`, без ролей и мультипользовательского режима;
- Web UI со светлой и тёмной dashboard-темой;
- Android-клиент;
- OpenWrt-агент для регистрации, telemetry, очереди команд, Web SSH, diagnostics и автообновления;
- установка через Docker Compose, VPS, домашний Linux-сервер, NAS с Docker и TrueNAS Custom App;
- управление Wi-Fi, гостевыми сетями, профилями доступа, сетью, DHCP, системными сервисами, диагностикой и жизненным циклом агента;
- release artifacts для сервера, агента и Android.

## Интерфейс

### Android

<table>
  <tr>
    <td><img src="docs/images/android/overview-dark.png" width="260" alt="Android: обзор роутера в тёмной теме"></td>
    <td><img src="docs/images/android/clients-light.png" width="260" alt="Android: клиенты домашней сети"></td>
    <td><img src="docs/images/android/wifi-light.png" width="260" alt="Android: состояние Wi-Fi"></td>
  </tr>
  <tr>
    <td align="center">Обзор</td>
    <td align="center">Клиенты</td>
    <td align="center">Wi-Fi</td>
  </tr>
</table>

[Широкий экран](docs/images/android/overview-tablet-light.png) · [Настройки](docs/images/android/settings-dark.png)

### Web Control Center

Две темы, адаптивное меню и данные тестового роутера. [Описание разделов](docs/webui-1.1.md).

[![Обзор состояния роутера в WrtMonitor](docs/images/web-overview.png)](docs/images/web-overview.png)

[Мобильный WebUI](docs/images/web-overview-mobile.png) · [Светлая тема и список роутеров](docs/images/web-devices-light.png)

| Клиенты | Интернет и интерфейсы |
|---|---|
| [![Клиенты домашней сети](docs/images/web-home-network.png)](docs/images/web-home-network.png) | [![Интернет и интерфейсы](docs/images/web-internet.png)](docs/images/web-internet.png) |

| Карта сети | Мониторинг |
|---|---|
| [![Карта подключений](docs/images/web-map.png)](docs/images/web-map.png) | [![Графики](docs/images/web-monitor.png)](docs/images/web-monitor.png) |
| **VPN** | **Сетевые правила** |
| [![VPN](docs/images/web-vpn.png)](docs/images/web-vpn.png) | [![Правила](docs/images/web-rules.png)](docs/images/web-rules.png) |
| **Wi-Fi** | **Обслуживание** |
| [![Wi-Fi](docs/images/web-wifi.png)](docs/images/web-wifi.png) | [![Обслуживание](docs/images/web-management.png)](docs/images/web-management.png) |

### Web-терминал OpenWrt

[![Интерактивная PTY-сессия OpenWrt через Web SSH в WrtMonitor](docs/images/web-terminal.png)](docs/images/web-terminal.png)

## Быстрый старт

Полная воспроизводимая инструкция: [docs/quick-start.md](docs/quick-start.md). Ниже только краткий порядок.

1. Разверните сервер и PostgreSQL через Docker Compose или TrueNAS.
2. Откройте `/setup`.
3. Создайте первого администратора.
4. Проверьте `/ready`.
5. Откройте **Аккаунт -> Подключить мобильное приложение**, создайте QR и отсканируйте его в Android. Ручной ввод адреса и вход по паролю остаются доступны.
6. Установите OpenWrt-агент.

Для reverse proxy указывайте внешний HTTPS-адрес:

```env
WRTMONITOR_PUBLIC_SERVER_URL=https://monitor.example.ru
WRTMONITOR_ALLOW_INSECURE_LOCAL=false
```

Для локального временного теста можно включить HTTP:

```env
WRTMONITOR_PUBLIC_SERVER_URL=http://192.168.1.10:8088
WRTMONITOR_ALLOW_INSECURE_LOCAL=true
```

## TrueNAS

Базовый YAML лежит в `deploy/truenas/wrtmonitor-truenas.yaml`.

В релизе он публикуется как:

```text
wrtmonitor-truenas-v<VERSION>.yaml
```

Контейнер использует:

```text
ghcr.io/shurshick/wrtmonitor:latest
```

`latest` скачивается при redeploy через **Edit -> Save**, но не обновляет уже запущенный контейнер сам по себе.

## OpenWrt-агент

OpenWrt-агент можно установить:

- с GitHub Release;
- прямо с уже развернутого сервера `https://monitor.example.ru/downloads/openwrt/`.

Сервер раздаёт:

- `wrtmonitor-agent`
- `wrtmonitor.init`
- `install-openwrt.sh`
- `agent-version.txt`
- `openwrt-agent-files.txt`
- `SHA256SUMS.txt`
- `SHA256SUMS.sig`
- `lib/*.sh`

Подробности:

- [OpenWrt agent](docs/openwrt-agent.md)
- [Развёртывание сервера](docs/server-deployment.md)
- [Эксплуатация и восстановление](docs/server-operations.md)
- [События, уведомления и автоматизация](docs/events-and-automation.md)
- [Router management core](docs/router-management-core.md)

## Документация

- [Quick Start](docs/quick-start.md)
- [Hardware Compatibility и безопасный отчёт](docs/hardware-compatibility.md)
- [Supported Features](docs/supported-features.md)
- [Security](docs/security.md)
- [Backup / Restore](docs/server-operations.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Comparison](docs/comparison.md)
- [Checklist перехода к 1.0](docs/release-checklist-1.0.md)
- [Текущая готовность публичного релиза](docs/public-release-readiness.md)
- [Решение о лицензии](docs/license-decision.md)

- [OpenWrt agent](docs/openwrt-agent.md)
- [Развёртывание сервера](docs/server-deployment.md)
- [API](docs/api.md)
- [Архитектура](docs/architecture.md)
- [Жизненный цикл команд](docs/command-lifecycle.md)
- [Проверка на реальном роутере](docs/real-router-testing.md)
- [Android](docs/android.md)
- [WebUI 1.1](docs/webui-1.1.md)
- [Roadmap](docs/roadmap.md)
- [Changelog](CHANGELOG.md)

История релизов теперь ведётся в одном месте: [CHANGELOG.md](CHANGELOG.md). Отдельные старые промежуточные release notes больше не поддерживаются.

