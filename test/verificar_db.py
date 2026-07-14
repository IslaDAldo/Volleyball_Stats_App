"""
Script de verificación de datos VREN en volleyball.db
Buscador inteligente de bases de datos de Kivy (AppData).
"""

import sqlite3
import json
import os
from pathlib import Path
from datetime import datetime

def encontrar_db_kivy():
    print("🔍 Buscando la base de datos oculta de Kivy...")
    
    rutas_a_probar = []
    
    # 1. Si estamos en Windows, Kivy guarda en AppData/Roaming/
    appdata = os.environ.get('APPDATA')
    if appdata:
        appdata_path = Path(appdata)
        if appdata_path.exists():
            for carpeta in os.listdir(appdata_path):
                # Buscamos cualquier carpeta que suene a nuestra app
                if "volley" in carpeta.lower() or "stats" in carpeta.lower():
                    posible_db = appdata_path / carpeta / "DATOS_PARTIDOS" / "volleyball.db"
                    rutas_a_probar.append(posible_db)
    
    # 2. Rutas relativas locales (por si acaso)
    rutas_a_probar.extend([
        Path("../DATOS_PARTIDOS/volleyball.db"),
        Path("DATOS_PARTIDOS/volleyball.db"),
        Path("../../DATOS_PARTIDOS/volleyball.db")
    ])
    
    for ruta in rutas_a_probar:
        if ruta.exists():
            return ruta
            
    return None

def verificar_datos_vren():
    DB_PATH = encontrar_db_kivy()
    
    if not DB_PATH:
        print("❌ No se encontró la base de datos en ninguna parte.")
        print("💡 Sugerencia: Abre la aplicación de Kivy, registra un ataque nuevo y vuelve a correr este script.")
        return

    print(f"✅ ¡ÉXITO! Base de datos encontrada en:\n📁 {DB_PATH.resolve()}")
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    print("=" * 70)
    print("🏐 DIAGNÓSTICO DE PRECISIÓN VREN - VOLLEYBALL STATS")
    print("=" * 70)

    # Buscar solo eventos de acción
    cursor.execute("""
        SELECT id, set_id, rally_number, created_at, data
        FROM rally_events 
        WHERE event_type = 'action'
        ORDER BY id DESC LIMIT 15
    """)
    
    eventos = cursor.fetchall()

    if not eventos:
        print("⚠️ No hay eventos de tipo 'action' registrados todavía.")
        conn.close()
        return

    print(f"📊 Analizando las últimas {len(eventos)} acciones registradas:\n")

    for row in reversed(eventos):
        e_id, set_id, rally_num, created_at, data_str = row
        fecha = datetime.fromtimestamp(created_at).strftime("%H:%M:%S")
        
        try:
            data = json.loads(data_str)
        except json.JSONDecodeError:
            print(f"[{fecha}] ❌ Acción ID {e_id}: JSON CORRUPTO")
            continue
            
        skill = data.get("skill", "N/A").upper()
        result = data.get("result", "N/A")
        contact = data.get("contact_number", 0)
        
        zona_6 = data.get("zone", "-")
        zona_vren = data.get("zone_vren")
        coords_orig = data.get("coords_origin")
        
        zona_dest_6 = data.get("zone_dest", "-")
        zona_dest_vren = data.get("zone_dest_vren")
        coords_dest = data.get("coords_dest")

        print(f"⚡ [Rally {rally_num} | {fecha}] {skill} ({result}) - Toque #{contact}")
        
        # Verificar Origen
        if zona_vren and coords_orig:
            print(f"   ✅ ORIGEN  : Sub-Zona VREN [{zona_vren}] | Coordenadas: {coords_orig}")
        else:
            print(f"   ⚠️ ORIGEN  : Clásico (Zona {zona_6}). No hay datos VREN.")

        # Verificar Destino
        if skill.lower() in ["attack", "set"]:
            if zona_dest_vren and coords_dest:
                print(f"   ✅ DESTINO : Sub-Zona VREN [{zona_dest_vren}] | Coordenadas: {coords_dest}")
            elif zona_dest_6 != "-" and zona_dest_6 != "":
                print(f"   ⚠️ DESTINO : Clásico (Zona {zona_dest_6}). No hay datos VREN.")
            else:
                print(f"   ℹ️ DESTINO : No se registró (opcional).")

        print("-" * 70)

    print("✅ Verificación VREN completada.")
    print("=" * 70)
    conn.close()

if __name__ == "__main__":
    verificar_datos_vren()