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