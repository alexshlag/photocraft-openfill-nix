# 04 — Окно не закрепляется за экраном, всегда на активном

Status: needs-triage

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
  openfill-photocraft), window-manager rules (например, через
  `~/.config/nixos` / Hyprland-rules / wmname), или аргументы позиции.
- Сначала исследовать: чьё это окно (PhotoCraft main vs Tk-панель) и
  какой WM/DE в системе — от этого зависит, фиксится ли это в приложении
  или в конфиге WM.

## Acceptance

- Окно открывается на том же мониторе, где было в прошлый раз (или на
  заданном), при старте через launcher.