"""
Modelo del partido en vivo.

Encapsula el estado completo del partido actual.
"""

from dataclasses import dataclass, field
from typing import Dict
from uuid import uuid4

from .contexto_rally import ContextoRally


@dataclass
class ModeloPartido:
    """
    Estado completo del partido en curso.
    
    Atributos:
        match_id: UUID del partido
        set_actual: Número del set actual
        rally_actual: Número del rally actual
        fase: "SO" (recibiendo) o "BP" (sacando)
        puntos_us: Marcador nuestro
        puntos_rival: Marcador rival
        rotation_id: ID de rotación (1-6)
        jersey_map: Mapeo posición → número de camiseta
        contexto: Contexto del rally para complejos
    """
    
    match_id: str = field(default_factory=lambda: str(uuid4()))
    
    set_actual: int = 0
    rally_actual: int = 1
    
    fase: str = "SO"  # "SO" o "BP"
    puntos_us: int = 0
    puntos_rival: int = 0
    
    rotation_id: int = 1
    
    jersey_map: Dict[str, int] = field(default_factory=lambda: {
        str(i): 0 for i in range(1, 7)
    } | {"q": 0})
    
    contexto: ContextoRally = field(default_factory=ContextoRally)
    
    def get_jersey(self, pos: str) -> int:
        """
        Obtiene el jersey de una posición.
        
        Args:
            pos: Posición ("1"-"6" o "q")
        
        Returns:
            Número de camiseta
        
        Raises:
            ValueError: Si la posición no tiene jersey asignado
        """
        jersey = self.jersey_map.get(pos, 0)
        if jersey == 0:
            raise ValueError(
                f"La posición '{pos}' no tiene jersey asignado. "
                f"Verifica la alineación inicial."
            )
        return jersey
    
    def actualizar_marcador(self, ganador: str):
        """
        Actualiza el marcador según quién ganó el punto.
        
        Args:
            ganador: "US" o "THEM"
        """
        if ganador == "US":
            self.puntos_us += 1
        else:
            self.puntos_rival += 1
    
    def avanzar_rally(self):
        """Avanza al siguiente rally y resetea contexto."""
        self.rally_actual += 1
        self.contexto.reset()
    
    def actualizar_fase(self, ganador: str):
        """
        Actualiza la fase para el siguiente rally según quién ganó.
        
        Args:
            ganador: "US" o "THEM"
        """
        self.fase = "BP" if ganador == "US" else "SO"
    
    def aplicar_rotacion(self, nuevo_map: Dict[str, int], nuevo_rotation_id: int):
        """
        Aplica una rotación al estado actual.
        
        Args:
            nuevo_map: Nuevo mapeo de posiciones
            nuevo_rotation_id: Nuevo ID de rotación
        """
        self.jersey_map = nuevo_map
        self.rotation_id = nuevo_rotation_id
    
    def generar_mapa_rotacion_horaria(self) -> Dict[str, int]:
        """
        Calcula el nuevo mapa de posiciones rotando en sentido horario (Clockwise).
        El jugador en 1 pasa a 6, 6 a 5, 5 a 4, 4 a 3, 3 a 2, y 2 a 1.
        
        Returns:
            Dict[str, int]: El nuevo mapa de posiciones
        """
        actual = self.jersey_map
        
        nuevo_map = {
            "1": actual["2"],  # El que estaba en 2 baja al saque (Zona 1)
            "2": actual["3"],  # El que estaba en 3 se mueve a la derecha (Zona 2)
            "3": actual["4"],  # El que estaba en 4 se mueve al centro (Zona 3)
            "4": actual["5"],  # El que estaba en 5 sube a la red (Zona 4)
            "5": actual["6"],  # El que estaba en 6 se mueve a la izquierda (Zona 5)
            "6": actual["1"],  # El que estaba en 1 se mueve al centro atrás (Zona 6)
            "q": actual.get("q", 0) # Mantenemos la llave "q" por si la usas para acomodador/libero
        }
        
        return nuevo_map

    def resetear_set(self):
        """Resetea el estado para un nuevo set."""
        self.rally_actual = 1
        self.puntos_us = 0
        self.puntos_rival = 0
        self.contexto.reset()