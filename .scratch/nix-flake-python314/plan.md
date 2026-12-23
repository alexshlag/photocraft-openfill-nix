# Python 3.14 через flake + обёртка-лончер — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Заменить приватный перенесённый интерпретатор `python/` (232 МБ) на nix-сборку `python3.14` с Pillow и tkinter, упакованную в собственный flake с именованным бинарником-обёрткой.

**Architecture:** Flake в корне репозитория экспортирует `packages.default` — скрипт-обёртку, которая сама выставляет `PYTHONPATH` на store-копию пакета и exec'ит `python3.14` из `withPackages [pillow tkinter]`. Обёртка подключается в `~/.config/nixos` как flake-input по образцу шести уже подключённых проектов. `launcher.sh` остаётся, но становится одной строкой.

**Tech Stack:** Nix flakes, nixpkgs `python314`, Pillow, Tk 9.0, POSIX sh.

**Spec:** `.scratch/nix-flake-python314/spec.md`

## Global Constraints

- Зависимости — **ровно** `pillow` и `tkinter`. Никаких других пакетов в `withPackages`.
- `gi`/GTK **не** добавлять: импорт в `openfill/ui_expand.py:692` обёрнут в `try/except` с фолбэком `Gtk = None`.
- **Не** задавать `SSL_CERT_FILE`: nix-сборка 3.14 имеет корректный CA-бандл (169 сертификатов, `HTTPS OK 200`), в отличие от приватного дерева (`cafile: None`).
- `cleanSource` исключает: `python`, `.git`, `__pycache__`, `*.pyc`, `OpenFill/openfill-photocraft-0.2.7.BACKUP`, `.scratch`, `.superpowers`.
- Не трогать `qt-panel/` (заморожен решением 2026-12-21).
- Код в `openfill/` и `openfill_photocraft/` **не менять** — переход на 3.14 правок не требует.
- Имя бинарника: `openfill-photocraft`.
- `python/` удалять только после успешной живой проверки (Задача 4).

## Review Focus

- **Аргументы пользователя** (`launcher.sh` принимает `[IMAGE ...] [--page] [--no-bar]`): обёртка обязана прокидывать `"$@"`, иначе перетаскивание файла на иконку и флаги перестанут работать. Закреплено в Задаче 1 (шаг проверки обёртки с аргументами).
- **Запуск из меню/`.desktop` без tty**: `__main__.py:336`redirectит stdout в лог, если нет tty; обёртка не должна ломать этот путь. Задача 4.
- **Свежий `PYTHONPATH`**: если у пользователя уже экспортирован `PYTHONPATH`, обёртка должна дописывать, а не затирать (`${PYTHONPATH:+:$PYTHONPATH}`). Задача 1.
- **TLS-загрузки моделей** (Hugging Face / GitHub / Civitai) из task worker: без `SSL_CERT_FILE` должны работать. Задача 2.
- **Откат**: если 3.14 сломается на живом запуске, `python/` ещё на месте и `launcher.sh` ещё указывает на него. Задача 5 выполняется только после Задачи 4.

---

### Task 1: Flake с обёрткой-лончером

**Files:**
- Create: `flake.nix` (корень репозитория)

**Interfaces:**
- Consumes: ничего (первая задача).
- Produces: пакет `packages.x86_64-linux.default` — исполняемый `openfill-photocraft`, принимающий аргументы как `python -m openfill_photocraft`; `devShells.x86_64-linux.default` — то же окружение с `PYTHONPATH` на рабочую копию репозитория.

- [ ] **Step 1: Написать `flake.nix`**

`python314.withPackages (ps: [ ps.pillow ps.tkinter ])` — единственный источник интерпретатора. `src` через `pkgs.lib.cleanSourceWith` с фильтром по `baseNameOf`, исключающим каталоги из Global Constraints и файлы `*.pyc`.

Обёртка (`pkgs.writeShellScriptBin "openfill-photocraft"`), тело по образцу нынешнего `launcher.sh`, но без `SSL_CERT_FILE` и без `$DIR/python`:

```sh
export PYTHONPATH="${src}/OpenFill/openfill-photocraft-0.2.7${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONNOUSERSITE=1
PC="/etc/profiles/per-user/andrew/bin/photocraft"
[ -x "$PC" ] || PC="$(command -v photocraft 2>/dev/null)"
[ -n "$PC" ] && export PHOTOCRAFT_BIN="$PC"
exec "${python}/bin/python3" -s -m openfill_photocraft "$@"
```

