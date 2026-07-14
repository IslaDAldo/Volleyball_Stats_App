"""
Gestión de base de datos SQLite para volleyball stats.

Tablas:
- matches:        Partidos
- sets:           Sets de cada partido
- initial_lineup: Alineación inicial de cada set
- rally_events:   Eventos rally por rally (event sourcing)

Compatibilidad: VREN (Volleyball Rally Expression Notation) — UCSB
  Xia et al. (2022) / Tracy, Xia, Rasla et al.

Campos VREN cubiertos:
  - team           → columna dedicada (US / THEM)
  - skill          → en JSON data (serve/pass/set/attack/block/dig)
  - contact_number → columna dedicada (1° / 2° / 3° contacto del round)
  - zone           → en JSON data (zona origen, grid 6 zonas → export mapea a 26)
  - zone_dest      → en JSON data (zona destino: set y ataque)
  - hit_type       → en JSON data (spike/tip/roll/off-speed/dump)
  - serve_type     → en JSON data (float/jump/jump-float)
  - result         → en JSON data (kill/ace/error/blocked/...)
  - winning_reason → en JSON data (kill/ace/error/block/out)
  - jersey         → en JSON data
  - rotation_id    → en JSON data

Campos multi-dispositivo:
  - device_id      → columna dedicada (A = Tablet local / B = Tablet rival)
  - sincronizado   → columna dedicada (1 = ya sync / 0 = pendiente envío a Tablet A)
"""

import sqlite3
import os
from kivy.app import App


def get_db_path():
    """
    Calcula la ruta absoluta segura dependiendo del entorno:
    - App corriendo (producción/empaquetado): usa app.user_data_dir de Kivy
    - Sin app (tests/scripts): usa raíz del proyecto VOLLEYBALL_STATS/

    Returns:
        str: Ruta absoluta al archivo volleyball.db
    """
    app = App.get_running_app()

    if app:
        # Kivy resuelve la ruta nativa según plataforma:
        # Windows  → C:/Users/.../AppData/Roaming/VolleyballStats/
        # Android  → /data/data/com.tuapp/files/
        # iOS      → sandbox de la app
        base_dir = app.user_data_dir
    else:
        # Fallback para tests: sube 3 niveles desde APP/DATA/ hasta VOLLEYBALL_STATS/
        base_dir = os.path.abspath(
            os.path.join(os.path.dirname(__file__), '..', '..', '..')
        )

    datos_dir = os.path.join(base_dir, "DATOS_PARTIDOS")
    os.makedirs(datos_dir, exist_ok=True)
    return os.path.join(datos_dir, "volleyball.db")


