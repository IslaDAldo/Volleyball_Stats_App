"""
Pantalla de registro de rallies en vivo.

Flujo de registro VREN-compatible:
1. Seleccionar JUGADOR (posición 1-6)
2. Seleccionar ACCIÓN (serve/pass/set/attack/block/dig)
3. Tocar ZONA ORIGEN en cancha (toque directo)
4. (Ataque/Set) Tocar ZONA DESTINO en cancha rival (opcional)
5. (Opcional) Seleccionar TIPO (hit_type / serve_type)
6. Seleccionar QUALITY → registra automáticamente

contact_number se calcula automáticamente (1°/2°/3° toque).
"""

import math
import json
import random
import time
import os

from kivy.uix.tabbedpanel import TabbedPanel, TabbedPanelItem
from kivy.graphics import Color, RoundedRectangle, Ellipse, Line, Rectangle
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image
from kivy.uix.popup import Popup
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.uix.scrollview import ScrollView
from collections import defaultdict
from kivy.clock import Clock
from kivy.uix.screenmanager import Screen
from kivy.properties import (
    StringProperty,
    NumericProperty,
    BooleanProperty,
    ListProperty,
    ObjectProperty
)

from APP.CORE.i18n import i18n
from APP.DATA.database import get_connection
from APP.SERVICIOS.partido_en_vivo_service import (
    cargar_partido_en_vivo,
    registrar_accion,
    registrar_punto,
    registrar_marcador,
    undo
)

# ============================================================
# CONSTANTES DE ZONA
# Grid 3x3 = 9 cuadros por lado para lograr proporciones reales
# (2/3 de cancha para zagueros, 1/3 para delanteros)
# ============================================================

# Coordenadas normalizadas DENTRO de cada mitad de cancha
# (col, row): col 0=izq, col 2=der | row 0=abajo, row 2=arriba
ZONA_GRID_NUESTRA = {
    # Nuestra cancha: Atacamos de Izquierda a Derecha. La red está a la derecha (col 2).
    # Fila superior (arriba)
    (0, 2): "5", (1, 2): "5", (2, 2): "4", 
    # Fila central (medio)
    (0, 1): "6", (1, 1): "6", (2, 1): "3", 
    # Fila inferior (abajo)
    (0, 0): "1", (1, 0): "1", (2, 0): "2", 
}

# Cancha rival (espejo)
ZONA_GRID_RIVAL = {
    # Cancha rival: Atacan de Derecha a Izquierda. La red está a la izquierda (col 0).
    # Fila superior (arriba)
    (0, 2): "2", (1, 2): "1", (2, 2): "1",
    # Fila central (medio)
    (0, 1): "3", (1, 1): "6", (2, 1): "6",
    # Fila inferior (abajo)
    (0, 0): "4", (1, 0): "5", (2, 0): "5",
}

# Coordenadas normalizadas para los mapas de calor (compatibilidad hacia atrás)
COORDS_NUESTRA = {
    "5": (0.16, 0.83), "4": (0.40, 0.83),
    "6": (0.16, 0.50), "3": (0.40, 0.50),
    "1": (0.16, 0.16), "2": (0.40, 0.16),
}
COORDS_RIVAL = {
    "2": (0.60, 0.83), "1": (0.84, 0.83),
    "3": (0.60, 0.50), "6": (0.84, 0.50),
    "4": (0.60, 0.16), "5": (0.84, 0.16),
}

# Colores de zonas en la cancha
COLOR_NUESTRA_BG    = (0.10, 0.55, 0.85, 0.25)
COLOR_NUESTRA_ATAQUE= (0.95, 0.55, 0.15, 0.55)  
COLOR_RIVAL_BG      = (0.85, 0.78, 0.10, 0.35)  
COLOR_ORIGEN_SEL    = (0.20, 0.80, 0.30, 0.75)  # Verde
COLOR_DESTINO_SEL   = (0.15, 0.60, 1.00, 0.75)  # Azul
COLOR_NET           = (1.00, 1.00, 1.00, 0.70)


# ============================================================
# WIDGET: CANCHA INTERACTIVA (Soporte VREN 26 Zonas)
# ============================================================
class CanchaInteractiva(Widget):
    pantalla_ref = ObjectProperty(None)
    _origen_px  = None
    _destino_px = None

    MARGEN_X = 0.02
    MARGEN_Y = 0.04
    
    # 🛠️ CALIBRACIÓN DE LA RED 🛠️
    # Acercamos los valores a 0.50 para hacer la zona de la red casi imperceptible.
    # 0.49 y 0.51 dejan un margen pequeñito del 2% para evitar errores matemáticos.
    NET_X_L  = 0.505 
    NET_X_R  = 0.540

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False

        # 1. Coordenadas normalizadas del widget completo (0 a 1)
        rx = (touch.x - self.x) / self.width
        ry = (touch.y - self.y) / self.height

        if rx < self.MARGEN_X or rx > (1 - self.MARGEN_X): return True
        if self.NET_X_L <= rx <= self.NET_X_R: return True
        if ry < self.MARGEN_Y or ry > (1 - self.MARGEN_Y): return True

        es_rival = rx > self.NET_X_R

        # 2. Calcular coordenadas relativas SIMÉTRICAS por media cancha
        # cx_sym: 0.0 es la LÍNEA DE FONDO, 1.0 es la RED para ambos equipos.
        if es_rival:
            cx_raw = (rx - self.NET_X_R) / (1 - self.MARGEN_X - self.NET_X_R)
            cx_sym = 1.0 - cx_raw  # Invertimos para que la red (izq) sea 1.0
        else:
            cx_raw = (rx - self.MARGEN_X) / (self.NET_X_L - self.MARGEN_X)
            cx_sym = cx_raw        # La red (der) ya es 1.0
            
        cy = (ry - self.MARGEN_Y) / (1 - 2 * self.MARGEN_Y)

        cx_sym = max(0.0, min(1.0, cx_sym))
        cy = max(0.0, min(1.0, cy))

        # 3. Grid VREN (5x5 = 25 zonas)
        col_vren = min(int(cx_sym * 5), 4) # 0 a 4 (0=fondo, 4=red)
        row_vren = min(int(cy * 5), 4)     # 0 a 4 (0=abajo, 4=arriba)
        
        # Numeración del 1 al 25 de forma secuencial
        zona_vren = str((row_vren * 5) + col_vren + 1)

        # 4. Compatibilidad con tus 6 zonas clásicas (3x3 grid)
        col_6 = min(int(cx_raw * 3), 2)
        row_6 = min(int(cy * 3), 2)
        grid_clasico = ZONA_GRID_RIVAL if es_rival else ZONA_GRID_NUESTRA
        zona_6 = grid_clasico.get((col_6, row_6), "6")

        # 5. Enviar TODOS los datos a la pantalla
        if self.pantalla_ref:
            coords = (round(cx_sym, 3), round(cy, 3))
            self.pantalla_ref.on_court_touch(zona_6, es_rival, (touch.x, touch.y), zona_vren, coords)

        return True

    def marcar_origen(self, px_pos):
        self._origen_px = px_pos
        self._redibujar_feedback()

    def marcar_destino(self, px_pos):
        self._destino_px = px_pos
        self._redibujar_feedback()

    def limpiar_feedback(self):
        self._origen_px  = None
        self._destino_px = None
        self._redibujar_feedback()

    def _redibujar_feedback(self):
        self.canvas.after.clear()
        with self.canvas.after:
            if self._origen_px:
                Color(*COLOR_ORIGEN_SEL)
                r = 22
                Ellipse(pos=(self._origen_px[0]-r, self._origen_px[1]-r), size=(r*2, r*2))
            if self._destino_px:
                Color(*COLOR_DESTINO_SEL)
                r = 22
                Ellipse(pos=(self._destino_px[0]-r, self._destino_px[1]-r), size=(r*2, r*2))
            
            # Flecha de origen a destino
            if self._origen_px and self._destino_px:
                ox, oy = self._origen_px
                dx, dy = self._destino_px
                Color(1, 1, 1, 0.6)
                Line(points=[ox, oy, dx, dy], width=2)

