# 01 — Использовать системный ComfyUI вместо своего

Status: needs-triage

## Problem

OpenFill по умолчанию тянет/запускает свою версию ComfyUI (supervisor в
`openfill/supervisor.py`, `comfy_setup.py`), хотя в системе уже установлен
ComfyUI (nix-пакет, модуль `~/.config/nixos/home/programs/comfyui`,
`systemctl --user` / standalone). Двойной ComfyUI — лишняя память, VRAM,
расхождения версий нод.

## Goal

Приложение обнаруживает и использует системный ComfyUI: либо через уже
запущенный инстанс (порт), либо указав путь к папке ComfyUI в настройках.

## Context

- Pуть к ресурсам системы: `~/.local/share/comfyui/` (см. тикет 02).
- OpenFill умеет «Choose folder» для ComfyUI (панель/установка) — вопрос,
  выживает ли этот выбор после рестарта и где он хранится
  (`~/.config/openfill-photocraft/`).
- На NixOS «путь к папке приложения» не тривиален (store-пути), но решаем.
- README OpenFill: «can use the models of another ComfyUI» — проверить,
  насколько это покрывает случай «чужой» ComfyUI целиком.

## Acceptance

- ComfyUI поднимается/подключается из системной установки, без скачивания
  своего.
- Проверка через ноды и модели, которые видит системный ComfyUI.
## Findings (live, 2026-12-20, openfill.log)

Половина уже работает:
- Supervisor запускает **системный** ComfyUI:
  `~/ComfyUI-Installs/ComfyUI/ComfyUI/.venv/bin/python3 .../main.py --listen 127.0.0.1
  --port 8188 --extra-model-paths-config ~/.config/openfill-photocraft/openfill/shared-model-paths.yaml`
  — выбор папки персистится в конфиг OpenFill, свой ComfyUI не скачивается.
- `shared-model-paths.yaml` подключает `~/.local/share/comfyui/models` (91 GB) как
  read-only source моделей.
- Backend стартует за ~5 с, warm-up ok, device cuda:0 RTX 4060 Ti.

Осталось проверить/сузить:
- Что именно не работает у юзера: см. User clarification ниже.
- «Stopped: Generate restarts it» в панели = штатный idle-shutdown supervisor'а
  (idle-minutes 20), НЕ поломка.

## User clarification (2026-12-20)

- **Системный ComfyUI** — nix-пакет из `home/programs/comfyui/` (python314 wheels,
  store `comfyui-0.45.4`), wrapper-бинарь с `--base-directory=~/.local/share/comfyui
  --listen 127.0.0.1 --port 8188 --enable-manager`; systemd **user unit** `comfyui`
  (не автозапуск). Данные — `~/.local/share/comfyui/` (91 GB моделей).
- **`~/ComfyUI-Installs/` (21 GB)** — ДРУГАЯ установка: скачана самим OpenFill как
  зависимость; `comfy_dir` в `~/.config/openfill-photocraft/openfill/config.json`
  указывает на `~/ComfyUI-Installs/ComfyUI/ComfyUI`, supervisor запускает её `.venv`.
  **Цель: выбраться от неё.**
- **`~/ComfyUI-Shared/` (128 KB, пустые models/)** — тоже след зависимости,
  подключён в `shared-model-paths.yaml` как `openfill_shared_3`. **Тоже сносим.**
- В настройках OpenFill путь к папке с comfyui нужен, чтобы плагин управлял
  состоянием comfyui — но сейчас он управляет ЧУЖОЙ установкой.

## OpenFill side (config.json, 2026-12-20)

`comfy_dir: ~/ComfyUI-Installs/ComfyUI/ComfyUI`; `shared_models:` список путей
(включая ComfyUI-Shared); `idle_timeout_minutes: 20`; `autostart: true`.

## Что исследовать для фикса

