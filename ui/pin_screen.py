from typing import Callable, Optional

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.button import MDFlatButton, MDRaisedButton
from kivymd.uix.gridlayout import MDGridLayout
from kivymd.uix.label import MDLabel
from kivymd.uix.screen import MDScreen

from config import PIN_LENGTH
from ui.theme import RGBA_PALETTE, TEXT_MUTED, TEXT_PRIMARY

KEY_ROWS = (
    "1",
    "2",
    "3",
    "4",
    "5",
    "6",
    "7",
    "8",
    "9",
    "C",
    "0",
    "<",
)


class PinScreen(MDScreen):
    def __init__(
        self,
        screen_name: str,
        title: str,
        verify_fn: Callable[[str], bool],
        on_success: Callable[[], None],
        on_cancel: Optional[Callable[[], None]] = None,
        **kwargs: object,
    ) -> None:
        super().__init__(name=screen_name, **kwargs)
        self.verify_fn = verify_fn
        self.on_success = on_success
        self.buffer = ""
        self.md_bg_color = RGBA_PALETTE["background"]

        root = MDBoxLayout(orientation="vertical", padding=24, spacing=16)
        root.add_widget(
            MDLabel(
                text=title,
                halign="center",
                size_hint_y=None,
                height=44,
                theme_text_color="Custom",
                text_color=TEXT_PRIMARY,
            )
        )
        self.dots_label = MDLabel(
            text="○ " * PIN_LENGTH,
            halign="center",
            size_hint_y=None,
            height=44,
            theme_text_color="Custom",
            text_color=RGBA_PALETTE["accent"],
        )
        self.error_label = MDLabel(
            text="",
            halign="center",
            size_hint_y=None,
            height=28,
            theme_text_color="Custom",
            text_color=TEXT_MUTED,
        )
        root.add_widget(self.dots_label)
        root.add_widget(self.error_label)

        keypad = MDGridLayout(cols=3, spacing=10, size_hint_y=None, height=280)
        for key in KEY_ROWS:
            keypad.add_widget(
                MDRaisedButton(
                    text=key,
                    md_bg_color=RGBA_PALETTE["card"],
                    text_color=TEXT_PRIMARY,
                    size_hint=(1, 1),
                    on_release=lambda _widget, value=key: self._on_key(value),
                )
            )
        root.add_widget(keypad)

        if on_cancel is not None:
            root.add_widget(
                MDFlatButton(
                    text="Назад",
                    pos_hint={"center_x": 0.5},
                    theme_text_color="Custom",
                    text_color=RGBA_PALETTE["accent"],
                    on_release=lambda _widget: on_cancel(),
                )
            )
        self.add_widget(root)

    def reset(self) -> None:
        self.buffer = ""
        self.error_label.text = ""
        self._render_dots()

    def _render_dots(self) -> None:
        filled = "● " * len(self.buffer)
        empty = "○ " * (PIN_LENGTH - len(self.buffer))
        self.dots_label.text = (filled + empty).strip()

    def _on_key(self, key: str) -> None:
        if key == "C":
            self.reset()
            return
        if key == "<":
            self.buffer = self.buffer[:-1]
            self.error_label.text = ""
            self._render_dots()
            return
        if len(self.buffer) >= PIN_LENGTH:
            return
        self.buffer += key
        self.error_label.text = ""
        self._render_dots()
        if len(self.buffer) == PIN_LENGTH:
            entered = self.buffer
            self.buffer = ""
            if self.verify_fn(entered):
                self._render_dots()
                self.on_success()
            else:
                self.error_label.text = "Неверный PIN"
                self._render_dots()