# ============================================================
# POPUP: ROTACIÓN ACTUAL
# ============================================================
class PopupRotacion(Popup):
    """Muestra el mapa de posiciones actual en diagrama de cancha."""

    def __init__(self, pantalla_rallies, **kwargs):
        super().__init__(**kwargs)
        self.pantalla = pantalla_rallies
        self.title = i18n.t("rotacion.titulo")
        self.size_hint = (0.55, 0.65)
        self.background_color = (0.08, 0.08, 0.12, 1)

        layout = BoxLayout(orientation='vertical', padding=15, spacing=10)

        # Info de rotación
        rot_id = self.pantalla.rotation_id
        fase   = self.pantalla.fase_actual
        layout.add_widget(Label(
            text=f"[b]{i18n.t('rotacion.rotacion')} {rot_id}  ·  {fase}[/b]",
            markup=True, size_hint_y=None, height=35,
            color=(0.7, 0.9, 1, 1), font_size='17sp'
        ))

        # Diagrama: 2 filas × 3 columnas (fila delantera arriba)
        jersey_map = self.pantalla.partido.jersey_map
        diagrama = GridLayout(cols=3, rows=2, spacing=8, size_hint_y=0.7)

        # Orden: pos 4, 3, 2 (fila delantera) | 5, 6, 1 (fila trasera)
        for pos in ["4", "3", "2", "5", "6", "1"]:
            jersey = jersey_map.get(pos, "?")
            try:
                jersey_str = str(int(float(jersey))) if jersey else "?"
            except (ValueError, TypeError):
                jersey_str = str(jersey)

            caja = BoxLayout(orientation='vertical')
            caja.add_widget(Label(
                text=f"[b]#{jersey_str}[/b]",
                markup=True, font_size='28sp', color=(1, 1, 1, 1)
            ))
            caja.add_widget(Label(
                text=f"{i18n.t('rotacion.pos')} {pos}",
                font_size='12sp', color=(0.6, 0.6, 0.6, 1)
            ))
            with caja.canvas.before:
                Color(0.18, 0.28, 0.45, 1)
                caja.rect = RoundedRectangle(pos=caja.pos, size=caja.size, radius=[8])
            caja.bind(pos=lambda i, v: setattr(i.rect, 'pos', v),
                      size=lambda i, v: setattr(i.rect, 'size', v))
            diagrama.add_widget(caja)

        # Líbero
        libero = jersey_map.get("q", "")
        try:
            libero_str = str(int(float(libero))) if libero else "—"
        except (ValueError, TypeError):
            libero_str = str(libero)

        layout.add_widget(diagrama)
        layout.add_widget(Label(
            text=f"{i18n.t('rotacion.libero')}: #{libero_str}",
            size_hint_y=None, height=28, font_size='14sp',
            color=(0.5, 0.85, 0.5, 1)
        ))

        btn_cerrar = Button(
            text=i18n.t("general.aceptar"), size_hint_y=None, height=45,
            background_color=(0.2, 0.5, 0.9, 1), bold=True
        )
        btn_cerrar.bind(on_release=self.dismiss)
        layout.add_widget(btn_cerrar)
        self.add_widget(layout)


# ============================================================
# POPUP: SUSTITUCIÓN
# ============================================================
class PopupSustitucion(Popup):
    def __init__(self, pantalla_rallies, **kwargs):
        super().__init__(**kwargs)
        self.pantalla = pantalla_rallies
        self.title = i18n.t("sub.titulo")
        self.size_hint = (0.6, 0.6)
        self.auto_dismiss = False

        layout = BoxLayout(orientation='vertical', padding=10, spacing=10)
        layout.add_widget(Label(text=i18n.t("sub.selecciona_pos"), size_hint_y=0.2))

        grid = GridLayout(cols=3, rows=2, spacing=5, size_hint_y=0.5)
        self.botones_posicion = {}

        for pos in ["4", "3", "2", "5", "6", "1"]:
            jersey_actual = self.pantalla.partido.jersey_map.get(pos, "?")
            btn = Button(text=f"{i18n.t('sub.pos')} {pos}\n#{jersey_actual}")
            btn.pos_numero    = pos
            btn.jersey_actual = jersey_actual
            btn.bind(on_release=self.seleccionar_posicion)
            self.botones_posicion[pos] = btn
            grid.add_widget(btn)

        layout.add_widget(grid)

        input_layout = BoxLayout(orientation='horizontal', size_hint_y=0.15, spacing=10)
        input_layout.add_widget(Label(text=i18n.t("sub.jersey_entra"), size_hint_x=0.4))
        self.input_nuevo_jersey = TextInput(multiline=False, input_filter='int', size_hint_x=0.6)
        input_layout.add_widget(self.input_nuevo_jersey)
        layout.add_widget(input_layout)

        btn_layout = BoxLayout(orientation='horizontal', size_hint_y=0.15, spacing=10)
        btn_cancelar = Button(text=i18n.t("general.cancelar"), background_color=(0.8, 0.2, 0.2, 1))
        btn_cancelar.bind(on_release=self.dismiss)
        self.btn_confirmar = Button(
            text=i18n.t("sub.confirmar"),
            background_color=(0.2, 0.8, 0.2, 1), disabled=True
        )
        self.btn_confirmar.bind(on_release=self.confirmar_sustitucion)
        btn_layout.add_widget(btn_cancelar)
        btn_layout.add_widget(self.btn_confirmar)
        layout.add_widget(btn_layout)

        self.add_widget(layout)
        self.pos_seleccionada = None
        self.jersey_saliente  = None

    def seleccionar_posicion(self, instance):
        for btn in self.botones_posicion.values():
            btn.background_color = (1, 1, 1, 1)
        instance.background_color = (0.2, 0.6, 1, 1)
        self.pos_seleccionada = instance.pos_numero
        self.jersey_saliente  = instance.jersey_actual
        self.btn_confirmar.disabled = False

    def confirmar_sustitucion(self, instance):
        nuevo_jersey_str = self.input_nuevo_jersey.text.strip()
        if not nuevo_jersey_str:
            return
        nuevo_jersey = int(nuevo_jersey_str)
        self.pantalla.ejecutar_sustitucion(self.pos_seleccionada, self.jersey_saliente, nuevo_jersey)
        self.dismiss()