1. `openfill/supervisor.py` + `comfy_setup`: как выбирается python/main/cwd;
   можно ли указать nix-store ComfyUI (main.py в store, python314 с env-обвязкой
   wrapper'а) — или лучше режим «attach к уже запущенному серверу» (user unit
   `systemctl --user start comfyui`, OpenFill ходит на 127.0.0.1:8188 без своего
   supervisor'а)?
2. После переключения: удалить `~/ComfyUI-Installs/` и `~/ComfyUI-Shared/`,
   почистить `shared_models`/`shared-model-paths.yaml` от ссылок на них.
3. Порт-коллизия: OpenFill-свой backend и user unit слушают один 8188 — выбрать
   одного владельца порта.

## Design (2026-12-20, из кода supervisor.py/config.py/catalog.py)

Факты:
- `_run_backend` ВСЕГДА поднимает свой child (attach-режима нет): cmd =
  `[python, -s, main, --listen, --port, ...] + extra_server_args + --extra-model-paths-config`.
- `comfy_layout(dir)` требует `dir/main.py` + venv(`.venv/bin/python3`) — nix-store
  (main.py в `share/comfyui/`) не проходит.
- `ensure_bundled_nodes(Path(args.main).resolve().parent/"custom_nodes")` — resolve(),
  т.е. symlinked main.py вернул бы запись в read-only store. Значит main.py — КОПИЯ.
- Модули ComfyUI (nodes, comfy, comfy_api…) лежат в site-packages env-python'а
  → копию main.py можно исполнять из любой cwd.
- torch 2.15.0+cu132 из store-python видит cuda БЕЗ LD_LIBRARY_PATH (rpath зашит).
- `default_models_root(dir)` = `dir/models`; `--base-directory` ComfyUI принимает
  (nix-wrapper им пользуется) → output/user/custom_nodes/модели берутся из реальной
  базы, а не из cwd.

### Shim: `~/ComfyUI-System/` (без правки кода OpenFill)

- `main.py`               — копия store main.py (30 КБ; resolve() остаётся в shim);
- `.venv/bin/python3`     — symlink на store python3.14-env (на rebuild nix
  провиснет → comfy_problem подскажет; задокументировать);
- `custom_nodes`          — symlink → `~/.local/share/comfyui/custom_nodes`
  (ensure_bundled_nodes пишет openfill-nodes сквозь него, ComfyUI грузит их из base);
- `models`                — symlink → `~/.local/share/comfyui/models`
  (own-загрузки OpenFill сливаются с пользовательскими);
- config.json: `comfy_dir=/home/andrew/ComfyUI-System`,
  `extra_server_args=--base-directory=/home/andrew/.local/share/comfyui`,
  `shared_models` = только `/home/andrew/.local/share/comfyui/models`.

### Phase 1 (безопасная): shim + config + рестарт + верификация
### Phase 2 (деструктивная, после подтверждения юзера):
- mv моделей из `ComfyUI-Installs/.../models/{diffusion_models,text_encoders,vae,
  background_removal,vae_approx}` в `~/.local/share/comfyui/models/*` (FLUX.2 klein
  = 3.8G+7.5G+321M; проверить коллизии имён);
- `rm -rf ~/ComfyUI-Installs ~/ComfyUI-Shared`;
- чистка ссылок на них в config.json/shared-model-paths.

## Открытые риски Phase 1
- yaml `openfill_own.inpaint` и `openfill_shared_1.inpaint` = один и тот же путь
  (после symlink models) — проверить, что ComfyUI не ругается на дубль.
- ensure_bundled_nodes сквозь symlink custom_nodes — проверить в логе.

## Phase 2 executed + verified (2026-12-20)

- `mv` в `~/.local/share/comfyui/models/`: пофайлово `diffusion_models`
  (flux-2-klein-4b-fp8), `text_encoders` (qwen_3_4b), `vae`; папками
  `background_removal`, `vae_approx`, `configs` (коллизий имён нет);
  ноды `comfyui-inpaint-nodes`, `websocket_image_save.py` → custom_nodes.
- `rm -rf ~/ComfyUI-Installs` (8,3 G) `~/ComfyUI-Shared` (128 K).
- Верификация (17:45): backend поднимается при старте OpenFill через shim,
  ready за 9 с, `cuda:0 RTX 4060 Ti`, warm-up ready; панель показывает
  **FLUX.2 [klein] 4B fp8 (+ Qwen3 4…)**; taef2-warning после рестарта = 0;
  `openfill-nodes` v2 лежит в пользовательских custom_nodes.
- Остаток: юзер проверит загрузку ВСЕХ моделей (это territory тикета 02).

### Nix-rebuild refresh (ручной)
После rebuild'а nix: обновить `STORE` в `~/ComfyUI-System/main.py`
(`readlink -f` на `share/comfyui` нового пакета) и symlink
`~/ComfyUI-System/.venv/bin/python3` → новый `python3.14-env`.
Пока не обновлено — `comfy_problem` в панели подскажет (venv/main не найдутся).

## Status: done
