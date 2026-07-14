"""
Pantalla de reporte y exportación.
Muestra tabla clásica (Stats) y tabla avanzada (VREN) con coordenadas en metros,
complejos tácticos y marcadores en vivo.
"""

from kivy.uix.screenmanager import Screen
from kivy.uix.label import Label
from kivy.uix.tabbedpanel import TabbedPanel, TabbedPanelItem
from kivy.properties import StringProperty
from kivy.uix.popup import Popup
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView

from APP.DATA.database import get_connection
from APP.SERVICIOS.export_service import exportar_partido_a_csv, _obtener_info_set_y_partido
from APP.SERVICIOS.rally_service import obtener_eventos_del_set
from APP.CORE.modelo_partido import ModeloPartido
from APP.CORE.i18n import i18n

# Mapeo de códigos internos a etiquetas legibles
SKILL_LABELS = {
    "serve":     "SERVE",
    "attack":    "ATTACK",
    "reception": "RECEP",
    "dig":       "DIG",
    "block":     "BLOCK",
    "set":       "SET",
}

RESULT_LABELS = {
    "kill":    "KILL",
    "ace":     "ACE",
    "error":   "ERROR",
    "blocked": "BLOCKED",
    "in_play": "IN PLAY",
    "cont":    "CONT",
    "p":       "PERF",
    "+":       "GOOD",
    "!":       "OK",
    "-":       "BAD",
    "point":   "POINT",
    "touch":   "TOUCH",
    "none":    "NONE",
    "perfect": "PERF",
    "good":    "GOOD",
    "bad":     "BAD",
    "dump":    "DUMP",
}

def formatear_coordenadas(coords):
    """Convierte coordenadas normalizadas (0.0 a 1.0) a metros (0.0m a 9.0m) para ML."""
    if not coords or len(coords) != 2:
        return "—"
    x, y = coords
    # Multiplicamos por 9 metros (dimensión de la media cancha)
    x_m = x * 9.0
    y_m = y * 9.0
    return f"({x_m:.1f}, {y_m:.1f})"

def _lbl(text, bold=False, color=(0.85, 0.85, 0.85, 1), halign='center'):
    l = Label(
        text=str(text),
        color=color,
        bold=bold,
        halign=halign,
        valign='middle',
    )
    l.bind(size=l.setter('text_size'))
    return l

def _lbl_header(text):
    return _lbl(text, bold=True, color=(0.95, 0.95, 1, 1))


