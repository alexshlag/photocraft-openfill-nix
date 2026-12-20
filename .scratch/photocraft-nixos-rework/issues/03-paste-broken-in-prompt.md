# 03 — Вставка из буфера не работает в поле промпта

Status: ready-for-agent

## Diagnosis (live, 2026-12-20, niri 26.04 + xwayland-satellite + DMS clipboard)

Методика: `wl-copy` / `xdotool` (nix shell) + `niri msg action screenshot-window`;
панель = X11 Tk через xwayland-satellite (клиент 400x410; X-координаты != niri-координаты —
кликать через X-абсолют окна).

**Путь вставки живой на обеих раскладках**: `<KeyPress>` → `_layout_shortcut` (ui.py:~1013,
`event.char == \x16` → `event_generate(<<Paste>>)`) → Tk CLIPBOARD selection get → вставка.
Голые XTEST-клавиши (и paste, и обычные буквы) доходят до Text-виджета; X-фокус после клика
на панели верный (проверено `xdotool getwindowfocus`).

**Два независимых источника «не работает»:**

1. **Задержка буферного моста.** После смены владельца буфера (wl-copy, или DMS clipboard
   manager подхватил элемент) первый CLIPBOARD text-запрос через xwayland-satellite идёт
   1–3 с. Копируешь → сразу Ctrl+V → кажется, что ничего не происходит (вставка может
   прийти с опозданием или потеряться). В автотестах все «провалы» до 2-секундного settle
   оказались этим.
2. **Image-only буфер — тихий no-op (воспроизведён начисто).** Если владелец буфера отдаёт
   только `image/png` (юзер недавно копировал скриншот; DMS clipboard history держит
   картинку как текущую), Tk `<<Paste>>` просит text target, owner его не даёт →
   **ничего не вставляется, ни ошибки, ни лога**. Проверено: буфер=image, 2с settle,
   клик, Ctrl+V, 3с ожидание, скриншот — текст не изменился.

Раскладка ни при чём: rufix-патч работает; «ломается и на английской» = эти две причины.

## Candidate fixes (обсудить)

- **App-side (PromptBox):** свой обработчик `<<Paste>>` поверх Tk-встроенного:
  `selection get -selection CLIPBOARD` в try/except; при провале — fallback
  `wl-paste -t text/plain` (subprocess, timeout) и вставка его вывода; если и он пуст —
  статус-подсказка в панели («в буфере нет текста»). Всё ложится в `_layout_shortcut`.
- **DMS-side:** выбирать текстовую запись из clipboard history — обходит, но не чинит.
- Задержку моста (1) в приложении не вылечить — она ниже Tk; лечится только терпением/повтором.

## Repro (для регресса)

```sh
printf 'МАРКЕР' | wl-copy && sleep 2          # текст → вставляется
wl-copy -t image/png < img.png && sleep 2     # картинка → silent no-op (баг)
# затем: focus окна панели, клик в промпт, Ctrl+V, wait 3s, screenshot
```

## Acceptance

- Ctrl+V вставляет текст при любой раскладке (latin + cyrillic).
- Ctrl+C копирует выделение.
- Пустой/не-текстовый буфер даёт заметную реакцию (hint или fallback), а не тишину.
- Regression-тест или smoke-заметка, что binding живёт в коде пакета.

## Comments

- 2026-12-20: live-диагностика проведена (см. выше). Побочные находки: панель —
  `tk.Tk(className="OpenFill")` + pill-Toplevel 236x61; после разворота App ID
  меняется «Toplevel» → «Openfill»; `xdotool mousemove --sync` под satellite виснет
  (warp-events), использовать обычный mousemove; backend-статус в панели一度 переключился
  в «Stopped: Generate restarts it» — проверить отдельно (тикет 01/ComfyUI?).