# ============================================================
# POPUP: MAPA DE CALOR
# ============================================================
class PopupMapa(Popup):

    def __init__(self, pantalla_rallies, **kwargs):
        super().__init__(**kwargs)
        self.pantalla = pantalla_rallies
        self.title = i18n.t("mapas.titulo")
        self.size_hint = (0.9, 0.9)
        self.etiquetas_stats = []

        layout_principal = BoxLayout(orientation='horizontal', padding=10, spacing=15)
        menu_layout = BoxLayout(orientation='vertical', size_hint_x=0.3, spacing=10)
        menu_layout.add_widget(Label(text=i18n.t("mapas.tipos_mapa"), size_hint_y=0.08, bold=True))

        jerseys_actuales = sorted(list({
            str(j) for j in self.pantalla.partido.jersey_map.values()
            if str(j) not in ('0', '?', '')
        }))
        todos = i18n.t("mapas.todos")
        self.filtro_jugador = Spinner(
            text=todos, values=[todos] + jerseys_actuales,
            size_hint_y=0.12, background_color=(0.2, 0.6, 1, 1)
        )
        self.filtro_jugador.bind(text=self.redibujar_mapa_actual)
        menu_layout.add_widget(self.filtro_jugador)

        botones_menu = [
            (i18n.t("mapas.btn_saque"),     lambda x: self.dibujar_datos("saque")),
            (i18n.t("mapas.btn_dir_saque"),  lambda x: self.dibujar_flechas("serve")),  # ✅ Compatible con i18n
            (i18n.t("mapas.btn_ataque"),    lambda x: self.dibujar_datos("ataque")),
            (i18n.t("mapas.btn_dir_ataque"), lambda x: self.dibujar_flechas("attack")), # ✅ Compatible con i18n
            (i18n.t("mapas.btn_recepcion"), lambda x: self.dibujar_datos("recepcion")),
            (i18n.t("mapas.btn_defensa"),   lambda x: self.dibujar_datos("defensa")),
        ]
        for texto, callback in botones_menu:
            btn = Button(text=texto, halign='center', size_hint_y=0.14)
            btn.bind(on_release=callback)
            menu_layout.add_widget(btn)

        menu_layout.add_widget(Label(size_hint_y=None, height=10))
        btn_cerrar = Button(
            text=i18n.t("mapas.cerrar"),
            background_color=(0.8, 0.2, 0.2, 1), size_hint_y=0.14
        )
        btn_cerrar.bind(on_release=self.dismiss)
        menu_layout.add_widget(btn_cerrar)

        self.cancha_layout = FloatLayout(size_hint_x=0.7)
        ruta_imagen = os.path.join("RECURSOS", "IMAGENES", "BACKGROUNDS", "cancha_mapa.png")
        self.img_cancha = Image(
            source=ruta_imagen, allow_stretch=True, keep_ratio=True,
            pos_hint={'center_x': 0.5, 'center_y': 0.5}
        )
        self.capa_puntos = Widget(size_hint=(1, 1))
        self.cancha_layout.add_widget(self.img_cancha)
        self.cancha_layout.add_widget(self.capa_puntos)
        layout_principal.add_widget(menu_layout)
        layout_principal.add_widget(self.cancha_layout)
        self.add_widget(layout_principal)

    def redibujar_mapa_actual(self, *args):
        if not hasattr(self, 'mapa_actual'):
            return
        if self.mapa_actual.startswith("direccion_"):
            # Extrae "attack" o "serve" del nombre guardado
            skill = self.mapa_actual.split("_", 1)[1]
            self.dibujar_flechas(skill)
        else:
            self.dibujar_datos(self.mapa_actual)

    def _limpiar_canvas(self):
        self.capa_puntos.canvas.clear()
        for etiqueta in self.etiquetas_stats:
            self.cancha_layout.remove_widget(etiqueta)
        self.etiquetas_stats.clear()

    def _get_base_coords(self):
        cx, cy = self.img_cancha.center
        iw, ih = self.img_cancha.norm_image_size
        return cx - iw / 2, cy - ih / 2, iw, ih

    def _cargar_eventos(self):
        eventos = []
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT data FROM rally_events WHERE set_id = ?",
                (self.pantalla.set_id,)
            )
            for fila in cursor.fetchall():
                eventos.append(json.loads(fila[0]))
            conn.close()
            
            # Tip para verificar en consola:
            # if eventos: print("ÚLTIMO EVENTO:", json.dumps(eventos[-1], indent=2))
        except Exception as e:
            print(f"❌ Error al leer BD en mapa: {e}")
        return eventos

    def _convertir_coords_a_mapa(self, coords, es_rival=False):
        """Convierte las coordenadas relativas de 1/2 cancha a la imagen completa del mapa."""
        cx_sym, cy = coords
        
        # =========================================================
        # 🛠️ VARIABLES DE CALIBRACIÓN VISUAL ('cancha_mapa.png') 🛠️
        # Estos valores representan el % de la imagen donde están pintadas las líneas.
        # 0.0 es el borde absoluto de la imagen, 1.0 es el otro borde absoluto.
        # =========================================================
        
        # Ajusta estos si los puntos se salen por los lados (líneas de fondo)
        MARGEN_IZQ = - 0.04   # % de imagen antes de la línea de fondo izquierda
        MARGEN_DER = 0.016    # % de imagen antes de la línea de fondo derecha
        
        # Ajusta estos si los puntos se salen por arriba o por abajo (líneas laterales)
        MARGEN_ABAJO = - 0.053     # % de imagen antes de la línea inferior
        MARGEN_ARRIBA = - 0.1    # % de imagen antes de la línea superior
        
        # Ajusta estos para definir el grosor/posición de la red en la imagen del mapa
        RED_IZQ = 0.49       # % donde choca la cancha izquierda con la red
        RED_DER = 0.54        # % donde choca la cancha derecha con la red
        # =========================================================
        
        if not es_rival:
            # Nuestra cancha (X crece desde MARGEN_IZQ hacia RED_IZQ)
            ancho_nuestra = RED_IZQ - MARGEN_IZQ
            rx = MARGEN_IZQ + (cx_sym * ancho_nuestra)
        else:
            # Cancha rival (X crece desde RED_DER hacia 1.0 - MARGEN_DER)
            # cx_sym = 0.0 es su fondo (derecha), cx_sym = 1.0 es la red (izquierda)
            ancho_rival = (1.0 - MARGEN_DER) - RED_DER
            cx_raw = 1.0 - cx_sym  # Invertimos dirección visual
            rx = RED_DER + (cx_raw * ancho_rival)
            
        # Altura (Y crece desde MARGEN_ABAJO hacia 1.0 - MARGEN_ARRIBA)
        alto_cancha = (1.0 - MARGEN_ARRIBA) - MARGEN_ABAJO
        ry = MARGEN_ABAJO + (cy * alto_cancha)
        
        return rx, ry

    def dibujar_datos(self, tipo_mapa):
        self.mapa_actual = tipo_mapa
        jugador_elegido = self.filtro_jugador.text
        self._limpiar_canvas()
        eventos = self._cargar_eventos()
        x_base, y_base, img_w, img_h = self._get_base_coords()
        
        conteo_zonas = {z: {"verde": 0, "rojo": 0, "azul": 0, "total": 0} for z in "123456"}
        todos = i18n.t("mapas.todos")

        with self.capa_puntos.canvas:
            for evento in eventos:
                if evento.get("type") != "action" or "zone" not in evento or "skill" not in evento:
                    continue
                
                jersey_bd = str(evento.get("jersey", ""))
                if jugador_elegido != todos and jersey_bd != jugador_elegido:
                    continue
                    
                skill = evento["skill"]
                zona  = str(evento["zone"])
                res   = (evento.get("result", "") or "").lower().strip()
                
                dibujar    = False
                color_rgba = (0.2, 0.5, 0.8, 0.6)
                tipo_color = "azul"

                # Lógica de colores por tipo de mapa
                if tipo_mapa == "ataque" and skill == "attack":
                    dibujar = True
                    if res in ("k", "#", "kill"):
                        color_rgba = (0.2, 0.8, 0.2, 0.6); tipo_color = "verde"
                    elif res in ("e", "m", "=", "/", "error", "blocked"):
                        color_rgba = (0.8, 0.2, 0.2, 0.6); tipo_color = "rojo"
                elif tipo_mapa == "recepcion" and skill == "reception":
                    dibujar = True
                    if res in ("p", "+"):
                        color_rgba = (0.2, 0.8, 0.2, 0.6); tipo_color = "verde"
                    elif res == "-":
                        color_rgba = (0.8, 0.2, 0.2, 0.6); tipo_color = "rojo"
                elif tipo_mapa == "saque" and skill == "serve":
                    dibujar = True
                    if res in ("a", "#", "ace"):
                        color_rgba = (0.2, 0.8, 0.2, 0.6); tipo_color = "verde"
                    elif res in ("e", "=", "error"):
                        color_rgba = (0.8, 0.2, 0.2, 0.6); tipo_color = "rojo"
                elif tipo_mapa == "defensa" and skill == "dig":
                    dibujar = True
                    if res in ("p", "+"):
                        color_rgba = (0.2, 0.8, 0.2, 0.6); tipo_color = "verde"
                    elif res == "-":
                        color_rgba = (0.8, 0.2, 0.2, 0.6); tipo_color = "rojo"

                if dibujar:
                    coords_origin = evento.get("coords_origin")
                    if coords_origin and len(coords_origin) == 2:
                        # ¡NUEVA LÓGICA: Coordenadas VREN exactas!
                        cx, cy = self._convertir_coords_a_mapa(coords_origin, es_rival=False)
                        coord_x = x_base + img_w * cx
                        coord_y = y_base + img_h * cy
                        # Al ser precisas, ya no sumamos valores aleatorios (jitter)
                        ox, oy = 0, 0 
                    elif zona in COORDS_NUESTRA:
                        # Compatibilidad antigua (6 zonas con Jitter para que no se encimen)
                        coord_x = x_base + img_w * COORDS_NUESTRA[zona][0]
                        coord_y = y_base + img_h * COORDS_NUESTRA[zona][1]
                        ox = random.randint(-20, 20)
                        oy = random.randint(-20, 20)
                    else:
                        continue

                    Color(*color_rgba)
                    radio = 15
                    Ellipse(pos=(coord_x - radio + ox, coord_y - radio + oy), size=(radio*2, radio*2))
                    
                    if zona in conteo_zonas:
                        conteo_zonas[zona][tipo_color] += 1
                        conteo_zonas[zona]["total"] += 1

        # Dibujar los porcentajes agrupados en las 6 zonas (esto es útil visualmente)
        for zona, stats in conteo_zonas.items():
            if stats["total"] == 0 or zona not in COORDS_NUESTRA:
                continue
            coord_x = x_base + img_w * COORDS_NUESTRA[zona][0]
            coord_y = y_base + img_h * COORDS_NUESTRA[zona][1]
            pct     = int((stats["verde"] / stats["total"]) * 100)
            texto   = (
                f"[b]{pct}% {i18n.t('mapas.exito')}[/b]\n"
                f"[color=33CC33]{stats['verde']}[/color] | "
                f"[color=CC3333]{stats['rojo']}[/color] | "
                f"[color=3399FF]{stats['azul']}[/color]"
            )
            lbl = Label(
                text=texto, markup=True,
                size_hint=(None, None), size=(100, 50),
                pos=(coord_x - 50, coord_y - 25),
                halign='center', valign='middle',
                outline_width=2, outline_color=(0, 0, 0, 1)
            )
            self.cancha_layout.add_widget(lbl)
            self.etiquetas_stats.append(lbl)

    def dibujar_flechas(self, skill_filter="attack"):
        """
        Dibuja flechas de dirección origen→destino para un skill dado.
 
        Args:
            skill_filter: "attack" | "serve"
                          Los botones del menú pasan este valor:
                          btn_dir_ataque → "attack"
                          btn_dir_saque  → "serve"
        """
        # Guardamos con prefijo para que redibujar_mapa_actual sepa cuál era
        self.mapa_actual = f"direccion_{skill_filter}"
        jugador_elegido  = self.filtro_jugador.text
        self._limpiar_canvas()
        eventos = self._cargar_eventos()
        x_base, y_base, img_w, img_h = self._get_base_coords()
        todos = i18n.t("mapas.todos")
 
        con_destino = sin_destino = 0
 
        with self.capa_puntos.canvas:
            for evento in eventos:
                # ── Filtrar por tipo de acción ────────────────────────────────
                if evento.get("type") != "action":
                    continue
                if evento.get("skill") != skill_filter:
                    continue
 
                jersey_bd = str(evento.get("jersey", ""))
                if jugador_elegido != todos and jersey_bd != jugador_elegido:
                    continue
 
                zona_orig = str(evento.get("zone", ""))
                zona_dest = str(evento.get("zone_dest") or "")
                res       = (evento.get("result", "") or "").lower().strip()
 
                # ── Origen ────────────────────────────────────────────────────
                coords_origin = evento.get("coords_origin")
                if coords_origin and len(coords_origin) == 2:
                    cx, cy = self._convertir_coords_a_mapa(coords_origin, es_rival=False)
                    ox, oy = x_base + img_w * cx, y_base + img_h * cy
                elif zona_orig in COORDS_NUESTRA:
                    ox = x_base + img_w * COORDS_NUESTRA[zona_orig][0]
                    oy = y_base + img_h * COORDS_NUESTRA[zona_orig][1]
                else:
                    continue
 
                # ── Color por resultado (cubre tanto ataques como saques) ─────
                if res in ("k", "#", "kill", "a", "ace"):
                    color_rgba = (0.2, 0.9, 0.2, 0.85)   # verde = punto
                elif res in ("e", "m", "=", "/", "error", "blocked"):
                    color_rgba = (0.9, 0.2, 0.2, 0.85)   # rojo  = error
                else:
                    color_rgba = (0.2, 0.55, 0.9, 0.85)  # azul  = en juego
 
                Color(*color_rgba)
 
                # ── Destino ───────────────────────────────────────────────────
                coords_dest   = evento.get("coords_dest")
                tiene_destino = False
 
                if coords_dest and len(coords_dest) == 2:
                    cx, cy = self._convertir_coords_a_mapa(coords_dest, es_rival=True)
                    dx, dy = x_base + img_w * cx, y_base + img_h * cy
                    tiene_destino = True
                elif zona_dest and zona_dest in COORDS_RIVAL:
                    dx = x_base + img_w * COORDS_RIVAL[zona_dest][0]
                    dy = y_base + img_h * COORDS_RIVAL[zona_dest][1]
                    tiene_destino = True
 
                if tiene_destino:
                    Line(points=[ox, oy, dx, dy], width=2.5)
                    angle       = math.atan2(dy - oy, dx - ox)
                    arrow_len   = 14
                    arrow_angle = 0.42
                    for sign in (1, -1):
                        ax = dx - arrow_len * math.cos(angle - sign * arrow_angle)
                        ay = dy - arrow_len * math.sin(angle - sign * arrow_angle)
                        Line(points=[dx, dy, ax, ay], width=2.2)
                    Ellipse(pos=(ox - 6, oy - 6), size=(12, 12))
                    con_destino += 1
                else:
                    Ellipse(pos=(ox - 9, oy - 9), size=(18, 18))
                    sin_destino += 1
 
        leyenda = (
            f"[b]{i18n.t('mapas.con_direccion')}:[/b] {con_destino}   "
            f"[b]{i18n.t('mapas.sin_destino')}:[/b] {sin_destino}\n"
        )
        lbl_leyenda = Label(
            text=leyenda, markup=True,
            size_hint=(None, None), size=(500, 60),
            pos=(x_base, y_base + 10),
            halign='center', valign='middle',
            outline_width=1, outline_color=(0, 0, 0, 1), font_size='16sp'
        )
        self.cancha_layout.add_widget(lbl_leyenda)
        self.etiquetas_stats.append(lbl_leyenda)
 
