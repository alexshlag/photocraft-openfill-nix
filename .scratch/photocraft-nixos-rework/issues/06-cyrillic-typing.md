# 06 — Промпт-бокс: кириллица не печатается (вставка работает)

Status: done

## Symptom (user, 2026-12-20)

PromptBox OpenFill: из клипборда принимает (включая кириллицу), а **печать** в
русской раскладке не даёт кириллицу — только латиница. Остальные приложения
(Firefox/DMS, Wayland-native) печатают по-русски нормально в обеих раскладках.

## Evidence

- Вставка: `<<Paste>>` → CLIPBOARD → `Text.insert` — layout-independent → работает.
- Печать: KeyPress → X-кейкамп → XLookupString → Tk insert.
- `setxkbmap -query` (DISPLAY=:0, xwayland-satellite) до вмешательства:
  **layout: us, одна группа**. locale1: `X11 Layout: ru`, LANG=ru_UA.UTF-8.
- `~/.config/niri/config.kdl` строки 16–17: `layout "us,ru"` +
  `options "grp:win_space_toggle,..."` — **активны** (закомментированы только
  explanatory-строки вокруг; первоначальная гипотеза «блок закомментирован»
  была ошибкой чтения grep-окна). Сит = us,ru, переключение win+space.
- XTEST-зонд (`xdotool key f v a`) после `setxkbmap us,ru`: «fva» — XTEST
  group-биты не несёт, зонд про группы не решающий.
- **Отладочный биндинг `<KeyPress>` в PromptBox** (пишет keysym/char/state в
  `/tmp/promptbox-keys.log`), живая физическая клавиатура:
  - русская раскладка: `keysym='Cyrillic_ef' char='' state=8208`
  - шифт+буква: `keysym='Cyrillic_GHE' char='' state=8209` (бит 0 = Shift)
  - латиница: `keysym='f' char='f' state=16`
  - шифт+пунктуация: `keysym=',' char=',' state=8209` — char приходит нативно.
- То есть: keysym доходит **правильный** (кириллический), но **`char` пустой**
  → class-биндинг Text вставляет пустую строку → «печатаются только латиница»
  (латинские keysym'ы в таблице Tk есть, char вычисляется).

## Root cause (не наше открытие — тикет Tk)

- В **Tk-шном `xlib/X11/keysymdef.h`** кириллические keysym'ы названы с
  заглавной (`XK_Cyrillic_GHE_bar 0x1000492`, …), в XKB-шном — строчной
  (`cyrillic_ef`). xwayland-satellite форвардит keysym, Tk называет его своим
  именем (`Cyrillic_ef`, с шифтом — `Cyrillic_EF`), а вычисление char у
  нашего (старого) Tk по такому имени/keysym'у не срабатывает → `char=''`.
- Апстрим: **Tk ticket 701d8f89** «bindings and %K do not work with a non-Latin
  keyboard layout on X11» (serhiy.storchaka, 2026-09-17), **Fixed 2026-10-20**
  (jan.nijtmans, branch `x11-nonlatin-shortcuts`, commit `b052917bd2`):
  TkpGetKeySym() искал keysym в первой XKB-группе и возвращал латинскую букву;
  после фикса события репортят корректный `Cyrillic_ve`.
- Наш Tk (в бинарнике PhotoCraft 0.23.1) старее фикса → char пустой.
- Группа/кейкамп X-стороны ни при чём: keysym приходит правильный ещё до Tk.

## Fix (app-side, `openfill_photocraft/ui.py`, PromptBox)

- Статическая карта `CYRILLIC` (33 имени → буква, ЙЦУКЕН-порядок X-таблицы).
- В `_key`, до placeholder-ветки: если `not event.char and event.keysym` и
  `"c" + keysym[1:].lower()` есть в карте (satellite/Tk капитализируют имя,
  с шифтом — и хвост) → `_clear_placeholder()`, `text.insert`, при
  `state & 0x1` верхний регистр, `return "break"`.
- Guard `not event.char` делает фикс **no-op** на Tk с исправленным char —
  когда PhotoCraft обновит Tk, карту можно удалить.

## Tests

- `tests_paste/test_paste.py::LiveTkTest::test_cyrillic_keysym_inserts_char`:
  `Cyrillic_ef`+`Cyrillic_yeru`(state=1)+`Cyrillic_EF`(state=1) → «фЫФ»;
  латинский keysym с char не дублируется. Suite: **15/15 OK**.

## Verification

- Юнит: 15/15.
- Живьём (физическая клавиатура, user): строчная кириллица печатается
  («привет, qwen4! пока могу печатать только строчные буквы…»); шифт+пунктуация
  работала и до фикса (char нативный); шифт+буквы — после фикса `.lower()`
  (подтверждение юзера — последний шаг закрытия).
- wtype-зонд до X-окна не доехал (satellite не форвардит Wayland-клавиши в это
  X-окно) — живой путь проверяется только физической клавиатурой.

## Acceptance

- [x] Русская раскладка печатает строчные кириллические буквы.
- [x] Шифт+буква печатает заглавную (`state & 0x1`).
- [x] Финальное живое подтверждение Shift-буквы юзером («ЕСТЬ ШИФТ!»).
- [x] Вставка (кириллица+латиница) не сломана: tests_paste 15/15.
- [x] Зонд-биндинг удалён после подтверждения (тот же прогон сюитов).
