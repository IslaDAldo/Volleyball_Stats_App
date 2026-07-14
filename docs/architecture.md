# Arquitectura

Volleyball Stats App sigue una arquitectura en capas, separando claramente el dominio del voleibol, la persistencia de datos, la lógica de aplicación y la interfaz de usuario. El objetivo es que cada capa pueda evolucionar (por ejemplo, hacia el estándar VREN — ver [`vren_plan.md`](vren_plan.md)) sin forzar cambios en las demás.

## Diagrama de capas

```mermaid
graph TD
    UI["APP/UI<br/>Pantallas Kivy (.py + .kv)"]
    SERVICIOS["APP/SERVICIOS<br/>Lógica de aplicación"]
    CORE["APP/CORE<br/>Dominio (reglas de voleibol)"]
    DATA["APP/DATA<br/>SQLite"]

    UI --> SERVICIOS
    SERVICIOS --> CORE
    SERVICIOS --> DATA
    CORE -.->|modelos de datos| DATA
```

- **APP/UI** — Pantallas Kivy (`.py` + `.kv`). Captura la interacción del usuario (taps, botones de acción) y muestra el estado del partido. No contiene lógica de negocio.
- **APP/SERVICIOS** — Orquesta los casos de uso: valida qué acción se registró, arma el evento, decide cuándo cambia el marcador o la rotación, y coordina el guardado en `APP/DATA`.
- **APP/CORE** — El dominio puro del voleibol: reglas de rotación, fases Side-Out/Break Point, validaciones de un rally, independiente de Kivy o de SQLite.
- **APP/DATA** — Persistencia en SQLite: esquema `matches → sets → rally_events`, y las consultas/escrituras a la base de datos.

## Flujo de un evento: registrar un ataque

Ejemplo de cómo viaja un evento desde que el usuario toca un botón en pantalla hasta que queda persistido:

```mermaid
sequenceDiagram
    participant Usuario
    participant UI as APP/UI<br/>pantalla_rallies
    participant Serv as APP/SERVICIOS<br/>servicio de registro
    participant Core as APP/CORE<br/>dominio
    participant Data as APP/DATA<br/>SQLite

    Usuario->>UI: Toca "Ataque" + zona origen + zona destino + calidad
    UI->>Serv: registrar_accion(skill="attack", zona, zona_dest, resultado)
    Serv->>Core: construir evento válido según reglas del rally actual
    Core-->>Serv: evento de dominio (rally_event)
    Serv->>Data: guardar en rally_events (partido, set, rally activos)
    Data-->>Serv: confirmación de escritura
    Serv-->>UI: actualizar marcador / estado del rally
    UI-->>Usuario: refresca pantalla (marcador, historial, undo disponible)
```

> Nota: los nombres exactos de clases y métodos en este diagrama son ilustrativos, basados en la estructura general del proyecto. Ajusta los nombres para que coincidan exactamente con tus archivos (`pantalla_rallies.py`, `partido_en_vivo_service.py`, `rally_service.py`, etc.) si difieren.

## Evolución hacia VREN

La app está evolucionando hacia el estándar VREN (UCSB) para preparar los datos de cara a modelos de Machine Learning de predicción de jugadas del colocador. El plan de fases completo — qué campos faltan, prioridad y cómo se van a agregar — está documentado en [`vren_plan.md`](vren_plan.md).
