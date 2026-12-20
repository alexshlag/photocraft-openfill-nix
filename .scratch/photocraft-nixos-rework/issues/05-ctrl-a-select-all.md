# 05 — Ctrl+A в промпте не выделяет весь текст

Status: done

## Symptom (user, 2026-12-20)

В поле промпта OpenFill: `Ctrl+C` и `Ctrl+V` работают штатно (после фикса 03),
а `Ctrl+A` **не выделяет весь текст**, а возвращает курсор в начало **строки**
(даже не начала текста).

## Diagnosis

`_layout_shortcut` (ui.py) покрывает только `\x03` (Ctrl+C → `<<Copy>>`) и
`\x16` (Ctrl+V → `<<Paste>>`). `Ctrl+A` под любой раскладкой = `event.char ==
"\x01"` — не покрыт, и событие уходит Tk-овскому class-биндингу Text, где
`<Control-a>` — emacs-биндинг «beginning of line». Отсюда «курсор в начало
строки» — ровно его поведение.

## Fix sketch

В `_layout_shortcut` добавить `\x01`: выделить всё (`tag_add("sel", "1.0",
"end-1c")`, курсор — как будет удобно, обычно end) и `return "break"`, чтобы
emacs-биндинг не сработал. Раскладко-независимо (тот же приём, что у \x03/\x16).
Тест: source-guard + живой Tk (tag_ncharranges / sel range).

## Acceptance

- Ctrl+A выделяет весь промпт при любой раскладке.
- Выделение копируется Ctrl+C (парная проверка).
## Fix + verification (2026-12-20)

- `ui.py::_layout_shortcut`: ветка `event.char == "\x01"` → `tag_add("sel","1.0","end-1c")`,
  insert на end-1c, `return "break"` (гасит emacs-биндинг `<Control-a>`).
- Тесты tests_paste: source-guard (биндинг <KeyPress> + \x01 + tag_add) и live
  `test_zz_ctrl_a_selects_all_then_copies` (сортируется последней намеренно:
  `<<Copy>>` делает Text-виджет X-владельцем selection'а, и xwayland-satellite
  отдаёт этого владельца следующим X-side чтениям → стaryj текст; wl-paste
  добавляет trailing \n). 14/14.
- Живьём: фокус бокса, `xdotool key ctrl+a` → весь текст «fva» выделен
  (screenshot 21-10-41).