class PantallaReporte(Screen):
    match_id_actual  = StringProperty("")
    lbl_volver       = StringProperty("< Volver")
    lbl_exportar     = StringProperty("EXPORTAR A CSV (MAXPREPS)")

    def on_pre_enter(self, *args):
        self.lbl_volver   = i18n.t("general.volver")
        self.lbl_exportar = i18n.t("reporte.exportar")
        if self.match_id_actual:
            self.cargar_datos()

    # ─────────────────────────────────────────────────────────────
    # CARGA PRINCIPAL
    # ─────────────────────────────────────────────────────────────
    def cargar_datos(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id FROM sets WHERE match_id = ? ORDER BY set_number",
            (self.match_id_actual,)
        )
        sets = cursor.fetchall()
        conn.close()

        if not sets:
            self.ids.titulo_reporte.text = i18n.t("reporte.sin_datos")
            return

        # Limpiar ambas tablas de contenido
        self.ids.tabla_stats.clear_widgets()
        self.ids.tabla_vren.clear_widgets()

        # Agregar headers en los GridLayouts fijos (Sticky Headers)
        self._agregar_headers_stats()
        self._agregar_headers_vren()

        primer_set = True
        for (set_id,) in sets:
            info   = _obtener_info_set_y_partido(set_id)
            eventos = obtener_eventos_del_set(set_id)

            if primer_set:
                self.ids.titulo_reporte.text = i18n.t("reporte.titulo").format(
                    info['team_name'], info['opponent_name']
                )
                primer_set = False

            modelo = ModeloPartido(
                match_id=info["match_id"],
                set_actual=info["set_number"],
                fase=info["initial_phase"],
                rotation_id=info["rotation_id_start"],
                jersey_map=dict(info["jersey_map"])
            )

            for evento in eventos:
                tipo = evento.get("type")

                if tipo == "action":
                    jersey = modelo.jersey_map.get(evento.get("pos", ""), "?")
                    try:
                        jersey = str(int(float(jersey)))
                    except:
                        jersey = str(jersey)

                    skill  = evento.get("skill", "")
                    result = evento.get("result", "")
                    zone   = str(evento.get("zone", ""))

                    # Extraemos la nueva data VREN
                    marcador_str = f"{evento.get('score_us', 0)}-{evento.get('score_them', 0)}"
                    complejo     = str(evento.get("complex", "—"))
                    
                    zone_vren = str(evento.get("zone_vren") or evento.get("zone", ""))
                    zone_dest_vren = str(evento.get("zone_dest_vren") or evento.get("zone_dest") or "—")
                    
                    coord_o = formatear_coordenadas(evento.get("coords_origin"))
                    coord_d = formatear_coordenadas(evento.get("coords_dest"))

                    contact   = str(evento.get("contact_number", ""))
                    hit_type  = str(evento.get("hit_type")  or evento.get("serve_type") or "—")
                    phase_str = modelo.fase
                    rot_str   = str(modelo.rotation_id)
                    fase_color = (0.35, 0.75, 1, 1) if modelo.fase == "SO" else (1, 0.80, 0.20, 1)

                    # ── Tab STATS (7 columnas) ─────────────────────────
                    self.ids.tabla_stats.add_widget(_lbl(info["set_number"]))
                    self.ids.tabla_stats.add_widget(_lbl(modelo.rally_actual))
                    self.ids.tabla_stats.add_widget(_lbl(marcador_str))
                    self.ids.tabla_stats.add_widget(_lbl(f"#{jersey}"))
                    self.ids.tabla_stats.add_widget(_lbl(SKILL_LABELS.get(skill, skill.upper())))
                    self.ids.tabla_stats.add_widget(_lbl(zone))
                    self.ids.tabla_stats.add_widget(_lbl(RESULT_LABELS.get(result, result.upper())))

                    # ── Tab VREN (15 columnas) ─────────────────────────
                    self.ids.tabla_vren.add_widget(_lbl(info["set_number"]))
                    self.ids.tabla_vren.add_widget(_lbl(modelo.rally_actual))
                    self.ids.tabla_vren.add_widget(_lbl(marcador_str))
                    self.ids.tabla_vren.add_widget(_lbl(f"#{jersey}"))
                    self.ids.tabla_vren.add_widget(_lbl(SKILL_LABELS.get(skill, skill.upper())))
                    self.ids.tabla_vren.add_widget(_lbl(hit_type))
                    self.ids.tabla_vren.add_widget(_lbl(contact))
                    self.ids.tabla_vren.add_widget(_lbl(complejo, color=(0.8, 0.6, 1, 1)))
                    self.ids.tabla_vren.add_widget(_lbl(zone_vren))
                    self.ids.tabla_vren.add_widget(_lbl(coord_o, color=(0.5, 0.9, 0.5, 1)))
                    self.ids.tabla_vren.add_widget(_lbl(zone_dest_vren))
                    self.ids.tabla_vren.add_widget(_lbl(coord_d, color=(0.5, 0.9, 0.9, 1)))
                    self.ids.tabla_vren.add_widget(_lbl(RESULT_LABELS.get(result, result.upper())))
                    self.ids.tabla_vren.add_widget(_lbl(phase_str, color=fase_color))
                    self.ids.tabla_vren.add_widget(_lbl(rot_str))

                elif tipo == "rally_end":
                    ganador = evento.get("winner")
                    if ganador:
                        modelo.actualizar_marcador(ganador)
                        modelo.actualizar_fase(ganador)
                    modelo.avanzar_rally()

                elif tipo == "rot":
                    nuevo_map = evento.get("mapping_after")
                    nuevo_id  = evento.get("rotation_id_after")
                    if nuevo_map and nuevo_id:
                        modelo.aplicar_rotacion(nuevo_map, nuevo_id)

                elif tipo == "sub":
                    pos       = evento.get("pos")
                    jersey_in = evento.get("jersey_in")
                    if pos and jersey_in is not None:
                        modelo.jersey_map[pos] = jersey_in

    # ─────────────────────────────────────────────────────────────
    # HEADERS FIJOS (Sticky) E INTERNACIONALIZADOS (i18n)
    # ─────────────────────────────────────────────────────────────
    def _agregar_headers_stats(self):
        if not hasattr(self.ids, 'header_stats'): return
        self.ids.header_stats.clear_widgets()
        
        columnas = ["Set", "Rally", "Score", "Player", "Skill", "Zone", "Result"]
        for texto in columnas:
            trad = i18n.t(f"reporte.{texto.lower()}")
            trad_final = trad if "reporte." not in trad else texto
            self.ids.header_stats.add_widget(_lbl_header(trad_final))

    def _agregar_headers_vren(self):
        if not hasattr(self.ids, 'header_vren'): return
        self.ids.header_vren.clear_widgets()
        
        columnas = [
            "Set", "Rally", "Score", "Player", "Skill", "Type", "Contact", 
            "Cmplx", "Zone", "XY(m)", "Dest", "XY_D(m)", "Result", "Phase", "Rot"
        ]
        for texto in columnas:
            # Limpiamos paréntesis para la clave de traducción
            clave = texto.lower().replace('(', '').replace(')', '')
            trad = i18n.t(f"reporte.{clave}")
            trad_final = trad if "reporte." not in trad else texto
            self.ids.header_vren.add_widget(_lbl_header(trad_final))

    # ─────────────────────────────────────────────────────────────
    # POPUP Y EXPORTACIÓN
    # ─────────────────────────────────────────────────────────────
    def mostrar_popup(self, titulo, mensaje):
        caja = BoxLayout(orientation='vertical', padding=10, spacing=10)
        etiqueta = Label(text=mensaje, halign='center', valign='middle')
        etiqueta.bind(size=etiqueta.setter('text_size'))
        btn = Button(text=i18n.t("general.aceptar"), size_hint_y=None, height='40dp')
        caja.add_widget(etiqueta)
        caja.add_widget(btn)
        popup = Popup(title=titulo, content=caja, size_hint=(0.8, 0.4))
        btn.bind(on_release=popup.dismiss)
        popup.open()

    def exportar_datos(self):
        if self.match_id_actual:
            try:
                ruta = exportar_partido_a_csv(self.match_id_actual)
                self.mostrar_popup(
                    titulo=i18n.t("reporte.export_ok_titulo"),
                    mensaje=i18n.t("reporte.export_ok_msg").format(ruta)
                )
            except Exception as e:
                self.mostrar_popup(
                    titulo=i18n.t("reporte.export_error_titulo"),
                    mensaje=i18n.t("reporte.export_error_msg").format(str(e))
                )