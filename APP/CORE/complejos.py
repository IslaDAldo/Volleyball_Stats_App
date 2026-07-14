
"""
Sistema de inferencia de complejos tácticos de voleibol.

Complejos (según metodología europea):
- K0: Saque
- KI: Side-Out (recibimos y atacamos)
- KII: Primer contraataque (defendemos y contraatacamos)
- KIII: Segundo contraataque (transiciones múltiples)
- KIV: Cobertura (después de ataque bloqueado/defendido)
- KV: Free ball (ataque después de balón fácil)

Usa ContextoRally para tracking del estado del rally.
"""

from typing import Dict, Any
from APP.CORE.contexto_rally import ContextoRally


def assign_complex_for_action(
    parsed: Dict[str, Any],
    ctx: ContextoRally,
    fase: str
) -> str:
    """
    Asigna complejo táctico a una acción según contexto.
    
    Args:
        parsed: Acción parseada (del parser)
        ctx: Contexto del rally actual
        fase: Fase actual ("SO" o "BP")
    
    Returns:
        Código del complejo ("K0", "KI", "KII", etc.)
    
    Lógica de inferencia:
        1. Saque → K0 (siempre)
        2. Marcadores forzados (kv/c) → usar esos
        3. pending_oa (rival atacó) → KII o KIII
        4. Fallback: SO→KI, BP→KII
    
    Example:
        >>> parsed = {"skill": "serve", ...}
        >>> ctx = ContextoRally()
        >>> assign_complex_for_action(parsed, ctx, "BP")
        'K0'
    """
    skill = parsed["skill"]
    
    # 1. Saque siempre es K0
    if skill == "serve":
        ctx.current_complex = "K0"
        return "K0"
    
    # 2. Complejos forzados manualmente
    if ctx.force_kv:
        ctx.current_complex = "KV"
        return "KV"
    
    if ctx.force_kiv:
        ctx.current_complex = "KIV"
        return "KIV"
    
    # 3. Si rival atacó (marcador 'oa')
    if ctx.pending_oa:
        # Primera transición → KII, subsecuentes → KIII
        complex_ = "KII" if ctx.transition_count == 0 else "KIII"
        ctx.transition_count += 1
        ctx.pending_oa = False
        ctx.current_complex = complex_
        return complex_
    
    # 4. Si ya hay complejo asignado, mantenerlo
    if ctx.current_complex is not None:
        return ctx.current_complex
    
    # 5. Fallback según fase inicial
    if fase == "SO":
        # Recibiendo → Side-Out
        ctx.current_complex = "KI"
        return "KI"
    else:
        # Sacando → Contraataque
        ctx.current_complex = "KII"
        return "KII"


def apply_marker(ctx: ContextoRally, marker: str) -> None:
    """
    Aplica marcador de transición al contexto.
    
    Marcadores disponibles:
        'oa': Opponent Attack (rival atacó, rally continúa)
        'kv': Forzar KV (free ball)
        'c': Forzar KIV (cobertura)
    
    Args:
        ctx: Contexto del rally a modificar
        marker: Código del marcador
    
    Raises:
        ValueError: Si marcador no reconocido
    
    Example:
        >>> ctx = ContextoRally()
        >>> apply_marker(ctx, 'oa')
        >>> ctx.pending_oa
        True
    """
    marker = marker.lower().strip()
    
    if marker == "oa":
        # Rival atacó, rally continúa
        ctx.pending_oa = True
        
    elif marker == "kv":
        # Free ball → KV
        ctx.force_kv = True
        ctx.force_kiv = False
        ctx.current_complex = "KV"
        
    elif marker == "c":
        # Cobertura → KIV
        ctx.force_kiv = True
        ctx.force_kv = False
        ctx.current_complex = "KIV"
        
    else:
        raise ValueError(
            f"Marcador desconocido: '{marker}'. "
            f"Usa: 'oa', 'kv', o 'c'"
        )


def get_complex_description(complex_code: str) -> str:
    """
    Retorna descripción legible del complejo.
    
    Args:
        complex_code: Código ("K0", "KI", etc.)
    
    Returns:
        Descripción textual
    
    Example:
        >>> get_complex_description("KI")
        'Side-Out (recepción → ataque)'
    """
    descriptions = {
        "K0": "Saque",
        "KI": "Side-Out (recepción → ataque)",
        "KII": "Primer contraataque",
        "KIII": "Segundo contraataque",
        "KIV": "Cobertura",
        "KV": "Free ball",
    }
    
    return descriptions.get(complex_code, "Desconocido")


def is_valid_complex(complex_code: str) -> bool:
    """
    Valida si un código de complejo es válido.
    
    Args:
        complex_code: Código a validar
    
    Returns:
        True si es válido
    
    Example:
        >>> is_valid_complex("KI")
        True
        >>> is_valid_complex("KX")
        False
    """
    return complex_code in VALID_COMPLEXES


# Constantes
VALID_COMPLEXES = ["K0", "KI", "KII", "KIII", "KIV", "KV"]

COMPLEX_DESCRIPTIONS = {
    "K0": "Saque",
    "KI": "Side-Out",
    "KII": "Contraataque 1",
    "KIII": "Contraataque 2+",
    "KIV": "Cobertura",
    "KV": "Free Ball",
}