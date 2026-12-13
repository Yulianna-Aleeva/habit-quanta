from typing import Callable

from kivy.uix.scrollview import ScrollView
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.button import MDFlatButton, MDRaisedButton
from kivymd.uix.label import MDLabel
from kivymd.uix.screen import MDScreen
from kivymd.uix.textfield import MDTextField

from config import ALL_DAY_MODES, PIN_LENGTH
from engine import HabitEngine
from modes.impulse import set_impulse_pin
from security import hash_pin
from ui.theme import RGBA_PALETTE, TEXT_MUTED, TEXT_PRIMARY

ALL_DAY_LABELS = {
    "top": "Все сверху",
    "top_n": "Первые N сверху",
    "bottom": "Все снизу",
}


class SettingsScreen(MDScreen):
    def __init__(
        self,
        engine: HabitEngine,
        on_back: Callable[[], None],
        **kwargs: object,
    ) -> None:
        super().__init__(name="settings", **kwargs)
        self.engine = engine
        self.profile = self.engine.storage.load_profile()
        self.md_bg_color = RGBA_PALETTE["background"]

        root = MDBoxLayout(orientation="vertical", padding=16, spacing=10)
        header = MDBoxLayout(orientation="horizontal", size_hint_y=None, height=44)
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
                text="Настройки",
                theme_text_color="Custom",
                text_color=TEXT_PRIMARY,
            )
        )
        root.add_widget(header)

        form = MDBoxLayout(orientation="vertical", spacing=10, size_hint_y=None)
        form.bind(minimum_height=form.setter("height"))

        self.mode_label = MDLabel(
            text="",
            size_hint_y=None,
            height=30,
            theme_text_color="Custom",
            text_color=RGBA_PALETTE["accent"],
        )
        mode_row = MDBoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=40)
        for mode_key in ALL_DAY_MODES:
            mode_row.add_widget(
                MDFlatButton(
                    text=ALL_DAY_LABELS[mode_key],
                    theme_text_color="Custom",
                    text_color=TEXT_PRIMARY,
                    on_release=lambda _widget, key=mode_key: self._set_all_day_mode(key),
                )
            )

        self.limit_field = MDTextField(hint_text="Число N задач на весь день сверху")

        self.gender_label = MDLabel(
            text="",
            size_hint_y=None,
            height=30,
            theme_text_color="Custom",
            text_color=RGBA_PALETTE["accent"],
        )
        gender_row = MDBoxLayout(orientation="horizontal", spacing=8, size_hint_y=None, height=40)
        gender_row.add_widget(
            MDFlatButton(
                text="Фон Импульса: Ж",
                theme_text_color="Custom",
                text_color=TEXT_PRIMARY,
                on_release=lambda _widget: self._set_gender("female"),
            )
        )
        gender_row.add_widget(
            MDFlatButton(
                text="Фон Импульса: М",
                theme_text_color="Custom",
                text_color=TEXT_PRIMARY,
                on_release=lambda _widget: self._set_gender("male"),
            )
        )

        self.app_pin_field = MDTextField(hint_text=f"Общий PIN ({PIN_LENGTH} цифры, пусто — без изменений)")
        self.impulse_pin_field = MDTextField(hint_text=f"PIN Импульса ({PIN_LENGTH} цифры, пусто — без изменений)")
        self.status_label = MDLabel(
            text="",
            size_hint_y=None,
            height=28,
            theme_text_color="Custom",
            text_color=TEXT_MUTED,
        )

        form.add_widget(self.mode_label)
        form.add_widget(mode_row)
        form.add_widget(self.limit_field)
        form.add_widget(self.gender_label)
        form.add_widget(gender_row)
        form.add_widget(self.app_pin_field)
        form.add_widget(self.impulse_pin_field)
        form.add_widget(self.status_label)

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
        self.refresh()

    def refresh(self) -> None:
        self.profile = self.engine.storage.load_profile()
        self.mode_label.text = f"Задачи на весь день: {ALL_DAY_LABELS[self.profile.all_day_mode]}"
        self.limit_field.text = str(self.profile.all_day_limit)
        gender_text = "Ж" if self.profile.impulse_gender == "female" else "М"
        self.gender_label.text = f"Фон Импульса: {gender_text}"
        self.status_label.text = ""

    def _set_all_day_mode(self, mode_key: str) -> None:
        self.profile.all_day_mode = mode_key
        self.mode_label.text = f"Задачи на весь день: {ALL_DAY_LABELS[mode_key]}"

    def _set_gender(self, gender: str) -> None:
        self.profile.impulse_gender = gender
        gender_text = "Ж" if gender == "female" else "М"
        self.gender_label.text = f"Фон Импульса: {gender_text}"

    def _save(self) -> None:
        try:
            self.profile.all_day_limit = max(0, int(self.limit_field.text.strip()))
        except ValueError:
            self.status_label.text = "Введите целое число для N"
            return
        app_pin = self.app_pin_field.text.strip()
        impulse_pin = self.impulse_pin_field.text.strip()
        try:
            if app_pin:
                self.profile.app_pin_hash = hash_pin(app_pin)
            if impulse_pin:
                set_impulse_pin(self.profile, impulse_pin)
        except ValueError as error:
            self.status_label.text = str(error)
            return
        self.engine.storage.save_profile(self.profile)
        self.app_pin_field.text = ""
        self.impulse_pin_field.text = ""
        self.status_label.text = "Сохранено"
