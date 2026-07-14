from dataclasses import dataclass
from typing import Optional

@dataclass
class ContextoRally:
    rally_step: int = 0
    contact_counter: int = 0      # <--- NUEVO: Contador de toques VREN (1, 2, 3)
    pending_oa: bool = False
    transition_count: int = 0
    force_kv: bool = False
    force_kiv: bool = False
    current_complex: Optional[str] = None

    def reset(self):
        """Resetea todo el contexto al terminar un rally."""
        self.rally_step = 0
        self.contact_counter = 0  # <--- NUEVO: Fase 2 - Reset en rally_end
        self.pending_oa = False
        self.transition_count = 0
        self.force_kv = False
        self.force_kiv = False
        self.current_complex = None

    def registrar_contacto(self):
        """Incrementa el número de contacto en la posesión actual."""
        self.contact_counter += 1
        if self.contact_counter > 3:
            # Requisito de la Fase 2: Advertencia si pasa de 3 toques (opcional para logs)
            print("⚠️ Advertencia: Se han registrado más de 3 contactos en esta posesión.")

    def cambio_de_posesion(self):
        """Resetea el contador de contactos cuando el balón cruza la red."""
        self.contact_counter = 0