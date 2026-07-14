"""
Servicio orquestador para partidos en vivo.

Funciones principales:
- cargar_partido_en_vivo(): Carga/reconstruye estado desde BD
- registrar_accion(): Procesa código compacto y guarda (Con soporte VREN y Complejos Auto-inferidos)
- registrar_punto(): Cierra rally y maneja rotación
- registrar_marcador(): Marcador manual (oa, kv, c)
- undo(): Deshace última acción
"""

import time
from typing import Dict, Any, Optional
from APP.CORE.modelo_partido import ModeloPartido
from APP.CORE.parser_compacto import parse_compact
from APP.CORE.rotacion import (
    rotate_mapping,
    bump_rotation_id,
    debe_rotar_automaticamente,
    calcular_nueva_fase
)
from APP.CORE.complejos import assign_complex_for_action, apply_marker
from APP.SERVICIOS.rally_service import (
    guardar_evento,
    obtener_eventos_del_set,
    eliminar_ultimo_evento
)
from APP.SERVICIOS.set_service import (
    obtener_alineacion_inicial,
    obtener_info_completa_set
)


def cargar_partido_en_vivo(set_id: int) -> ModeloPartido:
    """
    Carga un partido en vivo desde la BD y reconstruye su estado.
    """
    info = obtener_info_completa_set(set_id)
    if not info:
        raise ValueError(f"Set {set_id} no encontrado")

    modelo = ModeloPartido(
        match_id=info["match_id"],
        set_actual=info["set_number"],
        fase=info["initial_phase"],
        rotation_id=info["rotation_id_start"],
        jersey_map=info["alineacion"]
    )

    eventos = obtener_eventos_del_set(set_id)
    _reconstruir_estado_desde_eventos(modelo, eventos)

    return modelo


def registrar_accion(
    modelo: ModeloPartido,
    set_id: int,
    codigo_compacto: str,
    zone_dest: Optional[str] = None,
    hit_type: Optional[str] = None,
    serve_type: Optional[str] = None,
    contact_number: int = 0,
    **kwargs
) -> Dict[str, Any]:
    """
    Registra una acción de juego desde código compacto con soporte avanzado VREN.
    """
    # 1. Parsear código
    parsed = parse_compact(codigo_compacto)

    # 2. Obtener jersey
    pos = parsed["pos"]
    jersey = modelo.jersey_map.get(pos, 0)
    if jersey == 0:
        raise ValueError(
            f"La posición '{pos}' no tiene jersey asignado. "
            f"Verifica la alineación inicial."
        )

    # 3. Incrementar rally_step
    modelo.contexto.rally_step += 1

    # =================================================================
    # 🔥 Auto-inferencia de Posesión y Complejos Tácticos VREN
    # =================================================================
    skill = parsed["skill"]
    
    # Si la acción es saque, recepción, defensa o bloqueo, 
    # es el inicio indiscutible de una NUEVA posesión en nuestra cancha.
    if skill in ("serve", "reception", "dig", "block"):
        modelo.contexto.cambio_de_posesion() # Resetea el contador de toques a 0
        
        # Si es una defensa o un bloqueo, el balón vino de un ataque rival.
        # Activamos pending_oa automáticamente para que salte a KII o KIII.
        if skill in ("dig", "block"):
            modelo.contexto.pending_oa = True

    # Sumamos 1 al contador (ej. pase=1, set=2, ataque=3)
    modelo.contexto.registrar_contacto()
    
    # Sobrescribimos el parámetro con el valor real calculado por nuestro contexto
    contact_number = modelo.contexto.contact_counter
    # =================================================================

    # 4. Asignar complejo
    complejo = assign_complex_for_action(parsed, modelo.contexto, modelo.fase)

    # 5. Crear evento base
    evento: Dict[str, Any] = {
        "type":          "action",
        "ts":            int(time.time()),
        "set":           modelo.set_actual,
        "rally":         modelo.rally_actual,
        "rally_step":    modelo.contexto.rally_step,
        
        "contact_number": contact_number,

        "phase":         modelo.fase,
        "rotation_id":   modelo.rotation_id,

        "score_us":      modelo.puntos_us,
        "score_them":    modelo.puntos_rival,

        "team":          "US",
        "complex":       complejo,

        "pos":           pos,
        "jersey":        jersey,
        "skill":         skill,
        "result":        parsed["result"],
        "zone":          parsed["zone"],
        "raw_code":      codigo_compacto,
    }

    # 6. Campos VREN opcionales — solo se guardan si tienen valor
    if zone_dest:   evento["zone_dest"]   = zone_dest
    if hit_type:    evento["hit_type"]    = hit_type
    if serve_type:  evento["serve_type"]  = serve_type
    if kwargs.get("zone_vren"):      evento["zone_vren"]      = kwargs["zone_vren"]
    if kwargs.get("zone_dest_vren"): evento["zone_dest_vren"] = kwargs["zone_dest_vren"]
    if kwargs.get("coords_origin"):  evento["coords_origin"]  = kwargs["coords_origin"]
    if kwargs.get("coords_dest"):    evento["coords_dest"]    = kwargs["coords_dest"]
    
    # 7. Guardar en BD
    guardar_evento(set_id, modelo.rally_actual, evento)

    extras = []
    if zone_dest:  extras.append(f"dest={zone_dest}")
    if hit_type:   extras.append(f"hit={hit_type}")
    if serve_type: extras.append(f"serve={serve_type}")
    if contact_number: extras.append(f"toque={contact_number}")
    extras_str = f" [{', '.join(extras)}]" if extras else ""

    print(f"✅ Acción: {skill} {parsed['result']} "
          f"(#{jersey} pos {pos} zona {parsed['zone']}{extras_str}) [{complejo}]")

    return evento


