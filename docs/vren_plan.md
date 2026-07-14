# Plan de Acción: Compatibilidad VREN y Arquitectura Multi-Dispositivo

**Versión 1.0 — Marzo 2026**

**Objetivo:** Transformar la app en una herramienta de captura de datos de nivel investigación, compatible con el estándar VREN (UCSB) y preparada para entrenar modelos de predicción de jugadas del colocador.

## 1. Estado Actual de la App

### 1.1 Capacidades Implementadas

- Registro de acciones en tiempo real: saque, ataque, recepción, bloqueo, defensa
- Captura de zona origen (grid de 6 zonas) y zona destino en ataques (doble toque)
- Marcador en vivo con gestión de fases Side-Out (SO) y Break Point (BP)
- Sistema de rotaciones y seguimiento del jersey por posición (1–6 + líbero)
- Gestión de sustituciones con evento persistido en BD
- Botón Undo con lógica LIFO — deshace el último evento registrado
- Mapas de calor por zona: ataque, recepción, saque, defensa, dirección de ataques con flechas
- Dashboard táctico: métricas globales, balance por rotación, líderes del set
- Exportación a CSV compatible con MaxPreps
- Internacionalización (i18n) en 5 idiomas: ES, EN, IT, PT, FR
- Base de datos SQLite local con estructura: `matches → sets → rally_events`

### 1.2 Estructura de Datos Actual

Cada evento se guarda en la tabla `rally_events` como un JSON con la siguiente estructura:

| Campo | Valores posibles | Notas |
|---|---|---|
| `type` | action / rally_end / rot / sub | Tipo de evento |
| `skill` | serve / attack / reception / block / dig | Sin SET |
| `pos` | 1 – 6 | Slot del jugador (posición en cancha) |
| `jersey` | número de camiseta | Jersey resuelto al momento |
| `zone` | 1 – 6 | Zona origen (grid 6 zonas) |
| `zone_dest` | 1 – 6 (solo ataque) | Zona destino del ataque |
| `result` | ace / kill / error / blocked / ... | Calidad del resultado |
| `team` | US (solo equipo propio) | No registra rival |
| `rotation_id` | 1 – 6 | Rotación actual |
| `ts` | timestamp Unix | Tiempo del evento |

## 2. El Caso Ideal: Estándar VREN

### 2.1 ¿Qué es VREN?

VREN (Volleyball Rally Expression Notation) es un lenguaje descriptivo diseñado por investigadores de la Universidad de California Santa Bárbara (UCSB) para codificar de forma estructurada todos los eventos de un rally de voleibol indoor. Su objetivo es transformar video de partidos en datos estructurados que puedan ser consumidos por modelos de Machine Learning.

**Artículos de referencia:**

- Xia et al. (2022). *VREN: Volleyball Rally Dataset with Expression Notation Language*. UCSB.
- Tracy, Xia, Rasla et al. *Graph Encoding and Neural Network Approaches for Volleyball Analytics: From Game Outcome to Individual Play Predictions*. UCSB.

### 2.2 Estructura de un Rally en VREN

En VREN, un partido es una secuencia de rallies. Cada rally es una secuencia de rounds (uno por equipo). Cada round tiene exactamente hasta 3 contactos: pase, set, ataque. Cada contacto captura:

| Campo | Tipo | Descripción |
|---|---|---|
| `team` | A / B | Equipo que ejecuta la acción |
| `skill` | serve / pass / set / attack / block / dig | Tipo de habilidad — incluye SET |
| `contact_number` | 1 / 2 / 3 | Número de contacto dentro del round |
| `zone_origin` | Grid 26 zonas | Zona donde ocurre la acción |
| `zone_dest` | Grid 26 zonas | Zona destino (set y ataque) |
| `result` | kill / ace / error / blocked / ... | Resultado de la acción |
| `hit_type` | spike / tip / roll / off-speed / dump | Tipo de golpe (solo ataque) |
| `serve_type` | float / jump / jump-float | Tipo de saque |
| `winning_reason` | kill / ace / error_rival / block | Razón de fin de rally |
| `winner` | A / B | Equipo que gana el rally |

## 3. Análisis de Brechas: Tu App vs VREN

### 3.1 Tabla Comparativa

| Campo VREN | Tu App Hoy | Estado |
|---|---|---|
| team (ambos equipos) | Solo equipo propio (US) | ❌ Falta rival |
| skill: SET | No existe | ❌ Crítico |
| contact_number (1°/2°/3°) | No existe | ❌ Crítico |
| zone (grid 26 zonas) | Grid 6 zonas | ⚠️ Resolución baja |
| zone_dest (set y ataque) | Solo en ataque | ⚠️ Parcial |
| hit_type (spike/tip/roll...) | No existe | ❌ Falta |
| serve_type (float/jump...) | No existe | ❌ Falta |
| result / quality | Implementado | ✅ OK |
| jersey del jugador | Implementado | ✅ OK |
| rotation_id | Implementado | ✅ OK |
| winner + winning_reason | Parcial (winner solo) | ⚠️ Parcial |
| timestamp por evento | Implementado (Unix) | ✅ OK |