# ============================================================
# POPUP: AYUDA
# ============================================================
class TarjetaAyuda(BoxLayout):
    def __init__(self, titulo, texto, color_header="3399FF", **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'vertical'
        self.size_hint_y = None
        self.padding = [15, 10, 15, 15]
        self.spacing = 8
        with self.canvas.before:
            Color(0.15, 0.15, 0.15, 1)
            self.rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[10])
        self.bind(pos=self._upd, size=self._upd)
        lbl_titulo = Label(
            text=f"[b][color={color_header}][size=20]{titulo}[/size][/color][/b]",
            markup=True, size_hint_y=None, height=35, halign="left", valign="middle"
        )
        lbl_titulo.bind(size=lbl_titulo.setter('text_size'))
        lbl_texto = Label(
            text=texto, markup=True, size_hint_y=None,
            halign="left", valign="top", font_size="16sp"
        )
        lbl_texto.bind(texture_size=lambda i, s: setattr(i, 'height', s[1]))
        lbl_texto.bind(size=lbl_texto.setter('text_size'))
        self.add_widget(lbl_titulo)
        self.add_widget(lbl_texto)
        self.bind(minimum_height=self.setter('height'))

    def _upd(self, instance, value):
        self.rect.pos  = instance.pos
        self.rect.size = instance.size


class PopupAyuda(Popup):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.title = i18n.t("ayuda.titulo")
        self.size_hint = (0.85, 0.9)
        self.background_color = (0.1, 0.1, 0.1, 1)
        layout_principal = BoxLayout(orientation='vertical', padding=10, spacing=15)
        scroll   = ScrollView(size_hint=(1, 1))
        contenido = BoxLayout(orientation='vertical', size_hint_y=None, spacing=15, padding=5)
        contenido.bind(minimum_height=contenido.setter('height'))
        for n in range(1, 7):
            contenido.add_widget(TarjetaAyuda(
                i18n.t(f"ayuda.card{n}_titulo"),
                i18n.t(f"ayuda.card{n}_texto"),
                ["FFFFFF", "33CC33", "3399FF", "FF9900", "FF9900", "CC3333"][n-1]
            ))
        scroll.add_widget(contenido)
        btn_cerrar = Button(
            text=i18n.t("ayuda.cerrar"), size_hint_y=None, height=50,
            background_color=(0.2, 0.6, 1, 1), bold=True
        )
        btn_cerrar.bind(on_release=self.dismiss)
        layout_principal.add_widget(scroll)
        layout_principal.add_widget(btn_cerrar)
        self.add_widget(layout_principal)


# ============================================================
# POPUP: DASHBOARD / REPORTE
# ============================================================
class TarjetaMetrica(BoxLayout):
    def __init__(self, titulo, valor, color_fondo=(0.15, 0.15, 0.15, 1), **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'vertical'
        self.padding = 10
        self.spacing = 5
        with self.canvas.before:
            Color(*color_fondo)
            self.rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[10])
        self.bind(pos=self._upd, size=self._upd)
        self.add_widget(Label(text=f"[b]{titulo}[/b]", markup=True, size_hint_y=0.4, color=(0.7, 0.7, 0.7, 1)))
        self.add_widget(Label(text=f"[size=32][b]{valor}[/b][/size]", markup=True, size_hint_y=0.6))

    def _upd(self, instance, value):
        self.rect.pos  = instance.pos
        self.rect.size = instance.size


