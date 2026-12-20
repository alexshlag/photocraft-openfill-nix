# 03 — Вставка из буфера не работает в поле промпта

Status: needs-triage

## Problem

Ctrl+V (и, по-хорошему, Ctrl+C) в поле промпта Tk-панели OpenFill не
вставляет из буфера обмена. Замечено **не только на русской раскладке,
но и на английской** — то есть рufix-патч
(`OpenFill/openfill_photocraft-ui.py.BAK-rufix`, handler по `event.char`
в `ui.py`) либо не покрыт, либо конфликтует, либо вставка ломается на
другом пути (widget, focus, display selection).

## Context

- Промпт: `tk.Text` с placeholder и `<<Paste>>` binding, обычно в классе
  вроде `PromptBox` в `openfill_photocraft/ui.py`.
- rufix добавлял `_layout_shortcut`, возвращающий `<<Copy>>`/`<<Paste>>`
  по control-символу из `event.char` — проверить, что binding реально
  зарегистрирован на том widget'е, и что он не проглатывает event.
- Browser-fallback панель (web.py) неAffected по описанию rufix — можно
  использовать как эталон поведения.
- Проверить и Ctrl+X, и middle-click paste (Primary selection) — Tk
  history этого не делает, возможно нужен явный binding.

## Acceptance

- Ctrl+V вставляет текст из буфера при любой раскладке (latin + cyrillic).
- Ctrl+C копирует выделение.
- Regression-тест или smoke-заметка, что binding живёт в коде пакета.