### 3.2 Impacto de Cada Brecha en ML

- **Sin SET:** Imposible entrenar ningún modelo de predicción de colocador. Es el campo más importante del segundo artículo de UCSB.
- **Sin contact_number:** Los modelos de secuencia (LSTM, GRU, Transformer) necesitan saber si una acción es pase, set o remate para modelar el flujo del rally.
- **Sin rival:** Los modelos de predicción de resultado de rally no pueden funcionar sin las acciones del equipo contrario. VREN registra ambos equipos.
- **Sin hit_type / serve_type:** Reduce la capacidad predictiva de los modelos de clasificación de jugadas. Los artículos usan estos campos para las tareas de Setting/Hitting Type Prediction.
- **Zonas 6 vs 26:** Los mapas de calor del paper tienen mayor resolución. Sin embargo, esto se puede resolver en el export service sin tocar la UI (mapeo 6→26 aproximado).

## 4. Propuesta: Arquitectura Multi-Dispositivo

### 4.1 Contexto y Motivación

Para registrar ambos equipos en tiempo real (requisito VREN), se propone operar con dos dispositivos en el mismo partido: Tablet A para el equipo local y Tablet B para el equipo rival, sincronizando datos durante tiempos muertos y entre sets.

### 4.2 Evaluación de la Propuesta

**Veredicto:** La arquitectura es técnicamente sólida y está bien pensada. Los tres problemas identificados tienen soluciones viables. Se recomienda adoptar con los ajustes descritos a continuación.

**Fortalezas de la propuesta:**

- Bases de datos aisladas: elimina problemas de concurrencia durante el juego en vivo
- Sincronización por lotes: adecuada para la naturaleza del voleibol (tiempos entre sets)
- Tablet A como fuente de verdad: resuelve el problema del conflicto de marcador
- Undo local independiente: el estadista del rival puede corregir sin afectar los datos de Tablet A

**Riesgos y ajustes recomendados:**

- **Riesgo 1 — Sincronización de tiempo:** El handshake por QR es correcto. Importante: guardar el offset como `partido_start_ms` en `preferencias.json` y calcular todos los timestamps como `(time.time() - offset)`. Sin esto la fusión de eventos es imposible.
- **Riesgo 2 — Inyección del rally_id correcto:** La Tablet B no conoce los IDs de rally de la Tablet A. Solución: la Tablet B guarda solo timestamps; la Tablet A resuelve a qué `rally_id` pertenece cada evento por rango de tiempo durante el merge.
- **Riesgo 3 — Conflicto en fusión:** Si la Tablet B envía un evento en el mismo timestamp que uno de Tablet A (imposible en práctica pero hay que manejarlo), aplicar regla: equipo propio (A) tiene prioridad sobre equipo rival (B) en conflicto.
- **Ajuste recomendado:** Agregar campo `device_id` en cada evento ('A' o 'B') para trazabilidad y depuración post-partido.

### 4.3 Diseño del JSON de Sincronización (Tablet B → Tablet A)

El paquete JSON que exporta Tablet B debe contener:

```json
{
  "sync_version": 1,
  "device_id": "B",
  "match_id": "uuid-del-partido",
  "partido_start_ms": 1709750400000,
  "team": "THEM",
  "eventos": [
    {
      "ts_offset_ms": 12345,
      "type": "action",
      "skill": "attack",
      "contact_number": 3,
      "jersey": 14,
      "zone": "4",
      "zone_dest": "1",
      "hit_type": "spike",
      "result": "kill",
      "device_id": "B"
    }
  ]
}
```

El campo `ts_offset_ms` es el tiempo en milisegundos transcurrido desde `partido_start_ms` (el handshake inicial). Esto hace la fusión independiente de la hora del sistema de cada dispositivo.

## 5. Plan de Implementación por Fases