class PopupReporte(Popup):
    def __init__(self, pantalla_rallies, **kwargs):
        super().__init__(**kwargs)
        self.pantalla = pantalla_rallies
        self.title = i18n.t("dashboard.titulo")
        self.size_hint = (0.95, 0.95)
        self.background_color = (0.1, 0.1, 0.1, 1)
        layout_principal = BoxLayout(orientation='vertical', padding=5, spacing=10)
        tabs = TabbedPanel(do_default_tab=False, background_color=(0.2, 0.2, 0.2, 1), tab_width=200)
        eventos  = self._obtener_eventos_db()
        metricas = self._calcular_metricas(eventos)

        tab_global = TabbedPanelItem(text=i18n.t("dashboard.tab_global"))
        grid = GridLayout(cols=2, padding=15, spacing=15)
        grid.add_widget(TarjetaMetrica(i18n.t("dashboard.eff_ataque"),  metricas['eff_att_str'], (0.2, 0.3, 0.4, 1)))
        grid.add_widget(TarjetaMetrica(i18n.t("dashboard.recepcion"),   metricas['rec_pos_str'], (0.2, 0.4, 0.3, 1)))
        grid.add_widget(TarjetaMetrica(i18n.t("dashboard.side_out"),    metricas['so_str'],      (0.4, 0.3, 0.2, 1)))
        grid.add_widget(TarjetaMetrica(i18n.t("dashboard.break_point"), metricas['bp_str'],      (0.4, 0.2, 0.3, 1)))
        tab_global.add_widget(grid)
        tabs.add_widget(tab_global)

        tab_rot = TabbedPanelItem(text=i18n.t("dashboard.tab_rotaciones"))
        grid_rot = GridLayout(cols=3, padding=15, spacing=15)
        for rot in range(1, 7):
            diff = metricas['rotaciones'][rot]
            if diff > 0:   color, txt = (0.2, 0.6, 0.2, 1), f"+{diff}"
            elif diff < 0: color, txt = (0.8, 0.2, 0.2, 1), str(diff)
            else:          color, txt = (0.4, 0.4, 0.4, 1), "0"
            grid_rot.add_widget(TarjetaMetrica(f"{i18n.t('dashboard.rotacion')} {rot}", txt, color))
        tab_rot.add_widget(grid_rot)
        tabs.add_widget(tab_rot)

        tab_jug = TabbedPanelItem(text=i18n.t("dashboard.tab_lideres"))
        box     = BoxLayout(orientation='vertical', padding=15)
        texto   = (
            f"[b]🔥 {i18n.t('dashboard.max_anotador')}:[/b] #{metricas['lider_pts']} ({metricas['val_pts']} pts)\n\n"
            f"[b]🛡️ {i18n.t('dashboard.mejor_recepcion')}:[/b] #{metricas['lider_rec']} ({metricas['val_rec']}%)\n\n"
            f"[b]⚠️ {i18n.t('dashboard.mas_errores')}:[/b] #{metricas['lider_err']} ({metricas['val_err']} err)"
        )
        box.add_widget(Label(text=texto, markup=True, font_size='22sp'))
        tab_jug.add_widget(box)
        tabs.add_widget(tab_jug)

        tabs.default_tab = tab_global
        btn_cerrar = Button(
            text=i18n.t("dashboard.cerrar"), size_hint_y=0.1,
            background_color=(0.8, 0.2, 0.2, 1), bold=True
        )
        btn_cerrar.bind(on_release=self.dismiss)
        layout_principal.add_widget(tabs)
        layout_principal.add_widget(btn_cerrar)
        self.add_widget(layout_principal)

    def _obtener_eventos_db(self):
        eventos = []
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT data FROM rally_events WHERE set_id = ?", (self.pantalla.set_id,))
            for fila in cursor.fetchall():
                eventos.append(json.loads(fila[0]))
            conn.close()
        except Exception as e:
            print(f"Error cargando BD para reporte: {e}")
        return eventos

    def _calcular_metricas(self, eventos, team_focus="US"):
        att_tot = att_k = att_e = att_b = 0
        rec_tot = rec_pos = 0
        bp_w = bp_t = so_w = so_t = 0
        rotaciones = {i: 0 for i in range(1, 7)}
        jugadores  = defaultdict(lambda: {"pts": 0, "errs": 0, "rec_pos": 0, "rec_tot": 0})

        for e in eventos:
            tipo   = e.get("type")
            equipo = e.get("team")
            if tipo == "action" and equipo == team_focus:
                skill  = e.get("skill")
                res    = e.get("result")
                jersey = str(e.get("jersey", ""))
                if not jersey or jersey == "0":
                    continue
                if skill == "attack":
                    att_tot += 1
                    if res == "kill":      att_k += 1; jugadores[jersey]["pts"] += 1
                    elif res == "error":   att_e += 1; jugadores[jersey]["errs"] += 1
                    elif res == "blocked": att_b += 1; jugadores[jersey]["errs"] += 1
                elif skill == "reception":
                    rec_tot += 1
                    jugadores[jersey]["rec_tot"] += 1
                    if res in ("p", "+"):
                        rec_pos += 1; jugadores[jersey]["rec_pos"] += 1
                    elif res == "-":
                        jugadores[jersey]["errs"] += 1
                elif skill == "serve":
                    if res == "ace":     jugadores[jersey]["pts"] += 1
                    elif res == "error": jugadores[jersey]["errs"] += 1
                elif skill == "block" and res == "point":
                    jugadores[jersey]["pts"] += 1
                elif skill == "dig" and res == "-":
                    jugadores[jersey]["errs"] += 1
            elif tipo == "rally_end":
                winner = e.get("winner")
                phase  = e.get("phase_start")
                rot    = int(e.get("rotation_start", 0))
                if phase == "BP":  bp_t += 1; bp_w += (winner == team_focus)
                elif phase == "SO": so_t += 1; so_w += (winner == team_focus)
                if 1 <= rot <= 6:
                    rotaciones[rot] += 1 if winner == team_focus else -1

        def safe_div(a, b): return a / b if b else 0.0
        eff_att = safe_div(att_k - att_e - att_b, att_tot)
        rec_cal = safe_div(rec_pos, rec_tot)
        so_pct  = safe_div(so_w, so_t)
        bp_pct  = safe_div(bp_w, bp_t)

        lider_pts = lider_err = lider_rec = "N/A"
        val_pts = val_err = val_rec = 0
        if jugadores:
            best      = max(jugadores, key=lambda j: jugadores[j]["pts"])
            lider_pts, val_pts = best, jugadores[best]["pts"]
            worst     = max(jugadores, key=lambda j: jugadores[j]["errs"])
            lider_err, val_err = worst, jugadores[worst]["errs"]
            receivers = {j: d for j, d in jugadores.items() if d["rec_tot"] >= 3}
            if receivers:
                best_r    = max(receivers, key=lambda j: safe_div(receivers[j]["rec_pos"], receivers[j]["rec_tot"]))
                lider_rec = best_r
                val_rec   = int(safe_div(receivers[best_r]["rec_pos"], receivers[best_r]["rec_tot"]) * 100)

        return {
            "eff_att_str": f"{int(eff_att * 100)}%",
            "rec_pos_str": f"{int(rec_cal * 100)}%",
            "so_str":      f"{int(so_pct  * 100)}%",
            "bp_str":      f"{int(bp_pct  * 100)}%",
            "rotaciones":  rotaciones,
            "lider_pts": lider_pts, "val_pts": val_pts,
            "lider_rec": lider_rec, "val_rec": val_rec,
            "lider_err": lider_err, "val_err": val_err,
        }

# ============================================================
# POPUP: ERROR
# ============================================================
class PopupError(Popup):
    def __init__(self, mensaje, **kwargs):
        super().__init__(**kwargs)
        self.title = i18n.t("errores.titulo")
        self.size_hint = (0.75, 0.35)
        self.auto_dismiss = False
        layout = BoxLayout(orientation='vertical', padding=15, spacing=10)
        lbl    = Label(text=mensaje, halign='center', valign='middle')
        lbl.bind(size=lbl.setter('text_size'))
        btn = Button(text=i18n.t("errores.entendido"), size_hint_y=0.4)
        btn.bind(on_release=self.dismiss)
        layout.add_widget(lbl)
        layout.add_widget(btn)
        self.content = layout