`devShells.default` — `pkgs.mkShell` с тем же окружением и `shellHook`, который ставит `PYTHONPATH` на каталог `OpenFill/openfill-photocraft-0.2.7` **рабочей** копии репозитория (не store).

- [ ] **Step 2: Собрать**

Run: `nix build --print-build-logs`
Expected: сборка без ошибок; в логе видно, что `python3.14-tkinter` и pillow взяты из кэша.

- [ ] **Step 3: Проверить обёртку на аргументах и `PYTHONPATH`**

Run: `./result/bin/openfill-photocraft --help`
Expected: usage от `__main__.py` с `[IMAGE ...] [--photocraft PATH] [--port 7878] [--page] [--no-bar]`, код возврата 0.

Run: `PYTHONPATH=/sentinel ./result/bin/openfill-photocraft --help`
Expected: тот же успешный запуск — внешний `PYTHONPATH` не сломал запуск.

- [ ] **Step 4: Commit**

```bash
git add flake.nix
git commit -m "flake: python3.14 + pillow/tkinter, openfill-photocraft wrapper"
```

---

### Task 2: Проверка рантайма обёртки под 3.14

**Files:**
- Test: без новых файлов — проверка существующих наборов тестов

**Interfaces:**
- Consumes: `packages.default` из Задачи 1.
- Produces: подтверждение, что store-копия пакета работоспособна; это вход для Задач 3–4.

- [ ] **Step 1: Импорт всех модулей приложения из store-копии**

Запустить интерпретатор окружения с `PYTHONPATH`, указывающим на store-копию (`nix build --print-out-paths`, каталог `OpenFill/openfill-photocraft-0.2.7` внутри неё), и импортировать 21 модуль: `openfill`, `openfill.app`, `openfill.backend`, `openfill.workflow`, `openfill.catalog`, `openfill.local_models`, `openfill.config`, `openfill.imaging`, `openfill.geometry`, `openfill.backends.comfy`, `openfill_photocraft`, `openfill_photocraft.bridge`, `openfill_photocraft.service`, `openfill_photocraft.bar`, `openfill_photocraft.panels`, `openfill_photocraft.ui`, `openfill_photocraft.web`, `openfill_photocraft.expand_view`, `openfill_photocraft.psd`, `openfill_photocraft.control`, `openfill_photocraft.tether`.
Expected: 21 × OK, `failures: 0`.

- [ ] **Step 2: TLS без `SSL_CERT_FILE`**

Run: `env -u SSL_CERT_FILE <python> -c "import urllib.request;print(urllib.request.urlopen('https://huggingface.co',timeout=20).status)"`
Expected: `200`.

- [ ] **Step 3: Три набора тестов**

Run: для каждого из `tests_local`, `tests_paste`, `tests_reference` — `timeout -k 5 60 <python> -s -m unittest discover -s <dir>` (запись в файл, **не** в пайп: дочерние `wl-copy` держат pipe открытым и вечно ждут EOF).
Expected: `Ran 14`, `Ran 15`, `Ran 21` — все `OK`, суммарно < 5 s.

- [ ] **Step 4: Commit (если появились правки по итогам проверки)**

```bash
git add -A
git commit -m "flake: verify runtime under python 3.14"
```

---

### Task 3: Подключение в конфиг NixOS

**Files:**
- Modify: `~/.config/nixos/flake.nix` — новый input
- Modify: `~/.config/nixos/home/apps.nix` — пакет в `home.packages`

**Interfaces:**
- Consumes: `packages.default` из Задачи 1.
- Produces: бинарник `openfill-photocraft` в `~/.nix-profile/bin`.

- [ ] **Step 1: Добавить input**

В `inputs` `~/.config/nixos/flake.nix`, по образцу существующих:

```nix
# PhotoCraft + OpenFill: python3.14 with Pillow/Tk and the launcher wrapper.
photocraft-openfill = {
  url = "git+file:///home/andrew/projects/photocraft-openfill-setup-main";
  inputs.nixpkgs.follows = "nixpkgs";
};
```

- [ ] **Step 2: Добавить пакет**

В `~/.config/nixos/home/apps.nix` рядом с другими `inputs.*`:

```nix
# PhotoCraft with OpenFill — python3.14 env + openfill-photocraft launcher
inputs.photocraft-openfill.packages.${pkgs.stdenv.hostPlatform.system}.default
```

- [ ] **Step 3: Собрать и проверить путь**

