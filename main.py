from kivymd.app import MDApp
from kivymd.uix.screenmanager import MDScreenManager

from config import APP_ICON
from engine import HabitEngine
from modes.impulse import unlock_impulse
from ui.habit_form_screen import HabitFormScreen
from ui.home_screen import HomeScreen
from ui.pin_screen import PinScreen
from ui.section_screen import SectionScreen
from ui.settings_screen import SettingsScreen


class HabitQuantaApp(MDApp):
    def build(self) -> MDScreenManager:
        self.title = "Кванта воли"
        self.icon = str(APP_ICON)
        self.theme_cls.theme_style = "Dark"
        self.engine = HabitEngine()
        self.manager = MDScreenManager()

        home = HomeScreen(
            self.engine,
            on_open_section=self.open_section,
            on_open_form=self.open_habit_form,
            on_open_settings=self.open_settings,
        )
        self.manager.add_widget(home)
        for section_key in ("impulse", "reactor", "resonance"):
            self.manager.add_widget(
                SectionScreen(
                    self.engine,
                    section_key=section_key,
                    on_back=self.open_home,
                )
            )
        self.manager.add_widget(
            HabitFormScreen(
                self.engine,
                on_saved=self.open_home,
                on_cancel=self.open_home,
            )
        )
        self.manager.add_widget(
            SettingsScreen(
                self.engine,
                on_back=self.open_home,
            )
        )
        self.manager.add_widget(
            PinScreen(
                screen_name="app_pin",
                title="Вход в Кванту воли",
                verify_fn=self.engine.check_app_pin,
                on_success=self.open_home,
            )
        )
        self.manager.add_widget(
            PinScreen(
                screen_name="impulse_pin",
                title="PIN раздела Импульс",
                verify_fn=lambda pin: unlock_impulse(self.engine.storage.load_profile(), pin),
                on_success=lambda: self._enter_section("impulse"),
                on_cancel=self.open_home,
            )
        )
        if self.engine.storage.load_profile().app_pin_hash is not None:
            self.manager.current = "app_pin"
        return self.manager

    def _enter_section(self, section_key: str) -> None:
        screen = self.manager.get_screen(section_key)
        screen.refresh()
        self.manager.current = section_key

    def open_section(self, section_key: str) -> None:
        if section_key == "impulse" and self.engine.storage.load_profile().impulse_pin_hash is not None:
            pin_screen = self.manager.get_screen("impulse_pin")
            pin_screen.reset()
            self.manager.current = "impulse_pin"
            return
        self._enter_section(section_key)

    def open_habit_form(self) -> None:
        self.manager.current = "habit_form"

    def open_settings(self) -> None:
        screen = self.manager.get_screen("settings")
        screen.refresh()
        self.manager.current = "settings"

    def open_home(self) -> None:
        screen = self.manager.get_screen("home")
        screen.refresh()
        self.manager.current = "home"

    def on_stop(self) -> None:
        self.engine.storage.close()


if __name__ == "__main__":
    HabitQuantaApp().run()
