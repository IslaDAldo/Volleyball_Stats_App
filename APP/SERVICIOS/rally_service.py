
"""
Servicio para gestión de eventos de rally.

Guarda eventos rally por rally en tabla rally_events como JSON.
Tipos de eventos:
- action: Acciones de juego (saque, ataque, etc.)
- marker: Marcadores de transición (oa, kv, c)
- rally_end: Fin de rally (ganador, marcador)
- rot: Rotaciones (automáticas o manuales)

Basado en arquitectura event sourcing del prototipo.
"""

import json
import time
from typing import Dict, Any, List, Optional
from APP.DATA.database import get_connection


def guardar_evento(set_id: int, rally_number: int, evento: Dict[str, Any]) -> int:
    """
    Guarda un evento en rally_events.
    
    Args:
        set_id: ID del set
        rally_number: Número del rally
        evento: Dict con datos del evento
    
    Returns:
        event_id: ID del evento creado
    """
    conn = get_connection()
    cursor = conn.cursor()

    event_type     = evento.get("type", "unknown")
    rally_step     = evento.get("rally_step", 0)
    contact_number = evento.get("contact_number", 0)
    team           = evento.get("team", "US")
    device_id      = evento.get("device_id", "A")
    sincronizado   = evento.get("sincronizado", 1)
    created_at     = int(time.time())

    data_json = json.dumps(evento, ensure_ascii=False)

    cursor.execute("""
        INSERT INTO rally_events (
            set_id, rally_number, rally_step,
            contact_number,
            event_type, data,
            team, device_id, sincronizado,
            created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        set_id, rally_number, rally_step,
        contact_number,
        event_type, data_json,
        team, device_id, sincronizado,
        created_at
    ))

    event_id = cursor.lastrowid
    conn.commit()
    conn.close()

    return event_id


def obtener_eventos_del_set(set_id: int) -> List[Dict[str, Any]]:
    """
    Obtiene todos los eventos de un set.
    
    Args:
        set_id: ID del set
    
    Returns:
        Lista de eventos ordenados por rally y rally_step
    
    Example:
        >>> eventos = obtener_eventos_del_set(set_id)
        >>> for evento in eventos:
        ...     print(evento['type'], evento.get('skill'))
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, rally_number, rally_step, event_type, data, created_at
        FROM rally_events
        WHERE set_id = ?
        ORDER BY rally_number, rally_step, id
    """, (set_id,))

    rows = cursor.fetchall()
    conn.close()

    eventos = []
    for event_id, rally_num, rally_step, event_type, data_json, created_at in rows:
        evento = json.loads(data_json)
        evento["_event_id"] = event_id  # Agregar ID para referencia
        eventos.append(evento)

    return eventos


def obtener_eventos_del_rally(set_id: int, rally_number: int) -> List[Dict[str, Any]]:
    """
    Obtiene todos los eventos de un rally específico.
    
    Args:
        set_id: ID del set
        rally_number: Número del rally
    
    Returns:
        Lista de eventos del rally ordenados por rally_step
    
    Example:
        >>> eventos = obtener_eventos_del_rally(set_id, 5)
        >>> print(f"Rally 5 tuvo {len(eventos)} eventos")
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, rally_step, event_type, data, created_at
        FROM rally_events
        WHERE set_id = ? AND rally_number = ?
        ORDER BY rally_step, id
    """, (set_id, rally_number))

    rows = cursor.fetchall()
    conn.close()

    eventos = []
    for event_id, rally_step, event_type, data_json, created_at in rows:
        evento = json.loads(data_json)
        evento["_event_id"] = event_id
        eventos.append(evento)

    return eventos


def eliminar_ultimo_evento(set_id: int) -> Optional[Dict]:
    """Ahora retorna el evento eliminado (o None) en vez de bool."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, data FROM rally_events
        WHERE set_id = ?
        ORDER BY id DESC          -- ← LIFO real
        LIMIT 1
    """, (set_id,))

    resultado = cursor.fetchone()
    if not resultado:
        conn.close()
        return None

    event_id, data_json = resultado
    cursor.execute("DELETE FROM rally_events WHERE id = ?", (event_id,))
    conn.commit()
    conn.close()

    evento = json.loads(data_json)
    return evento


def contar_eventos_del_set(set_id: int) -> int:
    """
    Cuenta total de eventos en un set.
    
    Args:
        set_id: ID del set
    
    Returns:
        Número total de eventos
    
    Example:
        >>> total = contar_eventos_del_set(set_id)
        >>> print(f"El set tiene {total} eventos registrados")
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM rally_events WHERE set_id = ?", (set_id,))
        count = cursor.fetchone()[0]
    # ¡No necesitas conn.close(), se hace solo!
    return count


def obtener_ultimo_rally_number(set_id: int) -> int:
    """
    Obtiene el número del último rally registrado.
    
    Args:
        set_id: ID del set
    
    Returns:
        Número del último rally (0 si no hay eventos)
    
    Example:
        >>> ultimo_rally = obtener_ultimo_rally_number(set_id)
        >>> print(f"Último rally registrado: {ultimo_rally}")
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT MAX(rally_number) FROM rally_events WHERE set_id = ?
    """, (set_id,))

    resultado = cursor.fetchone()[0]
    conn.close()

    return resultado if resultado else 0


def obtener_eventos_por_tipo(set_id: int, event_type: str) -> List[Dict[str, Any]]:
    """
    Filtra eventos por tipo.
    
    Args:
        set_id: ID del set
        event_type: Tipo de evento ("action", "marker", "rally_end", "rot")
    
    Returns:
        Lista de eventos del tipo especificado
    
    Example:
        >>> rallies_terminados = obtener_eventos_por_tipo(set_id, "rally_end")
        >>> print(f"Se jugaron {len(rallies_terminados)} rallies")
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, rally_number, rally_step, data, created_at
        FROM rally_events
        WHERE set_id = ? AND event_type = ?
        ORDER BY rally_number, rally_step
    """, (set_id, event_type))

    rows = cursor.fetchall()
    conn.close()

    eventos = []
    for event_id, rally_num, rally_step, data_json, created_at in rows:
        evento = json.loads(data_json)
        evento["_event_id"] = event_id
        eventos.append(evento)

    return eventos