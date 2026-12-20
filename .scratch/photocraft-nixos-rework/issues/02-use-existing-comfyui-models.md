# 02 — Видеть модели, уже загруженные в системный ComfyUI

Status: done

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

## Отчёт юзера (2026-12-20) и разбор

Позитив: сервер управляется из OpenFill; пробованные модели грузятся и работают.
Проблемы: (1) модели не удаляются из UI; (2) модели из
`~/.local/share/comfyui/models/` не видны в списке.

### Проблема 1 — удаление подавлялось guard'ом shared models (fixed)

`openfill.log`: 8× WARNING `not deleting ...: it is in another ComfyUI's models
folder`, `task ...-remove done: removed 0 file(s)`. Причина:
`supervisor._remove` → `_is_shared` → `shared_models.blocked(path, guard_roots(shared), own)`;
разблокировка предписана только когда **own внутри** shared root (кейс `C:\AI`).
После shim'а own = `/home/andrew/ComfyUI-System/models` (realpath) — **родитель**
shared root `~/.local/share/comfyui/models` → все файлы «чужие» → удаление молча
подавлено.

Фикс: `shared_models = ""` в `config.json` — после shim'а own и пользовательский
каталог совпадают по содержимому, настройка избыточна. Живой тест: ручной task-файл
`tasks/<id>-removetest.json` (`{"type": "remove", "files": [...]}`) →
`removed 1 file(s)` (MAT). Юзер удалил остальное из UI — «удаление работает».

### Проблема 2 — classify знал 3 семейства (fixed для Qwen)

`local_models.classify()` распознавал только flux-fill / sdxl / sd15-inpaint;
всё остальное → skip `not an SD 1.5, SDXL or FLUX.1 Fill model`. Шаблон qwen
(однопоточный MMDiT): `txt_in.in_layer.weight` + `transformer_blocks.0.attn.to_q.weight`
(в файле юзера: int8 `weight_scale`, hidden 4096).

Правки `openfill/local_models.py`:
- ветка classify `qwen-edit` (до проверки conv_in);
- `TEMPLATES[("qwen-edit", .safetensors|.gguf)] = "qwen-image-edit-2511-gguf-q4"`;
- `FAMILY_NAMES`, `FAMILY_FOLDERS["qwen-edit"] = (diffusion_models, unet, gguf)`
  (KeyError здесь убивает весь scan — with_local глотает исключение);
- `FOLDERS += "gguf"`;
- сообщение «not an SD 1.5, SDXL, FLUX.1 Fill or Qwen-Image-Edit model».

Тесты `tests_local/test_local_models.py` — 10/10 (classify-кейсы, wiring-guard
всей таблицы families/templates/folders, живой header юзерова qwen-файла).

### Ловушка кэша (важно при отладке)

`local-models.json` в profile-каталоге кэширует вердикт по `rel|stamp`,
stamp = `size:mtime`. `mv` сохраняет mtime → **cache hit со старым вердиктом**,
classify заново не звался. После правок кода скана кэш удалять:
`rm ~/.config/openfill-photocraft/openfill/local-models.json`.

### Что осталось за кадром

- **RealVisXL** виден не через local-scan, а через свой bundled entry: dest
  bundled `realvisxl-v5` совпадает с именем файла юзера → `known` в scan()
  пропускает его, статус считается по bundled entry.
- **Qwen в dropdown не показан** (и так должно быть): `runnable_installed` /
  `install_status` отсекают entry по отсутствующим компаньонам
  (`text_encoders/qwen_2.5_vl_7b_fp8_scaled`, `vae/qwen_image_vae`). В
  «Manage models» qwen виден как partial; после установки компаньонов
  (или ручного скачивания двух файлов) появится в dropdown. Проверено harness:
  `installed: False`, missing-файлы = оба компаньона.
- **minimax_h3_ref2va** — видео-модель, юзеру в плагине не нужна. Закрыто.

## Раунд 2: компаньоны и мёртвая кнопка Download (2026-12-20 вечер)

Юзер: qwen появилась в списке **скачивания** (несмотря на «уже скачана»),
Download не начинает, в Installed и в dropdown её нет; суб-модели в папке есть.

- Лог: `task …-download error: ValueError: 'diffusion_models/qwen-image-2.1-UC-int8_convrot.safetensors'
  is already there (found in place) and is never downloaded` — `checked_download_files`
  ронял весь task на main-файле локального entry (url="" → guard).
  **Фикс supervisor.py**: `if spec.root or not spec.url: continue` (skip, не raise).
