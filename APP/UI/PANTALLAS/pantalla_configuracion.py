
from kivy.uix.screenmanager import Screen
from kivy.properties import StringProperty

from APP.SERVICIOS.match_service import crear_partido
from APP.SERVICIOS.match_service import crear_partido, actualizar_partido
from APP.CORE.i18n import i18n

class PantallaConfiguracion(Screen):

    lbl_titulo          = StringProperty("CONFIGURACIÓN DEL PARTIDO")
    lbl_hint_equipo     = StringProperty("Nombre del equipo")
    lbl_hint_rival      = StringProperty("Nombre del rival")
    lbl_iniciar_set     = StringProperty("Iniciar Set")
    lbl_volver          = StringProperty("< Volver")

    def on_pre_enter(self, *args):
        self.lbl_titulo      = i18n.t("configuracion.titulo")
        self.lbl_hint_equipo = i18n.t("configuracion.hint_equipo")
        self.lbl_hint_rival  = i18n.t("configuracion.hint_rival")
        self.lbl_iniciar_set = i18n.t("configuracion.iniciar_set")
        self.lbl_volver      = i18n.t("general.volver")

    def iniciar_set(self):
        team = self.ids.nombre_equipo.text.strip()
        rival = self.ids.nombre_rival.text.strip()

        if not team or not rival:
            print(i18n.t("configuracion.error_nombres"))
            return
    
    def iniciar_set(self):
        team = self.ids.nombre_equipo.text.strip()
        rival = self.ids.nombre_rival.text.strip()

        if not team or not rival:
            print("⚠️ Debes llenar ambos nombres.")
            return

        # VERIFICAMOS SI YA EXISTE UN PARTIDO EN MEMORIA
        if hasattr(self.manager, 'match_id') and self.manager.match_id is not None:
            # Ya existe, actualizamos los datos
            actualizar_partido(self.manager.match_id, team, rival)
            print(f"🔄 Partido {self.manager.match_id} actualizado: {team} vs {rival}.")
        else:
            # Es totalmente nuevo, lo creamos
            match_id = crear_partido(team, rival)
            self.manager.match_id = match_id
            print(f"✅ Partido creado con ID: {match_id}")
        
        self.manager.transition.direction = 'left'
        self.manager.current = "alineacion"


