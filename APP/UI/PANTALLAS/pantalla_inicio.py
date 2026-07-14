from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from datetime import datetime

from APP.SERVICIOS.match_service import listar_partidos
from APP.DATA.database import get_connection  
from kivy.properties import StringProperty
from APP.CORE.i18n import i18n


class PantallaInicio(Screen):
    
    # i18n — pantalla inicio
    lbl_titulo          = StringProperty("🏐 VOLLEYBALL STATS")
    lbl_nuevo_partido   = StringProperty("+ NUEVO PARTIDO")
    lbl_recientes       = StringProperty("Partidos Recientes:")
    lbl_sin_partidos    = StringProperty("")   # ← AGREGAR

    def on_pre_enter(self, *args):
        self.lbl_titulo        = "🏐 " + i18n.t("inicio.titulo")
        self.lbl_nuevo_partido = i18n.t("inicio.nuevo_partido")
        self.lbl_recientes     = i18n.t("inicio.recientes")
        self.lbl_sin_partidos  = i18n.t("inicio.sin_partidos")  # ← AGREGAR
        self.cargar_partidos()
    
    def cargar_partidos(self):
        """Carga la lista de partidos desde la BD"""
        # Limpiar lista actual
        lista_container = self.ids.lista_partidos
        lista_container.clear_widgets()
        
        # Obtener partidos de la BD
        partidos = listar_partidos()
        
        if not partidos:
            no_data_label = Label(
                text=self.lbl_sin_partidos,   # ← CAMBIAR (antes era hardcodeado)
                halign="center",
                size_hint_y=None,
                height=100
            )
            lista_container.add_widget(no_data_label)
        else:
            # Mostrar cada partido como un botón
            for match_id, team_name, opponent_name, created_at in partidos:
                # Formatear fecha
                fecha = datetime.fromtimestamp(created_at).strftime("%d/%m/%Y %H:%M")
                
                # Crear botón para el partido
                partido_btn = Button(
                    text=f"{team_name} vs {opponent_name}\n{fecha}",
                    size_hint_y=None,
                    height=80,
                    halign="center"
                )
                
                # Guardar match_id en el botón para usarlo después
                partido_btn.match_id = match_id
                
                # Vincular evento de clic
                partido_btn.bind(on_press=self.seleccionar_partido)
                
                lista_container.add_widget(partido_btn)
    
    def seleccionar_partido(self, button_instance):
        """Pasa el ID del partido completo a la pantalla de reporte"""
        match_id = button_instance.match_id
        
        # Guardar match_id en el ScreenManager para acceso global
        self.manager.match_id = match_id
        print(f"📂 Partido seleccionado: {match_id}")
        
        # Pasamos el ID del partido a la nueva pantalla
        pantalla_reporte = self.manager.get_screen("reporte")
        pantalla_reporte.match_id_actual = match_id  # Cambiamos set_id_actual por match_id_actual
        
        # Navegamos hacia allá
        self.manager.transition.direction = 'left'
        self.manager.current = "reporte"
    
    def nuevo_partido(self):
        # 1. Obtenemos la pantalla de configuración de la memoria de Kivy
        pantalla_conf = self.manager.get_screen('configuracion')
        
        # 2. Limpiamos usando los IDs reales de tu archivo .kv
        pantalla_conf.ids.nombre_equipo.text = ""
        pantalla_conf.ids.nombre_rival.text = ""
        # Borramos el ID del partido anterior de la memoria
        self.manager.match_id = None
        
        # 3. Forzamos la dirección hacia la izquierda y viajamos
        self.manager.transition.direction = 'left'
        self.manager.current = 'configuracion'

    def cambiar_idioma(self):
        pantalla = self.manager.get_screen("idioma")
        pantalla.modo_manual = True
        self.manager.current = "idioma"