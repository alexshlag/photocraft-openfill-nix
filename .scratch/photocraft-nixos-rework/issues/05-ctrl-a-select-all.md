# 05 — Ctrl+A в промпте не выделяет весь текст

Status: ready-for-agent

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