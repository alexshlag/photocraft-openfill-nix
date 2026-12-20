# rufix.md — Ctrl+C/V in the OpenFill prompt with a Russian layout

## Symptom

In the OpenFill for PhotoCraft Tk panel, the prompt ignores Ctrl+C/V when a Russian
(or another non-Latin) keyboard layout is active. With English the same shortcuts work.
The browser panel is unaffected.

## Cause

Tk binds these shortcuts to Latin keysyms (`<Control-Key-v>` and so on). A Cyrillic
layout reports keysym `??`, so Tk's binding never fires. The key event still carries
the layout-independent control character in `event.char`: `\x03` for C, `\x16` for V.

## Fix

Find the prompt's `tk.Text` in the OpenFill source: it is the multi-line Text with the
prompt placeholder and the `<<Paste>>` binding, usually wrapped in a small class
(e.g. `PromptBox`). Add a handler next to its existing key bindings:

```python
    def _layout_shortcut(self, event) -> str | None:
        """Ctrl+C/V with any keyboard layout."""
        if not event.state & 0x4:  # Control
            return None
        action = {
            "\x03": "<<Copy>>",   # C
            "\x16": "<<Paste>>",  # V
        }.get(event.char)
        if not action:
            return None
        self.text.event_generate(action)
        return "break"
```

Bind it in the class that owns the Text, next to the existing key binding:

    self.text.bind("<KeyPress>", self._layout_shortcut, add="+")

Use the real Text attribute or variable if the names differ. Keep the existing `_key`,
Enter, Shift+Enter and placeholder handlers; do not replace them.

The essence: detect Control in `event.state`, read the layout-independent control
character from `event.char`, generate Tk's own `<<Copy>>`/`<<Paste>>` event, and return
`"break"` so the normal binding does not run a second time. Do not bind `<Control-Key-v>`
or Cyrillic keysyms, and do not use keycodes: those are the approaches that fail.

The change loads on the next start. Back up the edited file; restore it to roll back.
