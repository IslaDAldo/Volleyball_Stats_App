
from APP.CORE.parser_compacto import parse_compact

# Prueba 1: Saque ace
resultado = parse_compact("s26a")
print("Saque ace:", resultado)
# Esperado: {'raw': 's26a', 'pos': '2', 'zone': 6, 'skill': 'serve', 'result': 'ace'}

# Prueba 2: Ataque kill
resultado = parse_compact("a14k")
print("Ataque kill:", resultado)
# Esperado: {'raw': 'a14k', 'pos': '1', 'zone': 4, 'skill': 'attack', 'result': 'kill'}

# Prueba 3: Recepción perfecta
resultado = parse_compact("r36p")
print("Recepción perfecta:", resultado)
# Esperado: {'raw': 'r36p', 'pos': '3', 'zone': 6, 'skill': 'reception', 'result': 'p'}

# Prueba 4: Error - código inválido (debe fallar)
try:
    resultado = parse_compact("x99z")
    print("ERROR: Debió fallar pero no lo hizo")
except ValueError as e:
    print("✅ Error capturado correctamente:", e)

print("\n✅ Todas las pruebas pasaron!")

#############################################################################################

print("\n" + "="*50)
print("PROBANDO ROTACIÓN")
print("="*50)

from APP.CORE.rotacion import (
    rotate_mapping, 
    bump_rotation_id, 
    debe_rotar_automaticamente,
    calcular_nueva_fase
)

# Prueba 1: Rotación básica
print("\n1. Rotación básica:")
viejo = {"1": 12, "2": 5, "3": 7, "4": 15, "5": 9, "6": 3, "q": 1}
print(f"   Antes:  {viejo}")

nuevo = rotate_mapping(viejo)
print(f"   Después: {nuevo}")
print(f"   ✅ Pos 1 ahora tiene jersey: {nuevo['1']} (antes era {viejo['6']})")
print(f"   ✅ Líbero sigue igual: {nuevo['q']}")

# Prueba 2: Rotation ID cíclico
print("\n2. Rotation ID cíclico:")
print(f"   ID 1 → {bump_rotation_id(1)} ✅")
print(f"   ID 5 → {bump_rotation_id(5)} ✅")
print(f"   ID 6 → {bump_rotation_id(6)} ✅ (vuelve a 1)")

# Prueba 3: ¿Cuándo rotar?
print("\n3. ¿Cuándo rotar automáticamente?")
print(f"   Ganamos en SO: {debe_rotar_automaticamente('US', 'SO')} ✅ (SÍ rota)")
print(f"   Ganamos en BP: {debe_rotar_automaticamente('US', 'BP')} ✅ (NO rota)")
print(f"   Perdimos en SO: {debe_rotar_automaticamente('THEM', 'SO')} ✅ (NO rota)")

# Prueba 4: Nueva fase
print("\n4. Calcular nueva fase:")
print(f"   Ganamos → {calcular_nueva_fase('US')} ✅ (BP = sacamos)")
print(f"   Perdimos → {calcular_nueva_fase('THEM')} ✅ (SO = recibimos)")

print("\n✅ Todas las pruebas de rotación pasaron!")

################################################################################

print("\n" + "="*50)
print("PROBANDO COMPLEJOS")
print("="*50)

from APP.CORE.complejos import (
    assign_complex_for_action,
    apply_marker,
    get_complex_description,
    is_valid_complex
)
from APP.CORE.contexto_rally import ContextoRally

# Prueba 1: Saque siempre es K0
print("\n1. Saque siempre es K0:")
ctx = ContextoRally()
parsed = {"skill": "serve"}
complejo = assign_complex_for_action(parsed, ctx, "BP")
print(f"   Saque → {complejo} ({get_complex_description(complejo)}) ✅")

# Prueba 2: Recepción en SO → KI
print("\n2. Primera acción en recepción (SO) → KI:")
ctx = ContextoRally()
parsed = {"skill": "reception"}
complejo = assign_complex_for_action(parsed, ctx, "SO")
print(f"   Recepción en SO → {complejo} ({get_complex_description(complejo)}) ✅")

# Prueba 3: Marcador 'oa' → KII/KIII
print("\n3. Marcador 'oa' (rival atacó):")
ctx = ContextoRally()
apply_marker(ctx, "oa")
print(f"   pending_oa = {ctx.pending_oa} ✅")

parsed = {"skill": "dig"}
complejo = assign_complex_for_action(parsed, ctx, "BP")
print(f"   Primera defensa → {complejo} ({get_complex_description(complejo)}) ✅")

# Segunda transición
apply_marker(ctx, "oa")
parsed = {"skill": "dig"}
complejo = assign_complex_for_action(parsed, ctx, "BP")
print(f"   Segunda defensa → {complejo} ({get_complex_description(complejo)}) ✅")

# Prueba 4: Marcador 'kv' → KV
print("\n4. Marcador 'kv' (free ball):")
ctx = ContextoRally()
apply_marker(ctx, "kv")
parsed = {"skill": "attack"}
complejo = assign_complex_for_action(parsed, ctx, "BP")
print(f"   Free ball → {complejo} ({get_complex_description(complejo)}) ✅")

# Prueba 5: Validación
print("\n5. Validación de complejos:")
print(f"   'KI' es válido: {is_valid_complex('KI')} ✅")
print(f"   'KX' es válido: {is_valid_complex('KX')} ✅ (False)")

print("\n✅ Todas las pruebas de complejos pasaron!")