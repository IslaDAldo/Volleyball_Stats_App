from kivy.uix.screenmanager import Screen
from kivy.properties import StringProperty

from APP.SERVICIOS.set_service import crear_set_con_alineacion
from APP.CORE.i18n import i18n

class PantallaAlineacion(Screen):

    lbl_titulo          = StringProperty("Alineación Inicial")
    lbl_fase_inicial    = StringProperty("Fase Inicial:")
    lbl_con_saque       = StringProperty("Con Saque")
    lbl_en_recepcion    = StringProperty("En Recepción")
    lbl_pos1            = StringProperty("Pos 1")
    lbl_pos2            = StringProperty("Pos 2")
    lbl_pos3            = StringProperty("Pos 3")
    lbl_pos4            = StringProperty("Pos 4")
    lbl_pos5            = StringProperty("Pos 5")
    lbl_pos6            = StringProperty("Pos 6")
    lbl_libero          = StringProperty("Líbero (q)")
    lbl_guardar         = StringProperty("Guardar Alineación")
    lbl_volver          = StringProperty("< Volver")

    def on_pre_enter(self, *args):
        for i in range(1, 7):
            self.ids[f'pos{i}'].text = ""
        self.ids.posq.text = ""

        self.lbl_titulo       = i18n.t("alineacion.titulo")
        self.lbl_fase_inicial = i18n.t("alineacion.fase_inicial")
        self.lbl_con_saque    = i18n.t("alineacion.con_saque")
        self.lbl_en_recepcion = i18n.t("alineacion.en_recepcion")
        self.lbl_pos1         = i18n.t("alineacion.pos", fallback="Pos") + " 1"
        self.lbl_pos2         = i18n.t("alineacion.pos", fallback="Pos") + " 2"
        self.lbl_pos3         = i18n.t("alineacion.pos", fallback="Pos") + " 3"
        self.lbl_pos4         = i18n.t("alineacion.pos", fallback="Pos") + " 4"
        self.lbl_pos5         = i18n.t("alineacion.pos", fallback="Pos") + " 5"
        self.lbl_pos6         = i18n.t("alineacion.pos", fallback="Pos") + " 6"
        self.lbl_libero       = i18n.t("alineacion.libero")
        self.lbl_guardar      = i18n.t("alineacion.guardar")
        self.lbl_volver       = i18n.t("general.volver")
        self.ids.radio_saque.active = True
        self.fase_inicial = "BP"

    def on_enter(self):
        self.ids.radio_saque.active = True
        self.fase_inicial = "BP"

    def seleccionar_fase(self, fase):
        self.fase_inicial = fase
        print(f"📍 Fase inicial: {fase}")

    def guardar_alineacion(self):
        """Valida, guarda la alineación y navega a rallies."""
        match_id = self.manager.match_id
        fase_inicial = getattr(self, 'fase_inicial', 'BP')

        mapping = {
            "1": self.ids.pos1.text,
            "2": self.ids.pos2.text,
            "3": self.ids.pos3.text,
            "4": self.ids.pos4.text,
            "5": self.ids.pos5.text,
            "6": self.ids.pos6.text,
            "q": self.ids.posq.text,
        }

        for k, v in mapping.items():
            if k == "q":
                if v.strip() and not v.isdigit():
                    print(i18n.t("alineacion.error_libero"))
                    return
                continue
            if not v.strip():
                print(i18n.t("alineacion.error_vacia").format(k))
                return
            if not v.isdigit():
                print(i18n.t("alineacion.error_invalida").format(k))
                return

        jerseys_cancha = [v.strip() for k, v in mapping.items()
                          if k != "q" and v.strip()]
        if len(jerseys_cancha) != len(set(jerseys_cancha)):
            print(i18n.t("alineacion.error_duplicados"))
            return

        if not mapping["q"].strip():
            del mapping["q"]

        set_id = crear_set_con_alineacion(match_id, mapping, fase_inicial)
        print(f"✅ Alineación guardada | Fase: {fase_inicial} | Set ID: {set_id}")

        self.manager.set_id = set_id
        self.manager.current = "rallies"