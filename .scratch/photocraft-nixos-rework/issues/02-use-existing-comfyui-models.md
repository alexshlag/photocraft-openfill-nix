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
## Findings (live, 2026-12-20, openfill.log)

Механизм shared models **уже включён**: `--extra-model-paths-config
shared-model-paths.yaml` → `~/.local/share/comfyui/models` виден backend'у read-only.
Лог перечисляет отказные файлы с причиной по семейству:

    model file not used: .../minimax_h3_ref2va_pruned_fp8_scaled.safetensors
      (not an SD 1.5, SDXL or FLUX.1 Fill model)
    model file not used: .../qwen-image-2.1-UC-int8_convrot.safetensors (то же)

Т.е. тикет сужается: модели видны, но **каталог OpenFill знает только семейства**
SD1.5 / SDXL / FLUX.1 Fill (+ FLUX.2 через свой template?). Всё остальное
(Qwen-Image, MiniMax и пр.) в список не попадает.

Вопросы к юзеру:
1. Какие конкретно модели должны работать (имена из ~/.local/share/comfyui/models)?
2. Ожидание: (а) любой чекпоинт этого же семейства должен appearing в списке,
   или (б) поддержка новых семейств (Qwen-Image и т.п.) как новых templates?

## User clarification (2026-12-20)

- **FLUX.2 [klein]** — одна из дефолтных хороших моделей OpenFill. Юзер удалил её
  НЕ из окна плагина (с диска); при повторной загрузке перестала работать —
  подтянулись не все зависимости.
- **qwen-image-2.1** — установлен в системном ComfyUI со всеми дополнительными
  зависимостями; OpenFill их не видит. У OpenFill своя версия модели — дубль.
- Список моделей в окне плагина («INSTALLED»: FLUX.2 klein 11.6 GB, BiRefNet,
  MAT, RealVisXL, zavychromaxl «your file», Fooocus patch) — каталог OpenFill,
  непонятный юзеру; ни разу не получилось использовать модели из
  `~/.local/share/comfyui/models/` через плагин, были ошибки в окне.
- Отчёт об ошибках при загрузке моделей — позже (нужно выгрузить LLM из памяти).

## Сужение тикета

Модели видны backend'у (shared-model-paths.yaml), но каталог OpenFill:
(а) знает только семейства SD1.5/SDXL/FLUX.1 Fill (+FLUX.2 klein свой);
(б) не видит custom-node-зависимости чужого ComfyUI (qwen-image-2.1);
(в) свои загрузки (FLUX.2 klein) хрупкие при удалении с диска вне плагина.
