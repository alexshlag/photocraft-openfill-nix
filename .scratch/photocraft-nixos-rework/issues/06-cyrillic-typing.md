# 06 — Промпт-бокс: кириллица не печатается (вставка работает)

Status: ready-for-agent

## Symptom (user, 2026-12-20)

PromptBox OpenFill: из клипборда принимает (включая кириллицу), а **печать** в
русской раскладке не даёт кириллицу — только латиница. Остальные приложения
(Firefox/DMS, Wayland-native) печатают по-русски нормально.

## Evidence

- Вставка: `<<Paste>>` → CLIPBOARD → `Text.insert` — layout-independent → работает.
- Печать: KeyPress → X-кейкамп → XLookupString → Tk insert.
- `setxkbmap -query` (DISPLAY=:0, xwayland-satellite): **layout: us, одна группа**.
- locale1: `X11 Layout: ru`, LANG=ru_UA.UTF-8; xkb-блок в `~/.config/niri/config.kdl`
  **закомментирован** → niri берёт xkb из locale1.
- Живой зонд: `setxkbmap -layout us,ru -option grp:alt_shift_toggle` + XTEST
  f/v/a → в боксе «fva». XTEST group-биты не несёт, зонд про группы не
  решающий, но подтверждает: X-сторона резолвит через группу us.
- Гипотеза: X-кейкамп satellite одногрупповой (или group-state не форвардится
  из Wayland-событий) → все X-клиенты (PhotoCraft — Tk) видят группу 0 = us
  независимо от группы niri; Wayland-native клиенты видят keysym'ы сита.

## Fix directions

1. Раскомментировать xkb-блок niri (`layout "us,ru"`, `options "grp:win_space_toggle,..."`)
   → niri перечитывает конфиг на лету; проверить группы сита.
2. Проверить, синхронизирует ли xwayland-satellite X-кейкамп с состоянием сита
   и форвардит ли group-state (версия/чangelog).
3. Проверка **физической** клавиатуры: переключить группу, напечатать «фыва».
   XTEST не годится (нет group-битов).
4. Если satellite не форвардит группы: грубый вариант — setxkbmap на :0 при
   старте; точный — зависит от п.2.

## Acceptance

- Группа ru → в PromptBox кириллица; группа us → латиница; вставка не сломана.