def registrar_marcador(
    modelo: ModeloPartido,
    set_id: int,
    marcador: str
) -> Dict[str, Any]:
    """
    Registra un marcador de transición (oa, kv, c).
    """
    apply_marker(modelo.contexto, marcador)
    modelo.contexto.rally_step += 1

    # --- NUEVO: Reset de contactos por cambio de posesión explícito ---
    if marcador in ("oa", "kv"):
        modelo.contexto.cambio_de_posesion()
    # ------------------------------------------------------------------

    evento: Dict[str, Any] = {
        "type":       "marker",
        "ts":         int(time.time()),
        "set":        modelo.set_actual,
        "rally":      modelo.rally_actual,
        "rally_step": modelo.contexto.rally_step,

        "phase":      modelo.fase,
        "rotation_id": modelo.rotation_id,

        "marker":     marcador,

        "score_us":   modelo.puntos_us,
        "score_them": modelo.puntos_rival,
    }

    guardar_evento(set_id, modelo.rally_actual, evento)
    print(f"✅ Marcador registrado: {marcador}")

    return evento


def registrar_punto(
    modelo: ModeloPartido,
    set_id: int,
    ganador: str,
    winning_reason: Optional[str] = None   # ← AGREGAR
) -> Dict[str, Any]:
    """
    Registra fin de rally y maneja rotación automática.
    """
    fase_inicio     = modelo.fase
    rotation_inicio = modelo.rotation_id

    # 1. Evento rally_end
    evento_end: Dict[str, Any] = {
        "type":   "rally_end",
        "ts":     int(time.time()),
        "set":    modelo.set_actual,
        "rally":  modelo.rally_actual,
        "winner": ganador,
        "winning_reason": winning_reason,   # ← AGREGAR

        "phase_start":    fase_inicio,
        "rotation_start": rotation_inicio,

        "score_us_after":   modelo.puntos_us   + (1 if ganador == "US"   else 0),
        "score_them_after": modelo.puntos_rival + (1 if ganador == "THEM" else 0),
    }

    # 2. Guardar
    guardar_evento(set_id, modelo.rally_actual, evento_end)

    # 3. Actualizar marcador y fase
    modelo.actualizar_marcador(ganador)
    modelo.actualizar_fase(ganador)

    # 4. Rotación automática si corresponde
    auto_rotated = False
    if debe_rotar_automaticamente(ganador, fase_inicio):
        old_map        = dict(modelo.jersey_map)
        new_map        = modelo.generar_mapa_rotacion_horaria()
        new_rotation_id = bump_rotation_id(modelo.rotation_id)

        modelo.aplicar_rotacion(new_map, new_rotation_id)
        auto_rotated = True

        next_rally = modelo.rally_actual + 1
        evento_rot: Dict[str, Any] = {
            "type":  "rot",
            "ts":    int(time.time()),
            "set":   modelo.set_actual,
            "rally": next_rally,

            "mode":              "auto",
            "rotation_id_after": new_rotation_id,

            "mapping_before": old_map,
            "mapping_after":  new_map,

            "score_us":   modelo.puntos_us,
            "score_them": modelo.puntos_rival,
            "phase":      modelo.fase,
        }
        guardar_evento(set_id, next_rally, evento_rot)

    # 5. Avanzar rally (esto llama a modelo.contexto.reset() internamente)
    modelo.avanzar_rally()

    extra = " + ROTACIÓN AUTO" if auto_rotated else ""
    print(f"✅ Punto: {ganador}{extra} | "
          f"Marcador: {modelo.puntos_us}-{modelo.puntos_rival} | "
          f"Fase: {modelo.fase} | Rot: {modelo.rotation_id}")

    return evento_end