def get_connection():
    """
    Obtiene conexión a la base de datos con foreign keys activadas.

    Returns:
        sqlite3.Connection
    """
    db_path = get_db_path()
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_tables():
    """
    Crea todas las tablas e índices si no existen.
    Seguro de correr múltiples veces (IF NOT EXISTS).
    """
    conn = get_connection()
    cursor = conn.cursor()

    # ── MATCHES ──────────────────────────────────────────────────────────────
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS matches (
        match_id      TEXT    PRIMARY KEY,
        team_name     TEXT    NOT NULL,
        opponent_name TEXT    NOT NULL,
        created_at    INTEGER NOT NULL
    )
    """)

    # ── SETS ─────────────────────────────────────────────────────────────────
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS sets (
        id                INTEGER PRIMARY KEY AUTOINCREMENT,
        match_id          TEXT    NOT NULL,
        set_number        INTEGER NOT NULL,
        initial_phase     TEXT    NOT NULL,       -- 'SO' | 'BP'
        rotation_id_start INTEGER NOT NULL,
        FOREIGN KEY(match_id) REFERENCES matches(match_id) ON DELETE CASCADE
    )
    """)

    # ── INITIAL LINEUP ───────────────────────────────────────────────────────
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS initial_lineup (
        id       INTEGER PRIMARY KEY AUTOINCREMENT,
        set_id   INTEGER NOT NULL,
        position TEXT    NOT NULL,                -- '1'-'6' + 'q' (líbero)
        jersey   INTEGER NOT NULL,
        FOREIGN KEY(set_id) REFERENCES sets(id) ON DELETE CASCADE
    )
    """)

    # ── RALLY EVENTS ─────────────────────────────────────────────────────────
    # Arquitectura event sourcing. Cada fila es un evento atómico del partido.
    #
    # Columnas dedicadas (queryables directamente para ML):
    #   team           → 'US' | 'THEM'
    #   contact_number → 1 | 2 | 3  (posición del contacto en el round)
    #   device_id      → 'A' | 'B'  (qué tablet registró el evento)
    #   sincronizado   → 1 | 0      (0 = pendiente envío de Tablet B a Tablet A)
    #
    # Columnas JSON en `data` (campos completos por tipo de evento):
    #
    #   Tipo "action" → skill, pos, jersey, zone, zone_dest,
    #                   hit_type, serve_type, result, rotation_id
    #
    #   Tipo "rally_end" → winner, winning_reason, phase_start,
    #                      rotation_start, score_us, score_them
    #
    #   Tipo "rot"    → new_map, new_rotation_id
    #   Tipo "sub"    → pos, jersey_out, jersey_in, rally, set,
    #                   score_us, score_them
    #
    # Valores posibles por campo (compatibilidad VREN):
    #
    #   skill          → 'serve' | 'pass' | 'set' | 'attack' | 'block' | 'dig'
    #   hit_type       → 'spike' | 'tip' | 'roll' | 'off-speed' | 'dump'
    #   serve_type     → 'float' | 'jump' | 'jump-float'
    #   result (serve) → 'ace' | 'error' | 'in-play'
    #   result (attack)→ 'kill' | 'error' | 'blocked' | 'in-play'
    #   result (set)   → 'perfect' | 'good' | 'bad' | 'error' | 'dump'
    #   result (recep) → 'perfect' | 'good' | 'bad' | 'error'
    #   result (block) → 'point' | 'touch' | 'none' | 'error'
    #   result (dig)   → 'perfect' | 'good' | 'bad' | 'error'
    #   winning_reason → 'kill' | 'ace' | 'error' | 'block' | 'out'
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS rally_events (
        id             INTEGER PRIMARY KEY AUTOINCREMENT,
        set_id         INTEGER NOT NULL,
        rally_number   INTEGER NOT NULL,
        rally_step     INTEGER NOT NULL DEFAULT 0,
        contact_number INTEGER NOT NULL DEFAULT 0,  -- 1°/2°/3° contacto del round
        event_type     TEXT    NOT NULL,             -- 'action'|'rally_end'|'rot'|'sub'
        data           TEXT,                         -- JSON con campos del evento
        team           TEXT    NOT NULL DEFAULT 'US',    -- 'US' | 'THEM'
        device_id      TEXT    NOT NULL DEFAULT 'A',     -- 'A' | 'B'
        sincronizado   INTEGER NOT NULL DEFAULT 1,       -- 1=ok | 0=pendiente sync
        created_at     INTEGER NOT NULL,
        FOREIGN KEY(set_id) REFERENCES sets(id) ON DELETE CASCADE
    )
    """)

    # ── ÍNDICES ───────────────────────────────────────────────────────────────
    # Queries frecuentes del dashboard y mapas
    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_rally_events_set
    ON rally_events(set_id)
    """)

    # Queries de secuencia de rally (modelos ML de secuencia temporal)
    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_rally_events_rally
    ON rally_events(set_id, rally_number)
    """)

    # Queries por número de contacto (Setting/Hitting Type Prediction — VREN paper 2)
    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_rally_events_contact
    ON rally_events(set_id, contact_number)
    """)

    # Queries de sync (WHERE sincronizado = 0 → batch export Tablet B)
    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_rally_events_sync
    ON rally_events(sincronizado)
    """)

    # Queries por equipo (separar US vs THEM para métricas VREN)
    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_rally_events_team
    ON rally_events(set_id, team)
    """)

    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_sets_match
    ON sets(match_id)
    """)

    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_lineup_set
    ON initial_lineup(set_id)
    """)

    conn.commit()
    conn.close()
    print("✅ Base de datos inicializada correctamente")