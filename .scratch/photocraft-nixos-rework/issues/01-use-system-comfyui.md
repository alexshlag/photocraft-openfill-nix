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
