from typing import Callable, Optional

from kivy.uix.scrollview import ScrollView
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.button import MDFlatButton
from kivymd.uix.card import MDCard
from kivymd.uix.label import MDLabel
from kivymd.uix.screen import MDScreen

from engine import HabitEngine
from ui.theme import RGBA_PALETTE, TEXT_MUTED, TEXT_PRIMARY, status_rgba

SECTIONS = (
    ("impulse", "Импульс"),
    ("reactor", "Реактор"),
    ("resonance", "Резонанс"),
)


class HomeScreen(MDScreen):
    def __init__(
        self,
        engine: HabitEngine,
        on_open_section: Callable[[str], None],
        on_open_form: Optional[Callable[[], None]] = None,
        on_open_settings: Optional[Callable[[], None]] = None,
        **kwargs: object,
    ) -> None:
        super().__init__(name="home", **kwargs)
        self.engine = engine
        self.on_open_section = on_open_section
        self.md_bg_color = RGBA_PALETTE["background"]

        root = MDBoxLayout(orientation="vertical", padding=16, spacing=12)
        tiles_row = MDBoxLayout(orientation="horizontal", spacing=10, size_hint_y=None, height=84)
        for section_key, title in SECTIONS:
            tile = MDCard(
                md_bg_color=RGBA_PALETTE["card"],
                line_color=RGBA_PALETTE["accent"],
                line_width=1.2,
                radius=[14],
                padding=12,
                on_release=lambda _widget, key=section_key: self.on_open_section(key),
            )
            tile.add_widget(MDLabel(text=title, halign="center", theme_text_color="Custom", text_color=TEXT_PRIMARY))
            tiles_row.add_widget(tile)

        actions_row = MDBoxLayout(orientation="horizontal", spacing=8, size_hint_y=None, height=40)
        if on_open_form is not None:
            actions_row.add_widget(
                MDFlatButton(
                    text="Новая привычка",
                    theme_text_color="Custom",
                    text_color=RGBA_PALETTE["accent"],
                    on_release=lambda _widget: on_open_form(),
                )
            )
        if on_open_settings is not None:
            actions_row.add_widget(
                MDFlatButton(
                    text="Настройки",
                    theme_text_color="Custom",
                    text_color=TEXT_PRIMARY,
                    on_release=lambda _widget: on_open_settings(),
                )
            )

        self.assistant_label = MDLabel(
            text="",
            size_hint_y=None,
            height=44,
            theme_text_color="Custom",
            text_color=RGBA_PALETTE["accent"],
        )
        self.calendar_box = MDBoxLayout(orientation="vertical", spacing=8, size_hint_y=None)
        self.calendar_box.bind(minimum_height=self.calendar_box.setter("height"))

        scroll = ScrollView()
        scroll.add_widget(self.calendar_box)

        root.add_widget(tiles_row)
        root.add_widget(actions_row)
        root.add_widget(self.assistant_label)
        root.add_widget(scroll)
        self.add_widget(root)
        self.refresh()

    def refresh(self) -> None:
        summary = self.engine.summarize_state()
        completed_ids = summary["completed_ids"]
        quantum_leap_ids = summary["quantum_leap_ids"]
        self.assistant_label.text = str(summary["assistant_message"])
        self.calendar_box.clear_widgets()

        for habit in self.engine.build_calendar_feed():
            is_done = habit.id in completed_ids
            is_leap = habit.id in quantum_leap_ids
            status = "done" if is_done else "pending"
            card = MDCard(
                md_bg_color=status_rgba(status, quantum_leap=is_leap),
                line_color=RGBA_PALETTE["accent"] if is_leap else (0, 0, 0, 0),
                line_width=1.5 if is_leap else 0,
                radius=[12],
                padding=12,
                size_hint_y=None,
                height=64,
            )
            time_caption = habit.scheduled_time.strftime("%H:%M") if habit.scheduled_time else "Весь день"
            card.add_widget(
                MDLabel(
                    text=habit.title,
                    theme_text_color="Custom",
                    text_color=TEXT_MUTED if is_done else TEXT_PRIMARY,
                )
            )
            card.add_widget(
                MDLabel(
                    text=time_caption,
                    halign="right",
                    size_hint_x=0.35,
                    theme_text_color="Custom",
                    text_color=TEXT_MUTED,
                )
            )
            self.calendar_box.add_widget(card)
