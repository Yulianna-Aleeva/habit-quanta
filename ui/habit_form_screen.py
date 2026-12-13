from datetime import time
from typing import Callable, Optional

from kivy.uix.scrollview import ScrollView
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.button import MDFlatButton, MDRaisedButton
from kivymd.uix.label import MDLabel
from kivymd.uix.screen import MDScreen
from kivymd.uix.selectioncontrol import MDSwitch
from kivymd.uix.textfield import MDTextField

from engine import HabitEngine
from models import Habit, RecurrenceRule
from submodes.fluctuation import is_fluctuation_allowed
from ui.theme import RGBA_PALETTE, TEXT_PRIMARY

MODE_OPTIONS = (
    ("impulse", "impulse", "Импульс"),
    ("reactor", "chain_reaction", "Цепная реакция"),
    ("reactor", "precession", "Прецессия"),
    ("reactor", "half_life", "Период полураспада"),
    ("reactor", "boiling_point", "Точка кипения"),
)


def _parse_time(raw: str) -> Optional[time]:
    cleaned = raw.strip()
    if not cleaned:
        return None
    parts = cleaned.split(":")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        return None
    hour, minute = int(parts[0]), int(parts[1])
    if 0 <= hour <= 23 and 0 <= minute <= 59:
        return time(hour, minute)
    return None


class HabitFormScreen(MDScreen):
    def __init__(
        self,
        engine: HabitEngine,
        on_saved: Callable[[], None],
        on_cancel: Callable[[], None],
        **kwargs: object,
    ) -> None:
        super().__init__(name="habit_form", **kwargs)
        self.engine = engine
        self.on_saved = on_saved
        self.selected_section = "reactor"
        self.selected_mode = "precession"
        self.md_bg_color = RGBA_PALETTE["background"]

        root = MDBoxLayout(orientation="vertical", padding=16, spacing=10)
        header = MDBoxLayout(orientation="horizontal", size_hint_y=None, height=44)
        header.add_widget(
            MDFlatButton(
                text="Назад",
                theme_text_color="Custom",
                text_color=RGBA_PALETTE["accent"],
                on_release=lambda _widget: on_cancel(),
            )
        )
        header.add_widget(
            MDLabel(
                text="Новая привычка",
                theme_text_color="Custom",
                text_color=TEXT_PRIMARY,
            )
        )
        root.add_widget(header)

        form = MDBoxLayout(orientation="vertical", spacing=10, size_hint_y=None)
        form.bind(minimum_height=form.setter("height"))

        self.title_field = MDTextField(hint_text="Название")
        self.target_field = MDTextField(hint_text="Цель (число, по умолчанию 1)", text="1")
        self.time_field = MDTextField(hint_text="Время ЧЧ:ММ (пусто — весь день)")
        self.mode_label = MDLabel(
            text="Режим: Прецессия",
            size_hint_y=None,
            height=32,
            theme_text_color="Custom",
            text_color=RGBA_PALETTE["accent"],
        )
        mode_buttons = MDBoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=40)
        for section, mode, label in MODE_OPTIONS:
            mode_buttons.add_widget(
                MDFlatButton(
                    text=label,
                    theme_text_color="Custom",
                    text_color=TEXT_PRIMARY,
                    on_release=lambda _w, s=section, m=mode, t=label: self._pick_mode(s, m, t),
                )
            )

        self.core_switch = MDSwitch()
        self.fluctuation_switch = MDSwitch(active=True)
        self.calendar_switch = MDSwitch()

        form.add_widget(self.title_field)
        form.add_widget(self.target_field)
        form.add_widget(self.time_field)
        form.add_widget(self.mode_label)
        form.add_widget(mode_buttons)
        form.add_widget(self._switch_row("Ядро (важная привычка)", self.core_switch))
        form.add_widget(self._switch_row("Флуктуация", self.fluctuation_switch))
        form.add_widget(self._switch_row("Показывать в календаре (для Импульса)", self.calendar_switch))

        scroll = ScrollView()
        scroll.add_widget(form)
        root.add_widget(scroll)

        root.add_widget(
            MDRaisedButton(
                text="Сохранить",
                md_bg_color=RGBA_PALETTE["accent"],
                text_color=RGBA_PALETTE["background"],
                size_hint_x=1,
                on_release=lambda _widget: self._save(),
            )
        )
        self.add_widget(root)

    def _switch_row(self, title: str, switch: MDSwitch) -> MDBoxLayout:
        row = MDBoxLayout(orientation="horizontal", size_hint_y=None, height=44)
        row.add_widget(MDLabel(text=title, theme_text_color="Custom", text_color=TEXT_PRIMARY))
        row.add_widget(switch)
        return row

    def _pick_mode(self, section: str, mode: str, label: str) -> None:
        self.selected_section = section
        self.selected_mode = mode
        self.mode_label.text = f"Режим: {label}"
        allowed = is_fluctuation_allowed(mode)
        self.fluctuation_switch.disabled = not allowed
        self.fluctuation_switch.active = mode == "precession"

    def _save(self) -> None:
        title = self.title_field.text.strip()
        if not title:
            return
        try:
            target = max(0.01, float(self.target_field.text.replace(",", ".")))
        except ValueError:
            target = 1.0
        scheduled = _parse_time(self.time_field.text)
        habit = Habit(
            id=None,
            title=title,
            section=self.selected_section,
            mode=self.selected_mode,
            recurrence=RecurrenceRule(kind="cyclic", anchor_time=scheduled),
            target_value=target,
            scheduled_time=scheduled,
            is_core=bool(self.core_switch.active),
            fluctuation_enabled=bool(self.fluctuation_switch.active),
            is_protected=self.selected_section == "impulse",
            show_in_calendar=bool(self.calendar_switch.active),
        )
        self.engine.create_habit(habit)
        self.title_field.text = ""
        self.on_saved()
