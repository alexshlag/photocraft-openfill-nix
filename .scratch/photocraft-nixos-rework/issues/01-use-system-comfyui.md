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
- Что именно не работает у юзера («приложение с ним не работает»): порт-коллизия?
  второй ComfyUI (nix-пакет `comfyui` из home/programs/comfyui vs ComfyUI-Installs)?
  какие модели неunderstood? → см. тикет 02.
- «Stopped: Generate restarts it» в панели = штатный idle-shutdown supervisor'а
  (idle-minutes 20), НЕ поломка.