| Fase | Objetivo | Prioridad | Impacto ML |
|---|---|---|---|
| Fase 1 | Agregar SET como acción registrable con zona origen + zona destino + tipo de colocación | CRÍTICA | Sin esto ningún modelo de colocador es posible |
| Fase 2 | Agregar `contact_number` automático (1°/2°/3° contacto por round) | CRÍTICA | Necesario para modelos de secuencia temporal |
| Fase 3 | Agregar `hit_type` en ataque y `serve_type` en saque | ALTA | Habilita Setting/Hitting Type Prediction del paper 2 |
| Fase 4 | Agregar `winning_reason` al fin de rally | ALTA | Completa los datos de nivel rally para Rally Outcome Prediction |
| Fase 5 | Implementar handshake multi-dispositivo + export JSON Tablet B | ALTA | Habilita registro del equipo rival |
| Fase 6 | Implementar API Flask/Socket en Tablet A para recibir sync de Tablet B | ALTA | Completa el ecosistema multi-dispositivo |
| Fase 7 | Crear `export_service_vren.py` con mapeo de zonas 6→26 | MEDIA | Permite usar datos directamente con código UCSB |
| Fase 8 | Rediseñar UI de rallies para flujo por contacto (pase→set→ataque) | MEDIA | Mejora calidad y velocidad de captura |

### 5.1 Detalle: Fase 1 — Agregar SET

El SET es el cambio más importante. Requiere:

- Agregar botón SET en la fila de acciones de `pantalla_rallies`
- Definir botones de quality para SET: perfecto / bueno / malo / error / dump
- Capturar zona origen (posición del colocador) y zona destino (hacia dónde coloca)
- Agregar `lbl_accion_set = StringProperty` en `pantalla_rallies.py`
- Agregar clave `set` en todas las secciones `acciones` de los 5 archivos JSON de idioma
- Agregar `skill: 'set'` en el servicio de registro de acciones

### 5.2 Detalle: Fase 2 — contact_number

El número de contacto (1° pase, 2° set, 3° ataque) debe calcularse automáticamente sin que el usuario lo ingrese manualmente. Lógica:

- Cada vez que se registra `rally_end`, resetear `contact_counter = 0`
- Cada vez que cambia el equipo en posesión, resetear `contact_counter = 0`
- Cada acción incrementa `contact_counter` en 1 y lo guarda en el evento
- Si `contact_counter` llega a 3 y no hay `rally_end`, mostrar advertencia visual

### 5.3 Detalle: Fase 5 — Handshake Multi-dispositivo

Flujo del handshake inicial:

1. Tablet A genera un QR que contiene: `match_id` + `partido_start_ms` (timestamp Unix ms)
2. Tablet B escanea el QR con la cámara
3. Tablet B guarda `partido_start_ms` en su `preferencias.json` local
4. Todos los eventos de Tablet B se guardan con `ts_offset_ms = int((time.time() * 1000) - partido_start_ms)`
5. Al sincronizar, Tablet A convierte: `ts_real = partido_start_ms + ts_offset_ms`
6. Tablet A asigna cada evento al `rally_id` cuyo rango de tiempo corresponde

## 6. Retos Técnicos y Soluciones

| Reto | Solución Propuesta | Complejidad |
|---|---|---|
| Registrar SET sin ralentizar el juego | Flujo de 2 toques (igual que ataque): zona colocador → zona destino → quality. Opcional en tiempo real. | Media |
| UI con más acciones sin saturar la pantalla | Reorganizar acciones en 2 filas: Fila 1 (serve/attack/set), Fila 2 (reception/block/dig) | Baja |
| Sincronización de relojes entre dispositivos | Handshake QR con `partido_start_ms` como ancla de tiempo relativo | Media |
| Asignar rally_id correcto a eventos del rival | Tablet A resuelve por rangos de timestamp en el merge, no por ID directo | Alta |
| Mapeo de 6 zonas → 26 zonas VREN | Tabla de conversión en `export_service_vren.py`. Zona 1 → zonas 1,2 VREN según contexto | Baja |
| Genera código QR sin internet | Librería `qrcode` de Python, genera imagen local | Baja |
| Escaneo de QR en Kivy | Librería `pyzbar` + OpenCV para captura de cámara en Tablet B | Alta |

## 7. Próximo Paso Inmediato

**FASE 1:** Agregar la acción SET a la pantalla de rallies — es el cambio de mayor impacto y el punto de entrada para habilitar todos los modelos predictivos descritos en los artículos VREN.

**Archivos a modificar:**

- `pantalla_rallies.py` — agregar `lbl_accion_set StringProperty`, lógica `on_action_set()`, botones quality para set
- `pantalla_rallies.kv` — nuevo botón SET en la fila de acciones
- `es.json`, `en.json`, `it.json`, `pt.json`, `fr.json` — agregar clave `acciones.set` y quality para set
- `partido_en_vivo_service.py` — validar que `skill='set'` se guarda correctamente
- `rally_service.py` — verificar que `zone_dest` se persiste también para el set

**Orden sugerido de trabajo:** Modelo de datos → Lógica Python → UI Kivy → JSON idiomas → Prueba end-to-end
