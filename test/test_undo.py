"""
Test de correctitud del sistema UNDO.
Ejecutar desde la raíz del proyecto: python test_undo.py
"""

import os
import sys

sys.path.insert(0, os.path.abspath("."))

from APP.DATA.database import get_connection, create_tables
from APP.SERVICIOS.partido_en_vivo_service import (
    cargar_partido_en_vivo,
    registrar_accion,
    registrar_punto,
    undo
)
from APP.SERVICIOS.match_service import crear_partido
from APP.SERVICIOS.set_service import crear_set_con_alineacion

# ============================================================
# UTILIDADES
# ============================================================

def limpiar_bd_test():
    create_tables()                               # crea tablas si no existen
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM rally_events")    # 1° hijos de sets
    cursor.execute("DELETE FROM initial_lineup")  # 2° hijos de sets
    cursor.execute("DELETE FROM sets")            # 3° hijos de matches
    cursor.execute("DELETE FROM matches")         # 4° raíz
    conn.commit()
    conn.close()

def contar_eventos(set_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM rally_events WHERE set_id=?", (set_id,))
    n = cursor.fetchone()[0]
    conn.close()
    return n

def ids_eventos(set_id):
    """Devuelve lista de (id, event_type) en orden de inserción."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, event_type FROM rally_events WHERE set_id=? ORDER BY id ASC",
        (set_id,)
    )
    rows = cursor.fetchall()
    conn.close()
    return rows

def crear_partido_so():
    match_id = crear_partido("Equipo Test", "Rival Test")
    alineacion = {"1": 1, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6}
    set_id = crear_set_con_alineacion(match_id, alineacion, "SO")  # ← sin set_num ni rotation
    return match_id, set_id

def crear_partido_bp():
    match_id = crear_partido("Equipo Test", "Rival Test")
    alineacion = {"1": 1, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6}
    set_id = crear_set_con_alineacion(match_id, alineacion, "BP")  # ← sin set_num ni rotation
    return match_id, set_id

def ok(nombre):
    print(f"  ✅ PASS: {nombre}")

def fail(nombre, detalle):
    print(f"  ❌ FAIL: {nombre}")
    print(f"          {detalle}")

# ============================================================
# TESTS
# ============================================================

def test_1_undo_accion_simple():
    """UNDO de una acción limpia la BD y devuelve True."""
    print("\n[TEST 1] UNDO de acción simple")
    limpiar_bd_test()
    _, set_id = crear_partido_so()
    partido = cargar_partido_en_vivo(set_id)

    registrar_accion(partido, set_id, "s16a")

    resultado = undo(partido, set_id)

    if not resultado:
        return fail("undo() retorno", "esperaba True, got False")
    if contar_eventos(set_id) != 0:
        return fail("eventos en BD", f"esperaba 0, hay {contar_eventos(set_id)}")

    ok("undo() devuelve True y BD queda vacía")


def test_2_undo_revierte_marcador():
    """UNDO de punto (BP, sin rotación) revierte marcador y rally."""
    print("\n[TEST 2] UNDO revierte marcador (fase BP)")
    limpiar_bd_test()
    _, set_id = crear_partido_bp()
    partido = cargar_partido_en_vivo(set_id)

    registrar_punto(partido, set_id, "US")

    undo(partido, set_id)

    if partido.puntos_us != 0 or partido.puntos_rival != 0:
        return fail("marcador", f"esperaba 0-0, hay {partido.puntos_us}-{partido.puntos_rival}")
    if partido.rally_actual != 1:
        return fail("rally_actual", f"esperaba 1, hay {partido.rally_actual}")
    if partido.fase != "BP":
        return fail("fase", f"esperaba BP, hay {partido.fase}")

    ok("Marcador, rally y fase revertidos correctamente")


def test_3_undo_atomico_punto_con_rotacion():
    """
    Un solo UNDO debe deshacer punto + rotación automática (SO).
    Antes del fix: requería 2 UNDO. Después: solo 1.
    """
    print("\n[TEST 3] UNDO atómico: punto + rotación (SO)")
    limpiar_bd_test()
    _, set_id = crear_partido_so()
    partido = cargar_partido_en_vivo(set_id)

    jersey_map_antes   = dict(partido.jersey_map)
    rotation_id_antes  = partido.rotation_id

    # En SO, ganar punto genera: rally_end + rot (2 eventos)
    registrar_punto(partido, set_id, "US")
    eventos_guardados = contar_eventos(set_id)
    print(f"  ℹ️  Eventos guardados tras punto SO: {eventos_guardados} "
          f"({ids_eventos(set_id)})")

    # UN SOLO UNDO debe revertir todo
    undo(partido, set_id)

    if contar_eventos(set_id) != 0:
        return fail("eventos BD", f"esperaba 0, hay {contar_eventos(set_id)}")
    if partido.puntos_us != 0:
        return fail("marcador", f"esperaba 0, hay {partido.puntos_us}")
    if partido.rotation_id != rotation_id_antes:
        return fail("rotation_id", f"esperaba {rotation_id_antes}, hay {partido.rotation_id}")
    if partido.jersey_map != jersey_map_antes:
        return fail("jersey_map", f"\n    antes:  {jersey_map_antes}\n    ahora:  {partido.jersey_map}")

    ok("Punto + rotación deshechos con 1 solo UNDO (atómico)")


def test_4_undo_vacio():
    """UNDO sin eventos devuelve False sin crashear."""
    print("\n[TEST 4] UNDO en set vacío")
    limpiar_bd_test()
    _, set_id = crear_partido_so()
    partido = cargar_partido_en_vivo(set_id)

    resultado = undo(partido, set_id)

    if resultado is not False:
        return fail("retorno", f"esperaba False, got {resultado}")

    ok("Devuelve False sin errores")


def test_5_undo_multiples_consecutivos():
    """3 acciones → 3 UNDO deben reducir exactamente 1 evento cada uno."""
    print("\n[TEST 5] 3 UNDO consecutivos")
    limpiar_bd_test()
    _, set_id = crear_partido_so()
    partido = cargar_partido_en_vivo(set_id)

    registrar_accion(partido, set_id, "s16a")
    registrar_accion(partido, set_id, "a14k")
    registrar_accion(partido, set_id, "r25+")

    total = contar_eventos(set_id)  # debe ser 3

    for i in range(1, 4):
        undo(partido, set_id)
        esperado = total - i
        actual   = contar_eventos(set_id)
        if actual != esperado:
            return fail(f"UNDO #{i}", f"esperaba {esperado} eventos, hay {actual}")

    ok("3 UNDO reducen exactamente 1 evento cada uno")


def test_6_lifo_orden_id():
    """
    El último evento borrado debe ser el de mayor id,
    sin importar rally_number o rally_step.
    """
    print("\n[TEST 6] LIFO puro: borra el mayor id")
    limpiar_bd_test()
    _, set_id = crear_partido_so()
    partido = cargar_partido_en_vivo(set_id)

    registrar_accion(partido, set_id, "s16a")
    registrar_accion(partido, set_id, "a14k")

    # Capturamos el id del último evento antes del UNDO
    rows_antes = ids_eventos(set_id)
    id_esperado_borrar = rows_antes[-1][0]  # el mayor id

    undo(partido, set_id)

    rows_despues = ids_eventos(set_id)
    ids_despues  = [r[0] for r in rows_despues]

    if id_esperado_borrar in ids_despues:
        return fail("LIFO", f"el evento id={id_esperado_borrar} debería haberse borrado, sigue en BD")

    ok(f"Borró correctamente el evento id={id_esperado_borrar} (el mayor id)")


def test_7_estado_memoria_consistente():
    """
    Tras UNDO, el estado en memoria (partido) debe ser
    idéntico al que tendríamos si nunca hubiéramos hecho la acción.
    """
    print("\n[TEST 7] Estado en memoria consistente tras UNDO")
    limpiar_bd_test()
    _, set_id = crear_partido_so()

    # Estado base (sin ninguna acción)
    partido_base = cargar_partido_en_vivo(set_id)
    estado_base = {
        "puntos_us":    partido_base.puntos_us,
        "puntos_rival": partido_base.puntos_rival,
        "rally_actual": partido_base.rally_actual,
        "fase":         partido_base.fase,
        "rotation_id":  partido_base.rotation_id,
        "jersey_map":   dict(partido_base.jersey_map),
    }

    # Hacemos algo y lo deshacemos
    partido_vivo = cargar_partido_en_vivo(set_id)
    registrar_accion(partido_vivo, set_id, "s16a")
    undo(partido_vivo, set_id)

    estado_tras_undo = {
        "puntos_us":    partido_vivo.puntos_us,
        "puntos_rival": partido_vivo.puntos_rival,
        "rally_actual": partido_vivo.rally_actual,
        "fase":         partido_vivo.fase,
        "rotation_id":  partido_vivo.rotation_id,
        "jersey_map":   dict(partido_vivo.jersey_map),
    }

    for campo, valor_base in estado_base.items():
        valor_undo = estado_tras_undo[campo]
        if valor_base != valor_undo:
            return fail(campo, f"base={valor_base}  tras_undo={valor_undo}")

    ok("Estado en memoria idéntico al estado inicial")


# ============================================================
# RUNNER
# ============================================================

if __name__ == "__main__":
    tests = [
        test_1_undo_accion_simple,
        test_2_undo_revierte_marcador,
        test_3_undo_atomico_punto_con_rotacion,
        test_4_undo_vacio,
        test_5_undo_multiples_consecutivos,
        test_6_lifo_orden_id,
        test_7_estado_memoria_consistente,
    ]

    print("=" * 55)
    print("  SUITE DE TESTS — SISTEMA UNDO")
    print("=" * 55)

    pasados = 0
    fallados = 0

    for test in tests:
        try:
            test()
            # Contamos PASS buscando si imprimió ✅
            pasados += 1
        except Exception as e:
            print(f"  💥 EXCEPCIÓN en {test.__name__}: {e}")
            fallados += 1

    print("\n" + "=" * 55)
    print(f"  Resultado: {pasados}/{len(tests)} tests ejecutados sin excepción")
    print("  (Revisa los ❌ arriba para ver fallos lógicos)")
    print("=" * 55)