# 04 — Окно не закрепляется за экраном, всегда на активном

Status: ready-for-agent

## Problem

Окно PhotoCraft (+ панель OpenFill) не привязано к конкретному монитору —
всегда появляется на активном экране. Мелочь, но мешает при работе с
несколькими мониторами.

## Context

- Панель OpenFill — Tk (toplevel), привязывается к PhotoCraft через
  bridge/service; позиционирование, вероятно, в `openfill_photocraft/`
  (panels.py / bar.py / __main__.py) и/или в самом PhotoCraft
  (системный бинарь, wmclass `ai.storyteller.photocraft`).
- Возможные пути: сохранение геометрии окна (XdgSettings / конфиг
  openfill-photocraft), window-manager rules, или аргументы позиции.
- Сначала исследовать: чьё это окно (PhotoCraft main vs Tk-панель) и
  какой WM/DE в системе — от этого зависит, фиксится ли это в приложении
  или в конфиге WM.

## Findings (live, 2026-12-20)

Стек: **niri 26.04 + DankMaterialShell + xwayland-satellite**, один монитор
1920x1080 (мульти-мониторное поведение пока не воспроизведено — нужен тест
на двух экранах).

Окна (niri msg windows):
- PhotoCraft main: App ID `ai.storyteller.photocraft`, tiled, WS1.
- Панель: **два окна от одного PID (python companion)**:
  - pill (свёрнутая полоска 236x61): App ID `Toplevel`, floating, borderless-chip;
  - развёрнутая панель 400x435: App ID `Openfill` (от `tk.Tk(className="OpenFill")`),
    floating, topmost до tether.
- Позиция пилла менялась между замерами (1673,520 → 1658,165) — его якорит
  `tether.Tether` к PhotoCraft (`bar.py` `_anchor()`, prefs `pill_off` в
  `~/.config/openfill-photocraft/bar.json`), т.е. позиция относительная,
  а не абсолютная.

Ключевые facts для фикса:
- Niri **поддерживает `open-on-output`** (строка есть в бинарнике 26.04) —
  window-rule можно прибить панель к нужному output'у.
- Конфиг: `~/.config/niri/config.kdl` (default + includes), DMS-правила в
  `~/.config/niri/dms/windowrules.kdl` («do not edit manually» — DMS их
  перезаписывает; своё правило лучше в config.kdl после include, либо через
  DMS UI).
- App ID панели различается у pill (`Toplevel`) и expanded (`Openfill`) —
  правило должно матчить оба (title="OpenFill" покрывает оба).
- Альтернатива/дополнение: tether-якорь уже тянет панель к PhotoCraft —
  если главное окно PhotoCraft pinned на output, может помочь и фиксация
  главного окна.

## Открытые вопросы (нужен мульти-монитор)

1. Поведение на двух экранах: панель/пилл появляются на focus-output или
   на output главного окна PhotoCraft?
2. Что именно раздражает юзера: пилл, развёрнутая панель, или и то и то?
3. Желаемое поведение: «всегда на output X» (open-on-output) или «на том же,
   где было в прошлый раз» (сохранение геометрии — дороже)?

## Acceptance

- Окно открывается на том же мониторе, где было в прошлый раз (или на
  заданном), при старте через launcher.
## User answers (2026-12-20)

1. PhotoCraft main остаётся в своём окне — корректно. Плавающее окно плагина —
   **всегда на активном** экране/окне: при переключении на другое приложение
   (окно) в niri оно геометрически остаётся в том же месте физического экрана
   и не скрывается (условно — на том «экране», где было запущено/расположено).
2. Pill и expanded-панель — для пользователя **одна сущность**; правило должно
   покрывать оба состояния.
3. Желаемое поведение: **окно плагина остаётся там, где его оставил пользователь** —
   на том месте и на том «экране» (niri: бесконечная горизонтальная прокрутка).

## Fix direction

Целевое поведение = позиционное постоянство, а не open-on-output-константа:
- Вариант A (niri): window-rule по title="OpenFill" (покрывает pill и панель) —
  что даёт niri для floating-окон при смене focus/workspace; проверить, не
  переприсваивает ли niri floating-окно активному output'у.
- Вариант B (приложение): tether/`_anchor()` в bar.py переприсваивает пилл к
  PhotoCraft при focus/unmap-событиях — возможно, именно оно «таскает» окно.
  Проверить bar.py: `_unmapped`, `_anchor`, tether.Tether, prefs `pill_off`.
- Проверка на живую: расставить панель на workspace/output A, сфокусировать
  окно на B, наблюдать; затем переместить панель руками и повторить.
