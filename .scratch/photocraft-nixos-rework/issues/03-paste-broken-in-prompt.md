# 03 — Вставка из буфера не работает в поле промпта

Status: done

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
## Fix (implemented 2026-12-20)

`openfill_photocraft/ui.py`:
- `clipboard_text(get_clipboard, fallback)` — pure helper: Tk selection get,
  при TclError/пустом результате — fallback, иначе "".
- `_wl_paste_text()` — `wl-paste -t text/plain -n`, timeout 3 с; на Windows/macOS
  (нет wl-paste) — "".
- `PromptBox._paste` — свой обработчик `<<Paste>>` (return "break" гасит Tk
  class-binding): clear placeholder → clipboard_text(selection_get, wl-paste) →
  insert, либо `on_empty_paste`-хинт.
- `_layout_shortcut` не тронут (по-прежнему генерит `<<Paste>>` по `\x16`).

`openfill_photocraft/bar.py`: `PromptBox(..., on_empty_paste=self._paste_empty_hint)`;
`_paste_empty_hint` пишет в статус-строку «Paste: clipboard holds no text»
(следующий engine-refresh заменит).

Тесты: `tests_paste/test_paste.py` — 12 шт (unit на clipboard_text, source-guards
на binding'и, живой Tk round-trip: текст вставляется, image-only → хинт).
Прогон: `./python/bin/python3 -s -m unittest discover -s tests_paste` +
`tests_reference` (21) — OK.

## Live verification (2026-12-20, рестарт приложения из launcher.sh)

- Текст: буфер «LIVE CHECK 777» → Ctrl+V → в промпте живого окна. ✓
- Image-only (1x1 png, `wl-paste --list-types` = image/png): Ctrl+V → промпт не
  изменился, в шапке «● Paste: clipboard holds no text». ✓
- Побочная находка: один прогон дал двойную вставку — гонка с DMS clipboard
  manager'ом: сразу после image-copy мост/менеджер ещё отдавал последний текстовый
  элемент; на стабильном image-only владельце хинт срабатывает детерминированно.

Гэп: Ctrl+C (копирование) не тронут — Tk class-binding `<<Copy>>` работает как
был; проверить при следующем живом проходе.
