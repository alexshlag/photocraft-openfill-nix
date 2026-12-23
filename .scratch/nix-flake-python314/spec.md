# Перевод на Python 3.14 через собственный flake + обёртка-лончер

Status: ready-for-agent

## Why

Сейчас проект таскает за собой приватный перенесённый интерпретатор
`python/` — 232 МБ, лежит вне git (`.gitignore`), и тянет за собой два
артефакта, которых в системе нет и которые не нужны:

1. Обходной путь `SSL_CERT_FILE` в `launcher.sh`. Приватное дерево имеет
   `ssl.get_default_verify_paths().cafile == None`, поэтому каждый TLS-запрос
   (Hugging Face, GitHub, Civitai) падал с `CERTIFICATE_VERIFY_FAILED`.
   Проверено: без `SSL_CERT_FILE` приватный 3.12 отдаёт
   `[SSL: CERTIFICATE_VERIFY_FAILED]`, а nix-сборка 3.14 грузит 169
   сертификатов и получает `HTTPS OK 200`. Блок существует **только** из-за
   приватного дерева.
2. Расхождение с системой: в системе дефолт — Python 3.14.10, проект живёт на
   3.12.16.

Цель — один именованный бинарник из nix, который заменяет и интерпретатор, и
большую часть `launcher.sh`, и удалить `python/`.

## Goals

- `python3.14` + Pillow + tkinter из nixpkgs, вместо приватного `python/`.
- `packages.default` — обёртка-лончер `openfill-photocraft`: сама ставит
  `PYTHONPATH` и exec'ит интерпретатор.
- Подключить как flake-input по образцу шести уже подключённых проектов.
- Удалить `python/` (232 МБ).

## Non-goals

- Не трогаем `qt-panel/` (заморожен решением 2026-12-21, тикеты 04/07).
- Не переписываем код приложения: переход на 3.14 не требует правок в
  `openfill/` и `openfill_photocraft/`.
- Не пакуем в PyPI-приложение: это распакованный релиз-архив, а не
  устанавливаемый пакет (нет `pyproject.toml`).

## Constraints

- Состав зависимостей проверен и минимален: **ровно `pillow` + `tkinter`**.
  Ядро `openfill/` не импортирует ни того, ни другого. `gi`/GTK не нужен:
  импорт в `openfill/ui_expand.py:692` обёрнут в `try/except` с фолбэком
  `Gtk = None`, companion использует только чистую математику полей.
- `python314.withPackages [pillow tkinter]` собирается из кэша (не пересобирается).
- `cleanSource` обязан исключить `python/`, `.git`, `__pycache__`, `*.pyc` и
  `OpenFill/openfill-photocraft-0.2.7.BACKUP` (62 файла-дубликата).
  Чистый исходник ≈ 2.1 МБ.

## Approaches

- **A. Одна строка в `home/apps.nix`** — отброшено: пакет кладёт бинарник с
  именем `python3` в `~/.nix-profile/bin`, который предшествует
  `/run/current-system/sw/bin` в PATH, и затеняет системный `python3` во всей
  сессии. Зависимости проекта при этом нигде не видны.
- **B. Flake в корне проекта** — **выбран**. Именованный бинарник вместо
  безымянного `python3`, состав зависимостей рядом с кодом, `devShell` для
  тестов. Совпадает с конвенцией `~/.config/nixos/flake.nix`.
- **C. Оба** — избыточно, flake покрывает и рантайм, и разработку.

Внутри B выбран вариант с **обёрткой-лончером** (а не голым окружением):
`launcher.sh` сейчас содержит три хардкода — путь к `$DIR/python/bin/python3`,
`PYTHONPATH`, и обходной `SSL_CERT_FILE`. Все три уходят в обёртку.

## Design

`flake.nix` в корне репозитория:

- `packages.default` — скрипт-обёртка `openfill-photocraft`:
  - exec'ит `python3.14` из `withPackages [ps.pillow ps.tkinter]`;
  - ставит `PYTHONPATH` на каталог пакета **из store-копии** (`${src}`),
    чтобы бинарник был самодостаточен и воспроизводим;
  - `PHOTOCRAFT_BIN` — как сейчас: `/etc/profiles/per-user/andrew/bin/photocraft`
    с фолбэком на `command -v`;
  - **без** `SSL_CERT_FILE` — nix-сборка имеет корректный CA-бандл.
- `devShells.default` — то же окружение плюс `PYTHONPATH` на **рабочую копию**
  репозитория, чтобы правки в `openfill/` применялись без пересборки, и
  запуск тестов (`unittest discover` по трём каталогам).

Правки конфига:

- `~/.config/nixos/flake.nix` — input `photocraft-openfill`
  (`git+file:///home/andrew/projects/photocraft-openfill-setup-main`,
  `inputs.nixpkgs.follows = "nixpkgs"`).
- `~/.config/nixos/home/apps.nix` —
  `inputs.photocraft-openfill.packages.${pkgs.stdenv.hostPlatform.system}.default`.

После проверки запуска: удалить `python/` и заменить `launcher.sh` тонкой
прослойкой к бинарнику (или удалить, если `.desktop`/`PhotoCraft.desktop`
переведён на новый бинарник).

## Verification

- `nix build` flake'а проходит.
- Обёртка стартует приложение: 21 модуль импортируются, TLS работает без
  `SSL_CERT_FILE`.
- 50 тестов (три набора) проходят под 3.14 — уже проверено: OK за 0.48s.
- Панель и pill появляются, вставка/кириллица работают (тикеты 03/06).

## Risks

- `python/` вне git — восстановление только повторной сборкой. Удалять **после**
  первого успешного запуска на 3.14.
- Store-копия исходников означает, что правки в репозитории не видны бинарнику
  до пересборки. Для разработки — `devShell`.