Run: `nh os test` (или `nixos-rebuild switch --flake ~/.config/nixos`)
Run: `command -v openfill-photocraft`
Expected: путь в `~/.nix-profile/bin/openfill-photocraft`.

- [ ] **Step 4: Проверить, что системный `python3` не затенён**

Run: `command -v python3 && python3 -V`
Expected: `/run/current-system/sw/bin/python3`, `Python 3.14.10` — **не** `~/.nix-profile/bin/python3`.

- [ ] **Step 5: Commit конфига**

```bash
cd ~/.config/nixos && git add flake.nix home/apps.nix && git commit -m "photocraft-openfill: python3.14 flake input + package"
```

---

### Task 4: Живая проверка (требует участия пользователя)

**Files:**
- Modify: нет

**Interfaces:**
- Consumes: бинарник из Задачи 3.
- Produces: подтверждение, что 3.14 работает на реальном UI — вход для Задачи 5.

> **Протокол Ping/Pong** (см. `~/.pi/agent/AGENTS.md`): вся подготовка — до доклада. Объяснить, что будет измеряться и что нужно сделать. Закончить сообщение `Ping!`. Ждать `Pong!`. Запускать только после.

- [ ] **Step 1: Подготовить всё заранее**

Убедиться, что нет запущенных экземпляров: убивать по явному PID из `ps -eo pid,ppid,cmd`, **не** `pkill -f` (самопопадание по собственному cmdline). Очистить `~/.config/openfill-photocraft/companion.log`.

- [ ] **Step 2: Ping — доложить пользователю**

Что запускается, сколько длится окно, что нужно сделать: дождаться появления панели и pill, вставить текст, набрать кириллицу, перетащить файл. Закончить `Ping!`.

- [ ] **Step 3: Pong → запуск**

Run: `openfill-photocraft`
Наблюдать: панель и pill видны, окно не исчезает.

- [ ] **Step 4: Проверить регрессии тикетов 03 и 06**

Вставка текста из буфера работает (тикет 03); кириллица печатается строчными и с Shift (тикет 06). Проверить по `companion.log` на наличие traceback.

- [ ] **Step 5: Зафиксировать результат в спеке**

Дописать в `.scratch/nix-flake-python314/spec.md` раздел с фактическим исходом.

---

### Task 5: Удалить `python/` и упростить `launcher.sh`

**Files:**
- Modify: `launcher.sh` — тонкая прослойка к бинарнику
- Delete: `python/` (232 МБ, вне git)

**Interfaces:**
- Consumes: подтверждение из Задачи 4.
- Produces: `launcher.sh`, совместный с существующим `PhotoCraft.desktop` (он вызывает его по абсолютному пути).

- [ ] **Step 1: Переписать `launcher.sh`**

Тело — exec бинарника с прокидыванием аргументов. `PhotoCraft.desktop` не менять: он указывает на `launcher.sh`.

- [ ] **Step 2: Проверить, что ничего не ссылается на удалённое**

Run: `grep -rn "python/bin/python3" --include=*.sh --include=*.desktop --include=*.nix .`
Expected: пусто (в доках и тикетах упоминания допустимы — это история, а не код).

- [ ] **Step 3: Удалить `python/`**

Run: `rm -rf python/`
Run: `du -sh .` — ожидаемое уменьшение ≈ 232 МБ.

- [ ] **Step 4: Контрольный запуск через `launcher.sh`**

Run: `./launcher.sh --help`
Expected: usage, код 0 — путь через `launcher.sh` не сломан.

- [ ] **Step 5: Commit**

```bash
git add launcher.sh
git commit -m "launcher: delegate to the nix openfill-photocraft wrapper"
```

---

## Self-Review

**Spec coverage:** все разделы спеки закрыты — зависимости (Global Constraints, Task 1), обёртка (Task 1), проверка 3.14 (Task 2), подключение к конфигу (Task 3), живая проверка (Task 4), удаление `python/` (Task 5).

**Типы и имена:** единое имя бинарника `openfill-photocraft` во всех задачах; путь пакета `OpenFill/openfill-photocraft-0.2.7` совпадает с фактическим.

**Пропорция:** план соразмерен спеке; тела функций не транскрибируются, заданы точные значения и команды.

**Известный компромисс:** store-копия исходников не видит правок в репозитории до пересборки. Для разработки предназначен `devShell` (Task 1, шаг 1) — это зафиксировано в Risks спеки.