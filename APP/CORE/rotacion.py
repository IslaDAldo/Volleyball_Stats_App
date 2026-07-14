
"""
Sistema de rotación de voleibol.

Implementa:
- Rotación estándar (sentido horario)
- Detección de cuándo rotar automáticamente
- Manejo de rotation_id cíclico (1-6)
"""

from typing import Dict


def rotate_mapping(old_map: Dict[str, int]) -> Dict[str, int]:
    """
    Rota el mapping de posiciones según reglas de voleibol.
    
    Rotación en sentido horario (vista desde arriba):
    - Pos 1 ← Pos 6 (zaguero derecho → delantero derecho)
    - Pos 2 ← Pos 1 (delantero derecho → delantero centro)
    - Pos 3 ← Pos 2 (delantero centro → delantero izquierdo)
    - Pos 4 ← Pos 3 (delantero izquierdo → zaguero izquierdo)
    - Pos 5 ← Pos 4 (zaguero izquierdo → zaguero centro)
    - Pos 6 ← Pos 5 (zaguero centro → zaguero derecho)
    - Líbero (q) NO rota
    
    Args:
        old_map: Dict {pos -> jersey} actual
    
    Returns:
        Nuevo dict con posiciones rotadas
    
    Example:
        >>> old = {"1": 12, "2": 5, "3": 7, "4": 15, "5": 9, "6": 3, "q": 1}
        >>> new = rotate_mapping(old)
        >>> new
        {'1': 3, '2': 12, '3': 5, '4': 7, '5': 15, '6': 9, 'q': 1}
    """
    new_map = dict(old_map)
    
    # Rotación horaria
    new_map["1"] = old_map["6"]
    new_map["2"] = old_map["1"]
    new_map["3"] = old_map["2"]
    new_map["4"] = old_map["3"]
    new_map["5"] = old_map["4"]
    new_map["6"] = old_map["5"]
    
    # Líbero permanece igual (ya copiado en dict(old_map))
    
    return new_map


def bump_rotation_id(rotation_id: int) -> int:
    """
    Incrementa rotation_id de forma cíclica (1→2→3→4→5→6→1).
    
    Args:
        rotation_id: ID actual (1-6)
    
    Returns:
        Siguiente rotation_id
    
    Example:
        >>> bump_rotation_id(1)
        2
        >>> bump_rotation_id(6)
        1
    """
    return 1 if rotation_id >= 6 else rotation_id + 1


def debe_rotar_automaticamente(ganador: str, fase_inicial: str) -> bool:
    """
    Determina si debe aplicarse rotación automática.
    
    Regla de voleibol:
    - Se rota cuando ganamos un punto estando en RECEPCIÓN (SO = Side-Out)
    - Esto significa que recuperamos el saque → rotamos antes del siguiente rally
    
    Args:
        ganador: "US" o "THEM"
        fase_inicial: "SO" (recepción) o "BP" (saque)
    
    Returns:
        True si debe rotar
    
    Examples:
        >>> debe_rotar_automaticamente("US", "SO")
        True  # ✅ Ganamos recibiendo → rotamos
        
        >>> debe_rotar_automaticamente("US", "BP")
        False  # ❌ Ganamos sacando → NO rotamos
        
        >>> debe_rotar_automaticamente("THEM", "SO")
        False  # ❌ Perdimos → NO rotamos
    """
    return ganador == "US" and fase_inicial == "SO"


def calcular_nueva_fase(ganador: str) -> str:
    """
    Calcula la fase para el siguiente rally.
    
    Args:
        ganador: "US" o "THEM"
    
    Returns:
        "BP" si ganamos (sacamos), "SO" si perdimos (recibimos)
    
    Examples:
        >>> calcular_nueva_fase("US")
        'BP'
        
        >>> calcular_nueva_fase("THEM")
        'SO'
    """
    return "BP" if ganador == "US" else "SO"


def validar_rotation_id(rotation_id: int) -> bool:
    """
    Valida que rotation_id esté en rango válido (1-6).
    
    Args:
        rotation_id: ID a validar
    
    Returns:
        True si es válido
    
    Example:
        >>> validar_rotation_id(3)
        True
        >>> validar_rotation_id(7)
        False
    """
    return 1 <= rotation_id <= 6


def get_posicion_sacador(rotation_id: int) -> str:
    """
    Retorna la posición que saca según rotation_id.
    
    En voleibol, siempre saca la posición 1 (zaguero derecho).
    
    Args:
        rotation_id: ID de rotación (no usado, pero útil para debug)
    
    Returns:
        Siempre "1"
    
    Note:
        Esta función es principalmente para claridad de código.
        El sacador siempre es posición 1 independiente del rotation_id.
    """
    return "1"


def obtener_posiciones_fila_delantera() -> list:
    """
    Retorna las posiciones de fila delantera.
    
    Returns:
        ["4", "3", "2"] (izquierda, centro, derecha)
    """
    return ["4", "3", "2"]


def obtener_posiciones_fila_trasera() -> list:
    """
    Retorna las posiciones de fila trasera.
    
    Returns:
        ["5", "6", "1"] (izquierda, centro, derecha)
    """
    return ["5", "6", "1"]