- Компаньоны: `COMPANION_KINDS` знал только flux_fill → у qwen-шаблона kind=None →
  компаньоны оставались template-dest (`qwen_2.5_vl_7b_fp8_scaled`, `qwen_image_vae`),
  которых в папке нет → status missing → entry в секции available с Download.
  **Фикс**: kinds `("qwen_edit","clip1")→qwen_text_encoder`, `("qwen_edit","vae")→qwen_vae`
  в COMPANION_KINDS + ветки в `compatible()`:
  - qwen_vae: имя «qwen»+«vae», заголовок проходит общий гейт 768;
  - qwen_text_encoder: имя «qwen» + метка (vl/i2i/text/encoder), не minimax, не vae;
    заголовок: 2-d tensor с vocab ≥150000 и шириной (2048…8192)
    (реальные: qwen3vl_8b → [151936,4096]; qwen3.5_9b_i2i → [248320,4096]).
- Harness: installed True, clip1 → qwen3vl_8b_int8_convrot, vae → qwen_image_2.1_vae_bf16,
  runnable в fill dropdown True. Живой dropdown: «Your model files → qwen-image-2.1-UC-int8_convrot (…)».
- Тесты tests_local: 14/14 (temp-safetensors заголовки для compatible()).

Открытый вопрос юзеру: какой текстовый энкодер грузит его рабочий workflow
для qwen-image-2.1 — `qwen3vl_8b_int8_convrot` (выбран по близости размера
к каталожному 2.5-VL) или `qwen3.5_9b_qwen_image_2.1_pe_i2i.int8_convrot`
(в имени буквально image_2.1)? Если второй — нужен tie-break в пользу
i2i-имён при main-файле семейства 2.x.

## Где хранится список моделей (ответ юзеру)

1. `OpenFill/openfill-photocraft-0.2.7/models/catalog.json` — базовый (bundled)
   каталог: id, family/arch, files (dest+url+sha256), requires_nodes/models,
   capabilities, tier. Plain JSON в пакете → редактируем в теории, но живёт
   в версии пакета и перезапишется при обновлении.
2. Local-scan (`local_models.with_local`) — записи «your file» для распознанных
   файлов в models_root/shared roots; не хранятся, вычисляются при каждом
   обновлении каталога (кэш заголовков local-models.json).
3. Profile-состояние `~/.config/openfill-photocraft/openfill/`: config.json
   (active_model, hidden_models, extra_server_args), shared-model-paths.yaml,
   local-models.json, tasks/.
Итого: полу-фиксированный — базовый список привязан к версии пакета (данные),
локальные добавляются динамически.

## Acceptance — статус

- zavychromaxl_v80 (SDXL, your file) выбирается в панели и генерит ✓ (отчёт юзера).
- Удаление из UI работает ✓ (тест task-файлом + юзер).
- Qwen-Image-Edit распознаётся и виден в Manage models ✓; в dropdown — после
  компаньонов.
- minimax — открытый follow-up (см. выше).

## Подтверждение юзера (2026-12-20, вечер)

- qwen-image-2.1-UC-int8_convrot **работает** в PhotoCraft через OpenFill.
- Рабочий энкодер его workflow — `qwen3vl_8b_int8_convrot` (то, что выбрал
  resolve_companion). Tie-break не нужен.

## «Пропisać навсегда» — нужен ли entry в catalog.json? (разбор)

**Нет.** Поддержка уже живёт в пакете на двух уровнях:
- код `openfill/local_models.py` (classify-ветка qwen-edit, TEMPLATES,
  COMPANION_KINDS/compatible) — из него local-scan порождает entry из файлов
  юзера при каждом обновлении каталога;
- `models/catalog.json` — template `qwen-image-edit-2511-gguf-q4`, с которого
  entry копирует settings/workflow/companions (template там уже есть).

Ручной entry в catalog.json (files с dest = пути юзера, url="" optional) дал бы
только: стабильный читаемый id вместо hash (`local-4bfacc81a687`), своё
tier/license и попадание в Recommendations (снять OPT_IN). Функционально
ничего не добавляет: scan-skip по `known` dest убрал бы дубль, install_status
и так satisfied.

Настоящий риск «навсегда» — **обновление пакета**: и `openfill/` (код), и
`models/catalog.json` живут в одном каталоге пакета и перезаписываются
вместе. Защита одна — git-репозиторий + REFERENCE-PATCH-NOTES (diff/re-apply
по обновлению) либо upstream-патч к авторам OpenFill.
