from typing import Callable

from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image
from kivy.uix.scrollview import ScrollView
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.button import MDFlatButton
from kivymd.uix.card import MDCard
from kivymd.uix.label import MDLabel
from kivymd.uix.screen import MDScreen

from engine import HabitEngine
from modes.impulse import get_impulse_background
from modes.resonance import get_resonance_status
from ui.theme import RGBA_PALETTE, TEXT_MUTED, TEXT_PRIMARY, status_rgba

SECTION_TITLES = {
    "impulse": "Импульс",
    "reactor": "Реактор",
    "resonance": "Резонанс",
}

REACTOR_MODES = (
    "Цепная реакция",
    "Прецессия",
    "Период полураспада",
    "Точка кипения",
)


class SectionScreen(MDScreen):
    def __init__(
        self,
        engine: HabitEngine,
        section_key: str,
        on_back: Callable[[], None],
        **kwargs: object,
    ) -> None:
        super().__init__(name=section_key, **kwargs)
        self.engine = engine
        self.section_key = section_key
        self.md_bg_color = RGBA_PALETTE["background"]

        wrapper = FloatLayout()
        if section_key == "impulse":
            bg_path = get_impulse_background(self.engine.storage.load_profile())
            wrapper.add_widget(
                Image(
                    source=str(bg_path),
                    allow_stretch=True,
                    keep_ratio=False,
                    opacity=0.28,
                )
            )

        root = MDBoxLayout(orientation="vertical", padding=16, spacing=12)
        header = MDBoxLayout(orientation="horizontal", size_hint_y=None, height=48, spacing=8)
        header.add_widget(
            MDFlatButton(
                text="На главную",
                theme_text_color="Custom",
                text_color=RGBA_PALETTE["accent"],
                on_release=lambda _widget: on_back(),
            )
        )
        header.add_widget(
            MDLabel(
                text=SECTION_TITLES[section_key],
                theme_text_color="Custom",
                text_color=TEXT_PRIMARY,
            )
        )
        root.add_widget(header)

        self.content_box = MDBoxLayout(orientation="vertical", spacing=8, size_hint_y=None)
        self.content_box.bind(minimum_height=self.content_box.setter("height"))
        scroll = ScrollView()
        scroll.add_widget(self.content_box)
        root.add_widget(scroll)

        wrapper.add_widget(root)
        self.add_widget(wrapper)
        self.refresh()

    def refresh(self) -> None:
        self.content_box.clear_widgets()
        if self.section_key == "resonance":
            status = get_resonance_status()
            stub_card = MDCard(
                md_bg_color=RGBA_PALETTE["card"],
                line_color=RGBA_PALETTE["accent"],
                line_width=1.2,
                radius=[14],
                padding=16,
                size_hint_y=None,
                height=84,
            )
            stub_card.add_widget(
                MDLabel(
                    text=status.message,
                    halign="center",
                    theme_text_color="Custom",
                    text_color=TEXT_PRIMARY,
                )
            )
            self.content_box.add_widget(stub_card)
            return

        if self.section_key == "reactor":
            modes_row = MDBoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=40)
            for mode_title in REACTOR_MODES:
                modes_row.add_widget(
                    MDLabel(
                        text=mode_title,
                        halign="center",
                        theme_text_color="Custom",
                        text_color=RGBA_PALETTE["accent"],
                    )
                )
            self.content_box.add_widget(modes_row)

        summary = self.engine.summarize_state()
        completed_ids = summary["completed_ids"]
        quantum_leap_ids = summary["quantum_leap_ids"]
        for habit in self.engine.storage.list_habits(self.section_key):
            is_done = habit.id in completed_ids
            is_leap = habit.id in quantum_leap_ids
            card = MDCard(
                md_bg_color=status_rgba("done" if is_done else "pending", quantum_leap=is_leap),
                line_color=RGBA_PALETTE["accent"] if is_leap else (0, 0, 0, 0),
                line_width=1.5 if is_leap else 0,
                radius=[12],
                padding=12,
                size_hint_y=None,
                height=64,
            )
            card.add_widget(
                MDLabel(
                    text=habit.title,
                    theme_text_color="Custom",
                    text_color=TEXT_MUTED if is_done else TEXT_PRIMARY,
                )
            )
            self.content_box.add_widget(card)
