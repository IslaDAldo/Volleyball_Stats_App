"""
Servicio para gestión de partidos (matches).

Funciones:
- crear_partido(): Crea nuevo partido con UUID
- listar_partidos(): Lista partidos ordenados por fecha
- obtener_partido(): Obtiene info de un partido específico
- eliminar_partido(): Elimina partido y datos relacionados
"""

import time
import uuid

from APP.DATA.database import get_connection

def crear_partido(team_name: str, opponent_name: str) -> str:
    """
    Crea un nuevo partido en la base de datos.
    
    Args:
        team_name: Nombre del equipo local
        opponent_name: Nombre del equipo rival
    
    Returns:
        match_id: UUID del partido creado (string)
    
    Example:
        >>> match_id = crear_partido("Tigres", "Leones")
        >>> print(match_id)
        'a1b2c3d4-...'
    """
    match_id = str(uuid.uuid4())
    created_at = int(time.time())

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO matches (match_id, team_name, opponent_name, created_at)
        VALUES (?, ?, ?, ?)
    """, (match_id, team_name, opponent_name, created_at))

    conn.commit()
    conn.close()

    print(f"✅ Partido creado: {team_name} vs {opponent_name}")
    print(f"   Match ID: {match_id}")

    return match_id

def actualizar_partido(match_id, team_name, opponent_name):
    """
    Actualiza los nombres de los equipos de un partido existente.
    """
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        UPDATE matches 
        SET team_name = ?, opponent_name = ? 
        WHERE match_id = ?
    """, (team_name, opponent_name, match_id))
    
    conn.commit()
    conn.close()


def listar_partidos(limit: int = 20) -> list:
    """
    Lista todos los partidos ordenados por fecha (más recientes primero).
    
    Args:
        limit: Número máximo de partidos (default: 20)
    
    Returns:
        Lista de tuplas: [(match_id, team_name, opponent_name, created_at), ...]
    
    Example:
        >>> partidos = listar_partidos(limit=5)
        >>> for match_id, team, rival, fecha in partidos:
        ...     print(f"{team} vs {rival}")
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT match_id, team_name, opponent_name, created_at
        FROM matches
        ORDER BY created_at DESC
        LIMIT ?
    """, (limit,))

    partidos = cursor.fetchall()
    conn.close()

    return partidos


def obtener_partido(match_id: str) -> tuple | None:
    """
    Obtiene información de un partido específico.
    
    Args:
        match_id: UUID del partido
    
    Returns:
        Tupla (match_id, team_name, opponent_name, created_at) o None
    
    Example:
        >>> partido = obtener_partido("a1b2c3d4-...")
        >>> if partido:
        ...     match_id, team, rival, fecha = partido
        ...     print(f"{team} vs {rival}")
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT match_id, team_name, opponent_name, created_at
        FROM matches
        WHERE match_id = ?
    """, (match_id,))

    partido = cursor.fetchone()
    conn.close()

    return partido


def eliminar_partido(match_id: str) -> bool:
    """
    Elimina un partido y todos sus datos relacionados.
    
    IMPORTANTE: Esto eliminará automáticamente (CASCADE):
    - Todos los sets del partido
    - Todas las alineaciones iniciales
    - Todos los eventos de rally
    
    Args:
        match_id: UUID del partido a eliminar
    
    Returns:
        True si se eliminó correctamente, False si no existía
    
    Example:
        >>> eliminado = eliminar_partido("a1b2c3d4-...")
        >>> if eliminado:
        ...     print("Partido eliminado")
    """
    conn = get_connection()
    cursor = conn.cursor()

    # SQLite con FOREIGN KEY ON DELETE CASCADE eliminará
    # automáticamente registros relacionados
    cursor.execute("DELETE FROM matches WHERE match_id = ?", (match_id,))

    conn.commit()
    rows_affected = cursor.rowcount
    conn.close()

    if rows_affected > 0:
        print(f"✅ Partido {match_id} eliminado correctamente")
        return True
    else:
        print(f"⚠️ Partido {match_id} no encontrado")
        return False


def contar_partidos() -> int:
    """
    Cuenta el total de partidos en la base de datos.
    
    Returns:
        Número total de partidos
    
    Example:
        >>> total = contar_partidos()
        >>> print(f"Total de partidos: {total}")
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM matches")
    count = cursor.fetchone()[0]

    conn.close()

    return count


def obtener_partidos_por_equipo(team_name: str) -> list:
    """
    Obtiene todos los partidos de un equipo específico.
    
    Args:
        team_name: Nombre del equipo
    
    Returns:
        Lista de tuplas con partidos donde el equipo participó
    
    Example:
        >>> partidos = obtener_partidos_por_equipo("Tigres")
        >>> print(f"Tigres ha jugado {len(partidos)} partidos")
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT match_id, team_name, opponent_name, created_at
        FROM matches
        WHERE team_name = ? OR opponent_name = ?
        ORDER BY created_at DESC
    """, (team_name, team_name))

    partidos = cursor.fetchall()
    conn.close()

    return partidos