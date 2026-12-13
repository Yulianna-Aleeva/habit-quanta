from kivymd.app import MDApp
from kivymd.uix.screenmanager import MDScreenManager

from config import APP_ICON
from engine import HabitEngine
from ui.home_screen import HomeScreen
from ui.section_screen import SectionScreen


class HabitQuantaApp(MDApp):
    def build(self) -> MDScreenManager:
        self.title = "Кванта воли"
        self.icon = str(APP_ICON)
        self.theme_cls.theme_style = "Dark"
        self.engine = HabitEngine()
        self.manager = MDScreenManager()

        home = HomeScreen(self.engine, on_open_section=self.open_section)
        self.manager.add_widget(home)
        for section_key in ("impulse", "reactor", "resonance"):
            self.manager.add_widget(
                SectionScreen(
                    self.engine,
                    section_key=section_key,
                    on_back=self.open_home,
                )
            )
        return self.manager

    def open_section(self, section_key: str) -> None:
        screen = self.manager.get_screen(section_key)
        screen.refresh()
        self.manager.current = section_key

    def open_home(self) -> None:
        screen = self.manager.get_screen("home")
        screen.refresh()
        self.manager.current = "home"

    def on_stop(self) -> None:
        self.engine.storage.close()


if __name__ == "__main__":
    HabitQuantaApp().run()
