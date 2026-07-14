import json
from pathlib import Path
from kivy.uix.screenmanager import Screen
from kivy.properties import StringProperty
from kivy.clock import Clock

from APP.CORE.i18n import i18n

class PantallaIdioma(Screen):

    modo_manual = False  # ← nueva variable

    def on_enter(self):
        if not self.modo_manual:
            # Solo auto-redirigir si es la primera vez al abrir la app
            idioma = self._cargar_preferencia()
            if idioma:
                i18n.cargar(idioma)
                Clock.schedule_once(lambda dt: setattr(self.manager, 'current', 'inicio'), 0.1)

    def on_leave(self):
        self.modo_manual = False  # resetear al salir

    def seleccionar(self, idioma: str):
        i18n.cargar(idioma)
        self._guardar_preferencia(idioma)
        # Regresar a la pantalla anterior si existe, sino ir a inicio
        pantalla_anterior = self.manager.screens[
            self.manager.screens.index(self) - 1
        ].name if self.manager.screens.index(self) > 0 else "inicio"
        self.manager.current = pantalla_anterior

    def _guardar_preferencia(self, idioma: str):
        ruta = Path("DATA_LOCAL") / "preferencias.json"
        ruta.parent.mkdir(exist_ok=True)
        with open(ruta, "w") as f:
            json.dump({"idioma": idioma}, f)

    def _cargar_preferencia(self):
        ruta = Path("DATA_LOCAL") / "preferencias.json"
        if ruta.exists():
            with open(ruta) as f:
                return json.load(f).get("idioma")
        return None