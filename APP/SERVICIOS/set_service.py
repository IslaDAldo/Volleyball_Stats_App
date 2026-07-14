
"""
Servicio para gestión de sets y alineaciones.

Funciones:
- crear_set_con_alineacion(): Crea set + alineación inicial
- obtener_sets_del_partido(): Lista sets de un partido
- obtener_alineacion_inicial(): Obtiene alineación de un set
- obtener_set_actual(): Obtiene el último set de un partido
"""

from APP.DATA.database import get_connection


def crear_set_con_alineacion(
    match_id: str,
    mapping: dict,
    fase_inicial: str = "SO"
) -> int:
    """
    Crea un set y guarda su alineación inicial.
    
    Args:
        match_id: UUID del partido
        mapping: Dict con posiciones {"1": 15, "2": 8, ..., "q": 7}
        fase_inicial: "SO" (recibiendo) o "BP" (sacando). Default: "SO"
    
    Returns:
        set_id: ID del set creado en BD
    
    Example:
        >>> mapping = {"1": 12, "2": 5, "3": 7, "4": 15, "5": 9, "6": 3, "q": 1}
        >>> set_id = crear_set_con_alineacion(match_id, mapping, "SO")
        >>> print(f"Set creado con ID: {set_id}")
    """
    conn = get_connection()
    cursor = conn.cursor()

    # Calcular número de set automáticamente
    cursor.execute("""
        SELECT COUNT(*) FROM sets WHERE match_id = ?
    """, (match_id,))
    
    set_number = cursor.fetchone()[0] + 1

    # 1️⃣ Crear el set
    cursor.execute("""
        INSERT INTO sets (match_id, set_number, initial_phase, rotation_id_start)
        VALUES (?, ?, ?, ?)
    """, (match_id, set_number, fase_inicial, 1))

    # 2️⃣ Obtener ID del set recién creado
    set_id = cursor.lastrowid

    # 3️⃣ Guardar alineación
    for pos, jersey in mapping.items():
        
        # 🛡️ EL ESCUDO: Si el texto está vacío (ej. sin líbero), simplemente lo saltamos
        if str(jersey).strip() == "":
            continue

        cursor.execute("""
            INSERT INTO initial_lineup (set_id, position, jersey)
            VALUES (?, ?, ?)
        """, (set_id, pos, int(jersey)))

    conn.commit()
    conn.close()
    
    fase_texto = "Con Saque" if fase_inicial == "BP" else "En Recepción"
    print(f"✅ Set {set_number} creado con ID: {set_id}")
    print(f"   Fase inicial: {fase_texto} ({fase_inicial})")
    
    return set_id


def obtener_sets_del_partido(match_id: str) -> list:
    """
    Obtiene todos los sets de un partido.
    
    Args:
        match_id: UUID del partido
    
    Returns:
        Lista de tuplas: [(set_id, set_number, initial_phase, rotation_id_start), ...]
    
    Example:
        >>> sets = obtener_sets_del_partido(match_id)
        >>> for set_id, num, fase, rot in sets:
        ...     print(f"Set {num}: {fase}")
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, set_number, initial_phase, rotation_id_start
        FROM sets
        WHERE match_id = ?
        ORDER BY set_number
    """, (match_id,))

    sets = cursor.fetchall()
    conn.close()

    return sets


def obtener_alineacion_inicial(set_id: int) -> dict:
    """
    Obtiene la alineación inicial de un set.
    
    Args:
        set_id: ID del set
    
    Returns:
        Dict: {"1": 15, "2": 8, ..., "q": 7}
    
    Example:
        >>> alineacion = obtener_alineacion_inicial(set_id)
        >>> print(f"Pos 1: #{alineacion['1']}")
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT position, jersey
        FROM initial_lineup
        WHERE set_id = ?
        ORDER BY CASE position 
            WHEN '1' THEN 1
            WHEN '2' THEN 2
            WHEN '3' THEN 3
            WHEN '4' THEN 4
            WHEN '5' THEN 5
            WHEN '6' THEN 6
            WHEN 'q' THEN 7
        END
    """, (set_id,))

    rows = cursor.fetchall()
    conn.close()

    # Convertir a diccionario
    alineacion = {pos: jersey for pos, jersey in rows}
    
    return alineacion


def obtener_set_actual(match_id: str) -> tuple | None:
    """
    Obtiene el último set (actual) de un partido.
    
    Args:
        match_id: UUID del partido
    
    Returns:
        Tupla (set_id, set_number, initial_phase, rotation_id_start) o None
    
    Example:
        >>> set_actual = obtener_set_actual(match_id)
        >>> if set_actual:
        ...     set_id, num, fase, rot = set_actual
        ...     print(f"Set actual: {num}")
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, set_number, initial_phase, rotation_id_start
        FROM sets
        WHERE match_id = ?
        ORDER BY set_number DESC
        LIMIT 1
    """, (match_id,))

    set_data = cursor.fetchone()
    conn.close()

    return set_data


def contar_sets_del_partido(match_id: str) -> int:
    """
    Cuenta cuántos sets tiene un partido.
    
    Args:
        match_id: UUID del partido
    
    Returns:
        Número de sets
    
    Example:
        >>> total_sets = contar_sets_del_partido(match_id)
        >>> print(f"El partido tiene {total_sets} sets")
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT COUNT(*) FROM sets WHERE match_id = ?
    """, (match_id,))

    count = cursor.fetchone()[0]
    conn.close()

    return count


def obtener_info_completa_set(set_id: int) -> dict:
    """
    Obtiene información completa de un set (datos + alineación).
    
    Args:
        set_id: ID del set
    
    Returns:
        Dict con toda la información del set
    
    Example:
        >>> info = obtener_info_completa_set(set_id)
        >>> print(info['set_number'])
        >>> print(info['alineacion'])
    """
    conn = get_connection()
    cursor = conn.cursor()

    # Obtener datos del set
    cursor.execute("""
        SELECT s.id, s.match_id, s.set_number, s.initial_phase, s.rotation_id_start,
               m.team_name, m.opponent_name
        FROM sets s
        JOIN matches m ON s.match_id = m.match_id
        WHERE s.id = ?
    """, (set_id,))

    set_data = cursor.fetchone()
    conn.close()

    if not set_data:
        return None

    set_id, match_id, set_num, fase, rot, team, rival = set_data

    # Obtener alineación
    alineacion = obtener_alineacion_inicial(set_id)

    return {
        "set_id": set_id,
        "match_id": match_id,
        "set_number": set_num,
        "initial_phase": fase,
        "rotation_id_start": rot,
        "team_name": team,
        "opponent_name": rival,
        "alineacion": alineacion
    }