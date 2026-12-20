# 02 — Видеть модели, уже загруженные в системный ComfyUI

Status: needs-triage

## Problem

OpenFill держит строго свой список моделей (`openfill/catalog.py`,
`models/catalog.json`, скачивание через HuggingFace/Civitai в свой каталог)
и не может использовать модели, уже загруженные и настроенные в системном
ComfyUI. Каталог системных ресурсов: `~/.local/share/comfyui/`
(models/checkpoints, models/loras и т.д.). Приложение с ним не работает.

## Goal

- OpenFill видит модели системного ComfyUI (хотя бы базовые чекпоинты /
  inpaint-модели) и может выбирать их для Fill/Remove/Expand/Create.
- В идеале — маппинг «модель из системного каталога → template в workflow»,
  без повторного скачивания в каталог OpenFill.

## Context

- `catalog.py` (1434 строки) — каталог и резолв путей; `local_models.py`,
  `comfy_setup.json` в пакете — вероятно, уже есть механизм «shared models»
  (`shared_models.py`) и «модели другого ComfyUI» (0.2.5 changelog).
- Возможно, часть проблемы решается тикетом 01: если OpenFill указывает на
  системный ComfyUI как на свой, его models/ становится видимой.

## Acceptance

- Хотя бы одна уже скачанная системная модель выбирается в панели и
  генерит через неё.
- Дублирующее скачивание той же модели не происходит.