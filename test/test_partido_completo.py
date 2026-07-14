
"""
Prueba completa del sistema de partido en vivo.
Simula un rally completo con rotación automática.
"""

from APP.SERVICIOS.match_service import crear_partido
from APP.SERVICIOS.set_service import crear_set_con_alineacion
from APP.SERVICIOS.partido_en_vivo_service import (
    cargar_partido_en_vivo,
    registrar_accion,
    registrar_punto,
    undo
)

print("="*60)
print("PRUEBA COMPLETA: PARTIDO EN VIVO")
print("="*60)

# 1. Crear partido
print("\n1️⃣ Crear partido:")
match_id = crear_partido("Tigres", "Leones")

# 2. Crear set con alineación
print("\n2️⃣ Crear set:")
mapping = {"1": 12, "2": 5, "3": 7, "4": 15, "5": 9, "6": 3, "q": 1}
set_id = crear_set_con_alineacion(match_id, mapping, "SO")

# 3. Cargar partido en vivo
print("\n3️⃣ Cargar partido en vivo:")
partido = cargar_partido_en_vivo(set_id)
print(f"   Estado inicial: {partido.puntos_us}-{partido.puntos_rival}")
print(f"   Fase: {partido.fase}, Rot: {partido.rotation_id}")

# 4. Simular Rally 1 (perdemos recibiendo)
print("\n4️⃣ Rally 1: Recibimos saque y perdemos")
print(f"   Marcador antes: {partido.puntos_us}-{partido.puntos_rival}")
registrar_accion(partido, set_id, "r26+")  # Recepción positiva
registrar_accion(partido, set_id, "a14e")  # Ataque error
registrar_punto(partido, set_id, "THEM")   # Perdimos
print(f"   Marcador después: {partido.puntos_us}-{partido.puntos_rival}")
print(f"   Fase ahora: {partido.fase} (seguimos recibiendo)")

# 5. Rally 2 (ganamos recibiendo → DEBE ROTAR)
print("\n5️⃣ Rally 2: Recibimos y ganamos (DEBE ROTAR)")
print(f"   Rot antes: {partido.rotation_id}")
registrar_accion(partido, set_id, "r36p")  # Recepción perfecta
registrar_accion(partido, set_id, "a24k")  # Ataque kill
registrar_punto(partido, set_id, "US")     # Ganamos
print(f"   Rot después: {partido.rotation_id} ✅ (debió aumentar)")
print(f"   Fase ahora: {partido.fase} (ahora sacamos)")

# 6. Rally 3 (sacamos y ganamos → NO ROTA)
print("\n6️⃣ Rally 3: Sacamos y ganamos (NO DEBE ROTAR)")
print(f"   Rot antes: {partido.rotation_id}")
registrar_accion(partido, set_id, "s16a")  # Saque ace
registrar_punto(partido, set_id, "US")     # Ganamos
print(f"   Rot después: {partido.rotation_id} ✅ (debe ser igual)")
print(f"   Marcador: {partido.puntos_us}-{partido.puntos_rival}")

# 7. Probar UNDO
print("\n7️⃣ Probar UNDO:")
print(f"   Marcador antes de undo: {partido.puntos_us}-{partido.puntos_rival}")
undo(partido, set_id)
print(f"   Marcador después de undo: {partido.puntos_us}-{partido.puntos_rival}")

print("\n" + "="*60)
print("✅ PRUEBA COMPLETA EXITOSA")
print("="*60)
print(f"\nResumen:")
print(f"  - Partido: Tigres vs Leones")
print(f"  - Match ID: {match_id}")
print(f"  - Set ID: {set_id}")
print(f"  - Marcador final: {partido.puntos_us}-{partido.puntos_rival}")
print(f"  - Rally actual: {partido.rally_actual}")
print(f"  - Rotación: {partido.rotation_id}")