# Eventos que el usuario disparó intencionalmente
EVENTOS_ACCIONABLES = {"action", "marker", "rally_end", "sub"}


def undo(modelo: ModeloPartido, set_id: int) -> bool:
    """
    Deshace el último evento accionable completo.
    """
    ultimo = eliminar_ultimo_evento(set_id)
    if not ultimo:
        print("⚠️ No hay eventos para deshacer")
        return False

    tipo = ultimo.get("type", "")

    # Si borramos un rot (auto), seguimos hasta llevarnos su rally_end padre
    while tipo not in EVENTOS_ACCIONABLES:
        siguiente = eliminar_ultimo_evento(set_id)
        if not siguiente:
            break
        tipo = siguiente.get("type", "")

    # Reconstruir estado desde cero
    info = obtener_info_completa_set(set_id)
    modelo.set_actual   = info["set_number"]
    modelo.rally_actual = 1
    modelo.fase         = info["initial_phase"]
    modelo.puntos_us    = 0
    modelo.puntos_rival = 0
    modelo.rotation_id  = info["rotation_id_start"]
    modelo.jersey_map   = info["alineacion"]
    modelo.contexto.reset()

    eventos = obtener_eventos_del_set(set_id)
    _reconstruir_estado_desde_eventos(modelo, eventos)

    print(f"↩️ UNDO | {modelo.puntos_us}-{modelo.puntos_rival} | "
          f"Rally: {modelo.rally_actual} | Fase: {modelo.fase}")
    return True


def _reconstruir_estado_desde_eventos(modelo: ModeloPartido, eventos: list) -> None:
    """Reconstruye el estado del modelo aplicando todos los eventos en orden."""
    for e in eventos:
        tipo = e.get("type")

        if tipo == "rot":
            modelo.jersey_map  = e.get("mapping_after", modelo.jersey_map)
            modelo.rotation_id = e.get("rotation_id_after", modelo.rotation_id)

        elif tipo in ("marker", "action"):
            modelo.rally_actual = e.get("rally",       modelo.rally_actual)
            modelo.fase         = e.get("phase",        modelo.fase)
            modelo.rotation_id  = e.get("rotation_id", modelo.rotation_id)
            modelo.puntos_us    = e.get("score_us",    modelo.puntos_us)
            modelo.puntos_rival = e.get("score_them",  modelo.puntos_rival)
            modelo.contexto.rally_step = max(
                modelo.contexto.rally_step, e.get("rally_step", 0)
            )
            # También reconstruimos el contact_number para que los dashboards sean precisos
            if tipo == "action":
                 modelo.contexto.contact_counter = e.get("contact_number", 0)

        elif tipo == "rally_end":
            modelo.puntos_us    = e.get("score_us_after",   modelo.puntos_us)
            modelo.puntos_rival = e.get("score_them_after", modelo.puntos_rival)
            modelo.rally_actual = e.get("rally", modelo.rally_actual) + 1
            modelo.contexto.reset()

        elif tipo == "sub":
            pos       = e.get("pos")
            jersey_in = e.get("jersey_in")
            if pos and jersey_in is not None:
                modelo.jersey_map[pos] = jersey_in

                