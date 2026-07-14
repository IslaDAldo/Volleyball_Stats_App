
"""
Servicio de exportación de datos.

Se encarga de leer el historial de eventos de un set (Event Sourcing),
reconstruir el estado del partido cronológicamente para mapear
las etiquetas de jugadores (1-6, q) a sus números de camiseta reales,
y generar un archivo CSV estándar (estilo MaxPreps).
"""

import csv
from pathlib import Path
from typing import Dict, Any
from APP.DATA.database import get_connection
from APP.SERVICIOS.rally_service import obtener_eventos_del_set
from APP.CORE.modelo_partido import ModeloPartido

# Carpeta donde se guardarán los reportes
REPORT_DIR = Path("REPORTES_EXPORTADOS")

def _obtener_info_set_y_partido(set_id: int) -> Dict[str, Any]:
    """Obtiene la información básica del set y del partido desde SQLite."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Obtener datos del set y partido
    cursor.execute("""
        SELECT s.match_id, s.set_number, s.initial_phase, s.rotation_id_start,
               m.team_name, m.opponent_name
        FROM sets s
        JOIN matches m ON s.match_id = m.match_id
        WHERE s.id = ?
    """, (set_id,))
    
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise ValueError(f"No se encontró el set con ID {set_id}")
        
    # Obtener alineación inicial
    cursor.execute("""
        SELECT position, jersey FROM initial_lineup WHERE set_id = ?
    """, (set_id,))
    
    lineup_rows = cursor.fetchall()
    conn.close()
    
    jersey_map = {pos: jersey for pos, jersey in lineup_rows}
    
    return {
        "match_id": row[0],
        "set_number": row[1],
        "initial_phase": row[2],
        "rotation_id_start": row[3],
        "team_name": row[4],
        "opponent_name": row[5],
        "jersey_map": jersey_map
    }

def exportar_set_a_csv(set_id: int, nombre_archivo: str = None) -> str:
    """
    Reconstruye el set y exporta cada acción a un archivo CSV.
    
    Args:
        set_id: El ID del set en la base de datos.
        nombre_archivo: (Opcional) Nombre del archivo CSV.
        
    Returns:
        Ruta absoluta del archivo generado.
    """
    # 1. Preparar directorio
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    
    # 2. Obtener datos iniciales y todos los eventos
    info = _obtener_info_set_y_partido(set_id)
    eventos = obtener_eventos_del_set(set_id)
    
    # 3. Inicializar un ModeloPartido temporal para seguir el rastro del juego
    modelo = ModeloPartido(
        match_id=info["match_id"],
        set_actual=info["set_number"],
        fase=info["initial_phase"],
        rotation_id=info["rotation_id_start"],
        jersey_map=info["jersey_map"]
    )
    
    # 4. Preparar el archivo CSV
    if not nombre_archivo:
        nombre_archivo = f"Set{info['set_number']}_{info['team_name']}_vs_{info['opponent_name']}.csv"
        nombre_archivo = nombre_archivo.replace(" ", "_") # Limpiar espacios
        
    filepath = REPORT_DIR / nombre_archivo
    
    # Definir las columnas del CSV (Formato estándar/MaxPreps)
    columnas = [
        "Set", "Rally", "Score US", "Score OPP", "Phase", 
        "Player Tag", "Jersey Number", "Skill", "Zone", "Quality"
    ]
    
    filas_csv = []
    
    # 5. Reconstruir la historia cronológicamente
    for evento in eventos:
        tipo = evento.get("type")
        
        # Si es una acción (saque, ataque, recepción, etc.)
        if tipo == "action":
            etiqueta_posicion = evento.get("pos") # Ej: "5"
            
            # ¡Aquí ocurre la magia! Traducimos la etiqueta al número real de camiseta actual
            # Usamos un try-except por si hay un error en datos pasados
            try:
                jersey = modelo.get_jersey(str(etiqueta_posicion))
            except ValueError:
                jersey = "?"
                
            fila = {
                "Set": info["set_number"],
                "Rally": modelo.rally_actual,
                "Score US": modelo.puntos_us,
                "Score OPP": modelo.puntos_rival,
                "Phase": modelo.fase,
                "Player Tag": etiqueta_posicion,
                "Jersey Number": jersey,
                "Skill": evento.get("skill", "").upper(),
                "Zone": evento.get("zone", ""),
                "Quality": evento.get("result", "").upper()
            }
            filas_csv.append(fila)
            
        # Actualizar la memoria del partido según cambie el set
        elif tipo == "rally_end":
            ganador = evento.get("winner")
            if ganador:
                modelo.actualizar_marcador(ganador)
                modelo.actualizar_fase(ganador)
            modelo.avanzar_rally()
            
        elif tipo == "rot":
            nuevo_map = evento.get("new_map")
            nuevo_id = evento.get("new_rotation_id")
            if nuevo_map and nuevo_id:
                modelo.aplicar_rotacion(nuevo_map, nuevo_id)

    # 6. Escribir los datos en el archivo
    with open(filepath, mode='w', newline='', encoding='utf-8') as archivo_csv:
        escritor = csv.DictWriter(archivo_csv, fieldnames=columnas)
        escritor.writeheader()
        escritor.writerows(filas_csv)
        
    return str(filepath.absolute())

def exportar_partido_a_csv(match_id: str, nombre_archivo: str = None) -> str:
    """Reconstruye todos los sets de un partido y los exporta a un único CSV."""
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM sets WHERE match_id = ? ORDER BY set_number", (match_id,))
    sets = cursor.fetchall()
    conn.close()
    
    if not sets:
        raise ValueError(f"No hay sets registrados para el partido {match_id}")

    columnas = [
        "Set", "Rally", "Score US", "Score OPP", "Phase", 
        "Player Tag", "Jersey Number", "Skill", "Zone", "Quality"
    ]
    
    filas_csv = []
    info_base = None
    
    # Recorrer todos los sets del partido
    for (set_id,) in sets:
        info = _obtener_info_set_y_partido(set_id)
        if not info_base:
            info_base = info  # Guardamos info para el nombre del archivo
            
        eventos = obtener_eventos_del_set(set_id)
        modelo = ModeloPartido(
            match_id=info["match_id"],
            set_actual=info["set_number"],
            fase=info["initial_phase"],
            rotation_id=info["rotation_id_start"],
            jersey_map=info["jersey_map"]
        )
        
        for evento in eventos:
            tipo = evento.get("type")
            if tipo == "action":
                etiqueta = str(evento.get("pos"))
                try:
                    jersey = modelo.get_jersey(etiqueta)
                except ValueError:
                    jersey = "?"
                    
                fila = {
                    "Set": info["set_number"],
                    "Rally": modelo.rally_actual,
                    "Score US": modelo.puntos_us,
                    "Score OPP": modelo.puntos_rival,
                    "Phase": modelo.fase,
                    "Player Tag": etiqueta,
                    "Jersey Number": jersey,
                    "Skill": evento.get("skill", "").upper(),
                    "Zone": evento.get("zone", ""),
                    "Quality": evento.get("result", "").upper()
                }
                filas_csv.append(fila)
                
            elif tipo == "rally_end":
                ganador = evento.get("winner")
                if ganador:
                    modelo.actualizar_marcador(ganador)
                    modelo.actualizar_fase(ganador)
                modelo.avanzar_rally()
                
            elif tipo == "rot":
                nuevo_map = evento.get("new_map")
                nuevo_id = evento.get("new_rotation_id")
                if nuevo_map and nuevo_id:
                    modelo.aplicar_rotacion(nuevo_map, nuevo_id)

    # Crear el archivo consolidado
    if not nombre_archivo:
        nombre_archivo = f"Match_{info_base['team_name']}_vs_{info_base['opponent_name']}.csv"
        nombre_archivo = nombre_archivo.replace(" ", "_")
        
    filepath = REPORT_DIR / nombre_archivo
    
    with open(filepath, mode='w', newline='', encoding='utf-8') as archivo_csv:
        escritor = csv.DictWriter(archivo_csv, fieldnames=columnas)
        escritor.writeheader()
        escritor.writerows(filas_csv)
        
    return str(filepath.absolute())