# ============================================================
# BOTÓN CON DEGRADADO
# ============================================================
class BtnQualityWidget(Button):
    base_color = ListProperty([0.12, 0.35, 0.68, 0.85])

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ''
        self.background_down   = ''
        self.background_color  = (0, 0, 0, 0)
        self.bold       = True
        self.font_size  = '22sp'
        self.color      = (1, 1, 1, 1)
        self.halign     = 'center'
        self.valign     = 'middle'
        self.bind(size=self._grad, pos=self._grad, base_color=self._grad)

    def _grad(self, *args):
        self.text_size = self.size
        self.canvas.before.clear()
        r, g, b, a = self.base_color
        pasos = 40
        with self.canvas.before:
            for i in range(pasos):
                t  = i / pasos
                fl = 1.0 - (t * 0.45)
                Color(
                    min(r * fl + 0.25 * (1-t), 1.0),
                    min(g * fl + 0.25 * (1-t), 1.0),
                    min(b * fl + 0.20 * (1-t), 1.0),
                    a
                )
                fh = self.height / pasos
                fy = self.y + self.height - (i+1) * fh
                RoundedRectangle(
                    pos=(self.x, fy), size=(self.width, fh+1),
                    radius=[
                        12 if i == 0       else 0,
                        12 if i == 0       else 0,
                        12 if i == pasos-1 else 0,
                        12 if i == pasos-1 else 0,
                    ]
                )


