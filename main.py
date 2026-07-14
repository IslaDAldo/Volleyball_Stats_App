from kivy.app import App
from kivy.uix.screenmanager import ScreenManager
from kivy.lang import Builder
import json
from pathlib import Path

# 1️⃣ Importar módulos de datos
from APP.DATA.database import create_tables

from APP.CORE.i18n import i18n

# 2️⃣ Importar las pantallas
from APP.UI.PANTALLAS.pantalla_inicio import PantallaInicio
from APP.UI.PANTALLAS.pantalla_configuracion import PantallaConfiguracion
from APP.UI.PANTALLAS.pantalla_alineacion import PantallaAlineacion
from APP.UI.PANTALLAS.pantalla_rallies import PantallaRallies
from APP.UI.PANTALLAS.pantalla_reporte import PantallaReporte  
from APP.UI.PANTALLAS.pantalla_idioma import PantallaIdioma

# 3️⃣ Cargar archivos KV
Builder.load_file("APP/UI/KV/pantalla_inicio.kv")
Builder.load_file("APP/UI/KV/pantalla_configuracion.kv")
Builder.load_file("APP/UI/KV/pantalla_alineacion.kv")
Builder.load_file("APP/UI/KV/pantalla_rallies.kv")
Builder.load_file("APP/UI/KV/pantalla_reporte.kv")  
Builder.load_file("APP/UI/KV/pantalla_idioma.kv")


def cargar_idioma_inicial():
    ruta = Path("DATA_LOCAL") / "preferencias.json"
    if ruta.exists():
        with open(ruta) as f:
            idioma = json.load(f).get("idioma", "es")
    else:
        idioma = "es"
    i18n.cargar(idioma)

class VolleyballStatsApp(App):

    def build(self):
        cargar_idioma_inicial()
        create_tables()  # Crea las tablas al iniciar
# Asegúrate de que "idioma" sea la primera pantalla
        
        sm = ScreenManager()
        
        # Agregar todas las pantallas
        sm.add_widget(PantallaIdioma(name="idioma"))
        sm.add_widget(PantallaInicio(name="inicio"))
        sm.add_widget(PantallaConfiguracion(name="configuracion"))
        sm.add_widget(PantallaAlineacion(name="alineacion"))
        sm.add_widget(PantallaRallies(name="rallies"))
        sm.add_widget(PantallaReporte(name="reporte"))  # ← NUEVA PANTALLA AGREGADA
        
        sm.current = "idioma"

        return sm


if __name__ == "__main__":
    VolleyballStatsApp().run()