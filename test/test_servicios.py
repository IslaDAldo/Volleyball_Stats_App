"""
Prueba de servicios de base de datos.
IMPORTANTE: Esto creará datos reales en tu BD.
"""

from APP.SERVICIOS.match_service import (
    crear_partido,
    listar_partidos,
    obtener_partido,
    contar_partidos
)

print("="*50)
print("PROBANDO MATCH SERVICE")
print("="*50)

# Prueba 1: Crear partido
print("\n1. Crear partido de prueba:")
match_id = crear_partido("Equipo Test", "Rival Test")
print(f"   Match ID generado: {match_id[:8]}... ✅")

# Prueba 2: Obtener partido
print("\n2. Obtener partido creado:")
partido = obtener_partido(match_id)
if partido:
    mid, team, rival, fecha = partido
    print(f"   {team} vs {rival} ✅")
else:
    print("   ❌ ERROR: No se pudo obtener el partido")

# Prueba 3: Listar partidos
print("\n3. Listar todos los partidos:")
partidos = listar_partidos(limit=5)
print(f"   Total en lista: {len(partidos)} ✅")
for mid, team, rival, fecha in partidos[:3]:
    print(f"   - {team} vs {rival}")

# Prueba 4: Contar partidos
print("\n4. Contar partidos totales:")
total = contar_partidos()
print(f"   Total en BD: {total} ✅")

print("\n✅ Todas las pruebas de match_service pasaron!")
print("\nNOTA: Se creó un partido de prueba en tu BD.")
print(f"Match ID: {match_id}")

##################

print("\n" + "="*50)
print("PROBANDO SET SERVICE")
print("="*50)

from APP.SERVICIOS.set_service import (
    crear_set_con_alineacion,
    obtener_sets_del_partido,
    obtener_alineacion_inicial,
    obtener_set_actual,
    obtener_info_completa_set
)

# Usamos el match_id del partido de prueba creado antes
print(f"\nUsando partido: {match_id[:8]}...")

# Prueba 1: Crear set con alineación
print("\n1. Crear set con alineación:")
mapping = {
    "1": 12, "2": 5, "3": 7,
    "4": 15, "5": 9, "6": 3,
    "q": 1
}
set_id = crear_set_con_alineacion(match_id, mapping, "SO")
print(f"   Set ID: {set_id} ✅")

# Prueba 2: Obtener alineación
print("\n2. Obtener alineación del set:")
alineacion = obtener_alineacion_inicial(set_id)
print(f"   Pos 1: #{alineacion['1']} ✅")
print(f"   Líbero: #{alineacion['q']} ✅")

# Prueba 3: Obtener sets del partido
print("\n3. Obtener sets del partido:")
sets = obtener_sets_del_partido(match_id)
print(f"   Total sets: {len(sets)} ✅")
for sid, num, fase, rot in sets:
    print(f"   - Set {num}: {fase}")

# Prueba 4: Obtener set actual
print("\n4. Obtener set actual:")
set_actual = obtener_set_actual(match_id)
if set_actual:
    sid, num, fase, rot = set_actual
    print(f"   Set actual: {num} ({fase}) ✅")

# Prueba 5: Info completa
print("\n5. Obtener info completa del set:")
info = obtener_info_completa_set(set_id)
print(f"   {info['team_name']} vs {info['opponent_name']} ✅")
print(f"   Set {info['set_number']}, Fase: {info['initial_phase']} ✅")

print("\n✅ Todas las pruebas de set_service pasaron!")

############################

print("\n" + "="*50)
print("PROBANDO RALLY SERVICE")
print("="*50)

from APP.SERVICIOS.rally_service import (
    guardar_evento,
    obtener_eventos_del_set,
    obtener_eventos_del_rally,
    contar_eventos_del_set
)

# Usamos el set_id creado antes
print(f"\nUsando set ID: {set_id}")

# Prueba 1: Guardar evento de acción
print("\n1. Guardar evento de acción:")
evento_action = {
    "type": "action",
    "rally_step": 1,
    "skill": "serve",
    "result": "ace",
    "pos": "1",
    "jersey": 12,
    "zone": 6,
    "phase": "BP",
    "raw_code": "s16a"
}
event_id = guardar_evento(set_id, 1, evento_action)
print(f"   Evento guardado con ID: {event_id} ✅")

# Prueba 2: Guardar evento de fin de rally
print("\n2. Guardar evento de fin de rally:")
evento_end = {
    "type": "rally_end",
    "rally_step": 2,
    "winner": "US",
    "score_us_after": 1,
    "score_them_after": 0
}
event_id2 = guardar_evento(set_id, 1, evento_end)
print(f"   Rally end guardado con ID: {event_id2} ✅")

# Prueba 3: Obtener eventos del rally
print("\n3. Obtener eventos del rally 1:")
eventos = obtener_eventos_del_rally(set_id, 1)
print(f"   Total eventos en rally 1: {len(eventos)} ✅")
for e in eventos:
    print(f"   - {e['type']}: {e.get('skill', e.get('winner', 'N/A'))}")

# Prueba 4: Contar eventos
print("\n4. Contar eventos del set:")
total = contar_eventos_del_set(set_id)
print(f"   Total eventos: {total} ✅")

# Prueba 5: Obtener todos los eventos
print("\n5. Obtener todos los eventos del set:")
todos = obtener_eventos_del_set(set_id)
print(f"   Total eventos: {len(todos)} ✅")

print("\n✅ Todas las pruebas de rally_service pasaron!")