# ============================================================
# PANTALLA PRINCIPAL
# ============================================================
class PantallaRallies(Screen):
    """Pantalla principal de registro de rallies — compatible con VREN."""

    # ---- Selección actual ----
    
    # NUEVOS CAMPOS VREN
    zona_vren_seleccionada = StringProperty("") # 1 a 26
    zona_vren_destino      = StringProperty("") # 1 a 26
    coords_origen          = ListProperty([])   # [x, y] continuos
    coords_destino         = ListProperty([])   # [x, y] continuos

    jugador_seleccionado = StringProperty("")
    accion_seleccionada  = StringProperty("")
    zona_seleccionada    = StringProperty("")
    zona_destino         = StringProperty("")
    hit_type_sel         = StringProperty("")   # spike|tip|roll|off-speed|dump
    serve_type_sel       = StringProperty("")   # float|jump|jump-float

    tiene_jugador = BooleanProperty(False)
    tiene_accion  = BooleanProperty(False)
    tiene_zona    = BooleanProperty(False)
    tiene_quality = BooleanProperty(False)

    quality_seleccionada = StringProperty("")  # ← AGREGAR

    # ---- Marcador y estado ----
    marcador_us    = NumericProperty(0)
    marcador_rival = NumericProperty(0)
    rally_actual   = NumericProperty(1)
    fase_actual    = StringProperty("SO")
    rotation_id    = NumericProperty(1)

    # ---- Contact number (VREN) ----
    contact_number = NumericProperty(0)   # 1°/2°/3° contacto del rally

    # ---- Jerseys ----
    jersey_pos1   = NumericProperty(0)
    jersey_pos2   = NumericProperty(0)
    jersey_pos3   = NumericProperty(0)
    jersey_pos4   = NumericProperty(0)
    jersey_pos5   = NumericProperty(0)
    jersey_pos6   = NumericProperty(0)
    jersey_libero = NumericProperty(0)

    # ---- Sistema de líbero ----
    modo_cambio_libero    = BooleanProperty(False)
    posicion_actual_libero = StringProperty("")
    jersey_reemplazado    = StringProperty("")

    # ---- Tipo de acción ----
    tipo_accion = StringProperty("")

    # ---- Cancha ----
    modo_zona_destino = BooleanProperty(False)
    
    lbl_header_calidad   = StringProperty("")
    lbl_header_accion    = StringProperty("")
    lbl_header_jugador   = StringProperty("")

    # ---- i18n: labels generales ----
    lbl_partido_titulo   = StringProperty("")
    lbl_rally_set_info   = StringProperty("")
    lbl_fase_badge       = StringProperty("SO")
    lbl_toque_indicador = StringProperty("Toque")   # ← AGREGAR

    # ---- i18n: acciones ----
    lbl_accion_saque     = StringProperty("SAQUE")
    lbl_accion_ataque    = StringProperty("ATAQUE")
    lbl_accion_recepcion = StringProperty("RECEPCIÓN")
    lbl_accion_bloqueo   = StringProperty("BLOQUEO")
    lbl_accion_defensa   = StringProperty("DEFENSA")
    lbl_accion_set       = StringProperty("SET")       # ← NUEVO

    # ---- i18n: tipos ----
    lbl_tipo_float       = StringProperty("Float")
    lbl_tipo_jump        = StringProperty("Jump")
    lbl_tipo_jfloat      = StringProperty("J Float")
    lbl_tipo_spike       = StringProperty("Spike")
    lbl_tipo_tip         = StringProperty("Tip")
    lbl_tipo_roll        = StringProperty("Roll")
    lbl_tipo_offspeed    = StringProperty("Off-Spd")
    lbl_tipo_dump        = StringProperty("Dump")

    # ---- i18n: marcador ----
    lbl_marcador_win     = StringProperty("GANAMOS")
    lbl_marcador_lose    = StringProperty("PERDEMOS")

    # ---- i18n: fin de rally ----
    lbl_fin_rally_label  = StringProperty("Fin del Rally:")
    lbl_fin_rally_hint   = StringProperty("Razón... (Opcional)")

    lbl_cancha_nuestra = StringProperty("")
    lbl_cancha_rival   = StringProperty("")

    # ---- i18n: menú ----
    lbl_menu_ayuda       = StringProperty("AYUDA")
    lbl_menu_rotacion    = StringProperty("ROT")
    lbl_menu_mapas       = StringProperty("MAPAS")
    lbl_menu_sub         = StringProperty("SUB")
    lbl_menu_reporte     = StringProperty("REPORT")
    lbl_menu_nuevo_set   = StringProperty("NEWSET")
    lbl_menu_fin         = StringProperty("END")

    # ---- i18n: quality ----
    lbl_q_ace            = StringProperty("ACE")
    lbl_q_kill           = StringProperty("KILL")
    lbl_q_en_juego       = StringProperty("EN JUEGO")
    lbl_q_bloqueado      = StringProperty("BLOQUEADO")
    lbl_q_error          = StringProperty("ERROR")
    lbl_q_perfecto       = StringProperty("PERFECTO")
    lbl_q_bueno          = StringProperty("BUENO")
    lbl_q_malo           = StringProperty("MALO")
    lbl_q_punto          = StringProperty("PUNTO")
    lbl_q_toque          = StringProperty("TOQUE")
    lbl_q_ninguno        = StringProperty("NINGUNO")

    # ============================================================
    def on_pre_enter(self, *args):
        # i18n textos
        self.lbl_header_jugador     = i18n.t("headers.jugador")
        self.lbl_header_accion      = i18n.t("headers.accion")
        self.lbl_header_zona        = i18n.t("headers.zona")
        self.lbl_header_calidad     = i18n.t("headers.calidad")
        self.lbl_accion_saque       = i18n.t("acciones.saque")
        self.lbl_accion_ataque      = i18n.t("acciones.ataque")
        self.lbl_accion_recepcion   = i18n.t("acciones.recepcion")
        self.lbl_accion_bloqueo     = i18n.t("acciones.bloqueo")
        self.lbl_accion_defensa     = i18n.t("acciones.defensa")
        self.lbl_accion_set         = i18n.t("acciones.set")
        self.lbl_marcador_win       = i18n.t("marcador.ganamos")
        self.lbl_marcador_lose      = i18n.t("marcador.perdemos")
        self.lbl_fin_rally_label    = i18n.t("fin_rally.label")
        self.lbl_fin_rally_hint     = i18n.t("fin_rally.hint")
        self.lbl_menu_ayuda         = i18n.t("menu.ayuda")
        self.lbl_menu_rotacion      = i18n.t("menu.rotacion")
        self.lbl_menu_mapas         = i18n.t("menu.mapas")
        self.lbl_menu_sub           = i18n.t("menu.sub")
        self.lbl_menu_reporte       = i18n.t("menu.reporte")
        self.lbl_menu_nuevo_set     = i18n.t("menu.nuevo_set")
        self.lbl_menu_fin           = i18n.t("menu.fin")
        self.lbl_tipo_float         = i18n.t("tipo.float")
        self.lbl_tipo_jump          = i18n.t("tipo.jump")
        self.lbl_tipo_jfloat        = i18n.t("tipo.jump_float")
        self.lbl_tipo_spike         = i18n.t("tipo.spike")
        self.lbl_tipo_tip           = i18n.t("tipo.tip")
        self.lbl_tipo_roll          = i18n.t("tipo.roll")
        self.lbl_tipo_offspeed      = i18n.t("tipo.off_speed")
        self.lbl_tipo_dump          = i18n.t("tipo.dump")
        self.lbl_q_ace              = i18n.t("quality.ace")
        self.lbl_q_kill             = i18n.t("quality.kill")
        self.lbl_q_en_juego         = i18n.t("quality.en_juego")
        self.lbl_q_bloqueado        = i18n.t("quality.bloqueado")
        self.lbl_q_error            = i18n.t("quality.error")
        self.lbl_q_perfecto         = i18n.t("quality.perfecto")
        self.lbl_q_bueno            = i18n.t("quality.bueno")
        self.lbl_q_malo             = i18n.t("quality.malo")
        self.lbl_q_punto            = i18n.t("quality.punto")
        self.lbl_q_toque            = i18n.t("quality.toque")
        self.lbl_q_ninguno          = i18n.t("quality.ninguno")
        self.lbl_cancha_nuestra     = i18n.t("zonas.nuestra")
        self.lbl_cancha_rival       = i18n.t("zonas.rival")
        self.lbl_toque_indicador = i18n.t("headers.toque")   # ← AGREGAR

        if not hasattr(self.manager, 'set_id'):
            print("❌ Error: No hay set_id en ScreenManager")
            return

        self.set_id = self.manager.set_id
        try:
            self.partido = cargar_partido_en_vivo(self.set_id)
            self._jerseys_fijos = {str(i): self.partido.jersey_map.get(str(i), 0) for i in range(1, 7)}
            self.actualizar_interfaz()
            self.resetear_selecciones()
        except Exception as e:
            print(f"❌ Error al cargar partido: {e}")

        try:
            self.lbl_header_calidad = i18n.t("quality.header")
        except:
            self.lbl_header_calidad = "CALIDAD"
    # ============================================================
    # PASO 1: JUGADOR
    # ============================================================
    def on_player_1(self): self.seleccionar_jugador("1")
    def on_player_2(self): self.seleccionar_jugador("2")
    def on_player_3(self): self.seleccionar_jugador("3")
    def on_player_4(self): self.seleccionar_jugador("4")
    def on_player_5(self): self.seleccionar_jugador("5")
    def on_player_6(self): self.seleccionar_jugador("6")

    def seleccionar_jugador(self, pos):
        if self.modo_cambio_libero:
            if pos in ("1", "5", "6"):
                self.ejecutar_cambio_libero(pos)
            else:
                self.mostrar_error(i18n.t("errores.libero_posicion"))
            self.modo_cambio_libero = False
            return
        self.jugador_seleccionado = pos
        self.tiene_jugador = True
        self._intentar_registrar()

    def toggle_cambio_libero(self):
        if not self.partido.jersey_map.get("q"):
            self.mostrar_error(i18n.t("errores.libero_no_registrado"))
            return
        self.modo_cambio_libero = not self.modo_cambio_libero

    def ejecutar_cambio_libero(self, pos):
        jersey_actual = str(self.partido.jersey_map.get(pos, "")).replace(".0", "")
        jersey_libero = str(self.partido.jersey_map.get("q",  "")).replace(".0", "")
        if jersey_actual == jersey_libero:
            self.partido.jersey_map[pos] = str(self.jersey_reemplazado).replace(".0", "")
            self.jersey_reemplazado = ""
            self.posicion_actual_libero = ""
        else:
            self.jersey_reemplazado = jersey_actual
            self.partido.jersey_map[pos] = jersey_libero
            self.posicion_actual_libero = pos
        self.actualizar_interfaz()

    def seleccionar_libero(self):
        if not self.partido.jersey_map.get("q"):
            self.mostrar_error(i18n.t("errores.libero_no_registrado"))
            return
        self.jugador_seleccionado = "q"
        self.tiene_jugador = True
        self._intentar_registrar()

    # ============================================================
    # PASO 2: ACCIÓN
    # ============================================================
    
    def on_action_serve(self):
        self.accion_seleccionada = "s"
        self.tipo_accion = "serve"
        self.tiene_accion = True
        self.hit_type_sel  = ""
        self.serve_type_sel = ""
        # Si la zona ya estaba seleccionada, activar modo destino
        if self.tiene_zona:
            self.modo_zona_destino = True

    def on_action_attack(self):
        self.accion_seleccionada = "a"
        self.tipo_accion = "attack"
        self.tiene_accion = True
        self.hit_type_sel  = ""
        self.serve_type_sel = ""
        if self.tiene_zona:
            self.modo_zona_destino = True

    def on_action_set(self):
        self.accion_seleccionada = "e"
        self.tipo_accion = "set"
        self.tiene_accion = True
        self.hit_type_sel  = ""
        self.serve_type_sel = ""
        if self.tiene_zona:
            self.modo_zona_destino = True

    def on_action_reception(self):
        self.accion_seleccionada = "r"
        self.tipo_accion = "reception"
        self.tiene_accion = True
        # Limpiar destino si venía de ataque/set/serve
        self.zona_destino = ""
        self.zona_vren_destino = ""
        self.coords_destino = []
        self.modo_zona_destino = False

    def on_action_block(self):
        self.accion_seleccionada = "b"
        self.tipo_accion = "block"
        self.tiene_accion = True
        self.zona_destino = ""
        self.zona_vren_destino = ""
        self.coords_destino = []
        self.modo_zona_destino = False

    def on_action_defense(self):
        self.accion_seleccionada = "d"
        self.tipo_accion = "dig"
        self.tiene_accion = True
        self.zona_destino = ""
        self.zona_vren_destino = ""
        self.coords_destino = []
        self.modo_zona_destino = False

    # ============================================================
    # TIPO DE ACCIÓN (hit_type / serve_type) — VREN
    # ============================================================
    def on_serve_type(self, tipo):
        """Selecciona el tipo de saque: float / jump / jump-float."""
        self.serve_type_sel = tipo
        print(f"🏐 Serve type: {tipo}")

    def on_hit_type(self, tipo):
        """Selecciona el tipo de golpe: spike / tip / roll / off-speed / dump."""
        self.hit_type_sel = tipo
        print(f"🏐 Hit type: {tipo}")

    # ============================================================
    # PASO 3: ZONA — toque directo en CanchaInteractiva
    # ============================================================

    def on_court_touch(self, zona_6, es_rival, px_pos, zona_vren=None, coords=None):
        cancha = self.ids.get('cancha_widget')

        if not es_rival:
            if self.modo_zona_destino and self.tipo_accion == "set":
                # SET: nuestra cancha también es destino válido (pase al rematador)
                self.zona_destino = zona_6
                self.zona_vren_destino = zona_vren if zona_vren else ""
                self.coords_destino = coords if coords else []
                self.modo_zona_destino = False
                if cancha: cancha.marcar_destino(px_pos)
                self._intentar_registrar()
            else:
                # Zona ORIGEN normal
                self.zona_seleccionada = zona_6
                self.zona_vren_seleccionada = zona_vren if zona_vren else ""
                self.coords_origen = coords if coords else []
                self.tiene_zona = True
                if cancha: cancha.marcar_origen(px_pos)

                if self.tipo_accion in ("attack", "set", "serve"):
                    self.modo_zona_destino = True
                elif self.tipo_accion:
                    self.zona_destino = ""
                    self.zona_vren_destino = ""
                    self.coords_destino = []
                    self.modo_zona_destino = False
                    self._intentar_registrar()

        else:
            if self.tipo_accion in ("attack", "set", "serve"):
                self.zona_destino = zona_6
                self.zona_vren_destino = zona_vren if zona_vren else ""
                self.coords_destino = coords if coords else []
                self.modo_zona_destino = False
                if cancha: cancha.marcar_destino(px_pos)
                self._intentar_registrar()
                
    # ============================================================
    # PASO 4: QUALITY → registra la acción
    # ============================================================
    def _intentar_registrar(self):
        if not (self.tiene_jugador and self.tiene_accion and
                self.tiene_zona and self.tiene_quality):
            return

        codigo = f"{self.accion_seleccionada}{self.jugador_seleccionado}{self.zona_seleccionada}{self.quality_seleccionada}"
        self.contact_number = min(self.contact_number + 1, 3)

        extra_kwargs = {
            "zone_dest":      self.zona_destino if self.zona_destino else None,
            "hit_type":       self.hit_type_sel if self.hit_type_sel else None,
            "serve_type":     self.serve_type_sel if self.serve_type_sel else None,
            "contact_number": self.contact_number,
            "zone_vren":      self.zona_vren_seleccionada,
            "zone_dest_vren": self.zona_vren_destino if self.zona_vren_destino else None,
            "coords_origin":  self.coords_origen,
            "coords_dest":    self.coords_destino
        }

        try:
            registrar_accion(self.partido, self.set_id, codigo, **extra_kwargs)
            if self.tipo_accion in ("serve", "attack"):
                self.contact_number = 0

            # Reset lógico INMEDIATO — evita doble registro durante el delay
            self.jugador_seleccionado = ""
            self.accion_seleccionada  = ""
            self.quality_seleccionada = ""
            self.tiene_jugador  = False
            self.tiene_accion   = False
            self.tiene_zona     = False
            self.tiene_quality  = False
            self.tipo_accion    = ""
            self.hit_type_sel   = ""
            self.serve_type_sel = ""
            self.zona_seleccionada      = ""
            self.zona_destino           = ""
            self.zona_vren_seleccionada = ""
            self.zona_vren_destino      = ""
            self.coords_origen  = []
            self.coords_destino = []
            self.modo_zona_destino = False

            self.actualizar_interfaz()
            print(f"✅ Acción guardada!")

            # Solo la limpieza VISUAL de la cancha se retrasa
            Clock.schedule_once(lambda dt: self._limpiar_feedback_cancha(), 0.6)

        except Exception as e:
            self.mostrar_error(f"Error: {e}")

    def _limpiar_feedback_cancha(self):
        cancha = self.ids.get('cancha_widget')
        if cancha:
            cancha.limpiar_feedback()

    def _limpiar_tras_registro(self):
        self.resetear_selecciones()
        cancha = self.ids.get('cancha_widget')
        if cancha:
            cancha.limpiar_feedback()        

    def on_quality(self, quality_code):
        self.quality_seleccionada = quality_code
        self.tiene_quality = True
        self._intentar_registrar()

    # ============================================================
    # MARCADOR
    # ============================================================
    
    def on_lose_pressed(self):
        self.contact_number = 0  # <--- NUEVO: Reiniciar toques
        try:
            registrar_punto(self.partido, self.set_id, "THEM")
            self.resetear_selecciones()
            self.actualizar_interfaz()
        except Exception as e:
            self.mostrar_error(f"Error: {e}")

    def on_win_pressed(self):
        self.contact_number = 0  # <--- NUEVO: Reiniciar toques
        try:
            registrar_punto(self.partido, self.set_id, "US")
            self.resetear_selecciones()
            self.actualizar_interfaz()
        except Exception as e:
            self.mostrar_error(f"Error: {e}")

    # ============================================================
    # MENÚ
    # ============================================================
    def on_undo_pressed(self):
        self.contact_number = 0  # <--- NUEVO: Por seguridad al deshacer
        try:
            if undo(self.partido, self.set_id):
                self.resetear_selecciones()
                self.actualizar_interfaz()
            else:
                self.mostrar_error(i18n.t("errores.nada_que_deshacer"))
        except Exception as e:
            self.mostrar_error(f"Error: {e}")

    def on_help_pressed(self):    PopupAyuda().open()
    def on_rot_pressed(self):     PopupRotacion(self).open()
    def on_map_pressed(self):     PopupMapa(self).open()
    def on_report_pressed(self):  PopupReporte(self).open()
    def on_sub_pressed(self):
        if not hasattr(self, 'partido'):
            self.mostrar_error(i18n.t("errores.no_partido"))
            return
        PopupSustitucion(self).open()

    def on_newset_pressed(self):
        if not hasattr(self, 'partido'):
            self.mostrar_error(i18n.t("errores.no_partido"))
            return
        self.resetear_selecciones()
        self.manager.match_id = self.partido.match_id
        self.manager.numero_set_proximo = self.partido.set_actual + 1
        self.manager.current = "alineacion"

    def on_end_pressed(self):
        self.manager.current = "inicio"

    def ejecutar_sustitucion(self, pos, jersey_sale, jersey_entra):
        from APP.SERVICIOS.rally_service import guardar_evento
        self.partido.jersey_map[pos] = jersey_entra
        evento_sub = {
            "type": "sub", "ts": int(time.time()),
            "set": self.partido.set_actual, "rally": self.partido.rally_actual,
            "pos": pos, "jersey_out": jersey_sale, "jersey_in": jersey_entra,
            "score_us": self.partido.puntos_us, "score_them": self.partido.puntos_rival,
        }
        try:
            guardar_evento(self.set_id, self.partido.rally_actual, evento_sub)
            self.actualizar_interfaz()
        except Exception as e:
            self.mostrar_error(f"Error: {e}")
            self.partido.jersey_map[pos] = jersey_sale

    # ============================================================
    # HELPERS
    # ============================================================
    def _reset_zona_state(self):
        self.zona_seleccionada = ""
        self.zona_destino      = ""
        self.zona_vren_seleccionada = ""
        self.zona_vren_destino = ""
        self.coords_origen     = []
        self.coords_destino    = []
        self.tiene_zona        = False
        self.modo_zona_destino = False
        if self.ids.get('cancha_widget'):
            self.ids.cancha_widget.limpiar_feedback()

    def resetear_selecciones(self):
        self.jugador_seleccionado = ""
        self.accion_seleccionada  = ""
        self.quality_seleccionada = ""   # ← AGREGAR
        self.tiene_jugador = False
        self.tiene_accion  = False
        self.tiene_quality  = False      # ← AGREGAR
        self.tipo_accion   = ""
        self.hit_type_sel  = ""
        self.serve_type_sel= ""
        self._reset_zona_state()
        
        if self.ids.get('spinner_fin_rally'):
            self.ids.spinner_fin_rally.text = self.lbl_fin_rally_hint

    def actualizar_interfaz(self):
        self.marcador_us    = self.partido.puntos_us
        self.marcador_rival = self.partido.puntos_rival
        self.rally_actual   = self.partido.rally_actual
        self.fase_actual    = self.partido.fase
        self.rotation_id    = self.partido.rotation_id

        match_name = f"{getattr(self.manager, 'team_name', '')} vs {getattr(self.manager, 'opponent_name', '')}"
        self.lbl_partido_titulo = match_name
        self.lbl_rally_set_info = f"Rally {self.rally_actual} · Set {self.partido.set_actual}"
        self.lbl_fase_badge     = self.fase_actual

        # Actualizar número de jersey en cada posición fija 1-6
        for i in range(1, 7):
            fijos = getattr(self, '_jerseys_fijos', {})
            val = fijos.get(str(i)) or self.partido.jersey_map.get(str(i), "")
            try:
                numero = int(float(val)) if val else 0
            except (ValueError, TypeError):
                numero = 0
            setattr(self, f"jersey_pos{i}", numero)

        # Líbero en banca
        val_q = self.partido.jersey_map.get("q", "")
        try:
            jersey_libero = int(float(val_q)) if val_q else 0
        except (ValueError, TypeError):
            jersey_libero = 0
        self.jersey_libero = jersey_libero

        if "btn_banca_libero" in self.ids and "lbl_banca_libero" in self.ids:
            if not jersey_libero:
                self.ids.btn_banca_libero.opacity  = 0
                self.ids.btn_banca_libero.disabled = True
                self.ids.lbl_banca_libero.text     = ""
            else:
                self.ids.btn_banca_libero.opacity  = 1
                self.ids.btn_banca_libero.disabled = False
                self.ids.lbl_banca_libero.text     = str(jersey_libero)
                self.ids.lbl_banca_libero.color    = (1, 1, 1, 1)

    def mostrar_error(self, mensaje):
        print(f"⚠️ {mensaje}")
        PopupError(mensaje=mensaje).open()

    def on_win_pressed(self):
        self.contact_number = 0
        try:
            razon = self.ids.spinner_fin_rally.text
            razon = razon if razon != self.lbl_fin_rally_hint else None
            registrar_punto(self.partido, self.set_id, "US", winning_reason=razon)
            self.resetear_selecciones()
            self.actualizar_interfaz()
        except Exception as e:
            self.mostrar_error(f"Error: {e}")

    def on_lose_pressed(self):
        self.contact_number = 0
        try:
            razon = self.ids.spinner_fin_rally.text
            razon = razon if razon != self.lbl_fin_rally_hint else None
            registrar_punto(self.partido, self.set_id, "THEM", winning_reason=razon)
            self.resetear_selecciones()
            self.actualizar_interfaz()
        except Exception as e:
            self.mostrar_error(f"Error: {e}")