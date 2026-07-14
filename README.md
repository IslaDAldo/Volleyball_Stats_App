# Volleyball Stats App

Aplicacion de escritorio construida en Kivy para el registro de acciones en tiempo real durante partidos de voleibol - saques, ataques, recepciones, bloqueos y defensas - con captura de zona de cancha, marcador en vivo, rotaciones y exportacion de datos.

El proyecto esta evolucionando hacia el estandar VREN (Volleyball Rally Expression Notation, UCSB) para que los datos capturados sean directamente utilizables en modelos de Machine Learning de prediccion de jugadas.

## Capturas de la App

Volleyball Stats App permite registrar partidos en tiempo real y analizar el rendimiento del equipo con métricas y mapas visuales.

### Configuración de alineación inicial
Define la fase inicial (saque/recepción) y asigna los números de camiseta a cada posición de la formación titular, incluyendo al líbero.

![Alineación inicial](docs/images/inicio.png)

### Registro de saque en vivo
Pantalla principal de captura: jugador, zona de origen/destino, tipo de saque (float/jump/j-float) y resultado (ace/in play/error), con marcador y fase (SO/BP) siempre visibles.

![Registro de saque](docs/images/Ejecutar_saque.png)

### Registro de ataque en vivo
Mismo flujo de captura aplicado al ataque: zona de origen, zona destino, tipo de golpe (spike/tip/roll/off-speed/dump) y calidad del resultado (kill/in play/blocked/error).

![Registro de ataque](docs/images/Ejecutar_ataque.png)

### Dashboard táctico
Métricas globales del partido en tiempo real — eficiencia de ataque, recepción, side-out % y break point % — para apoyar decisiones tácticas durante el juego.

![Dashboard táctico](docs/images/dashboard.png)

### Mapas de análisis visual
Visualización espacial del desempeño por zona: mapa de calor de acciones y mapas de dirección de ataque y saque, con trayectorias y tasas de éxito.

![Mapa de calor](docs/images/Mapa_calor.png)
![Dirección de ataque](docs/images/Mapa_direccion_ataque.png)
![Dirección de saque](docs/images/Mapa_direccion_saque.png)

### Reporte final y exportación
Reporte completo del partido con formato compatible VREN (contacto, zona, coordenadas XY, fase) y exportación a CSV compatible con MaxPreps.

![Reporte final](docs/images/reporte_final.png)

## Funcionalidades actuales

- Registro de acciones en tiempo real: saque, ataque, recepcion, bloqueo, defensa
- Captura de zona origen (grid de 6 zonas) y zona destino en ataques
- Marcador en vivo con gestion de fases Side-Out (SO) y Break Point (BP)
- Sistema de rotaciones y seguimiento de jersey por posicion (1-6 + libero)
- Gestion de sustituciones con evento persistido en base de datos
- Undo con logica LIFO para deshacer el ultimo evento registrado
- Mapas de calor por zona: ataque, recepcion, saque, defensa
- Dashboard tactico con metricas globales y balance por rotacion
- Exportacion a CSV compatible con MaxPreps
- Internacionalizacion en 5 idiomas: ES, EN, IT, PT, FR
- Base de datos SQLite local

## Arquitectura

El proyecto sigue una separacion por capas:

    APP/
    |-- CORE/        Modelos y logica de dominio (partido, rotacion, parser)
    |-- DATA/         Persistencia (SQLite)
    |-- SERVICIOS/    Logica de aplicacion (rallies, sets, partidos en vivo, exportacion)
    +-- UI/           Presentacion (pantallas Kivy .py + .kv)

## Hacia el estandar VREN

Este proyecto esta siendo extendido para alinearse con VREN (Xia et al., UCSB), un lenguaje de notacion disenado para codificar rallies de voleibol de forma estructurada y utilizable en modelos de ML. El plan completo de brechas, arquitectura multi-dispositivo y fases de implementacion esta documentado en docs/vren_plan.md.

## Evolucion del proyecto

La app comenzo como un prototipo de linea de comandos para probar la logica de captura de rallies, antes de convertirse en la aplicacion con GUI e interfaz por capas actual. El prototipo original se conserva en docs/legacy/ como referencia del proceso.

## Stack tecnologico

- Python 3.11
- Kivy 2.3.1 (interfaz grafica)
- SQLite (persistencia local)
- uv (gestion de entorno y dependencias)

## Instalacion y uso

Requiere tener uv instalado (https://docs.astral.sh/uv/).

    git clone https://github.com/IslaDAldo/volleyball-stats-app.git
    cd volleyball-stats-app
    uv sync
    uv run main.py

## Tests

    uv run pytest test/

## Roadmap / Vision a futuro

- Registro de ambos equipos (arquitectura multi-dispositivo)
- Exportacion de datos completa a formato VREN
- App movil publicada en App Store, con herramienta de estadistica y analisis de datos
- Modulo de analisis con IA integrada para prediccion de jugadas

## Licencia

Este proyecto esta bajo la licencia MIT - ver LICENSE para mas detalles.
