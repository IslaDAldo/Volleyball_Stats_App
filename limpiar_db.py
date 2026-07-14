
import os
import platform

def limpiar_base_de_datos(app_name="volley"):
    """
    Busca y elimina volleyball.db en todas las rutas posibles sin necesidad
    de abrir la ventana de Kivy.
    """
    rutas_posibles = []
    
    # 1. Ruta Fallback (Carpeta local del proyecto)
    base_dir_local = os.path.abspath(os.path.dirname(__file__))
    rutas_posibles.append(os.path.join(base_dir_local, "APP", "DATA", "DATOS_PARTIDOS", "volleyball.db"))
    
    # 2. Rutas nativas de Kivy según el Sistema Operativo
    home = os.path.expanduser("~")
    sistema = platform.system()
    
    if sistema == "Windows":
        # Windows AppData
        appdata = os.environ.get("APPDATA", "")
        rutas_posibles.append(os.path.join(appdata, app_name, "DATOS_PARTIDOS", "volleyball.db"))
    elif sistema == "Darwin":
        # macOS Application Support
        rutas_posibles.append(os.path.join(home, "Library", "Application Support", app_name, "DATOS_PARTIDOS", "volleyball.db"))
    else:
        # Linux / Otros
        rutas_posibles.append(os.path.join(home, ".config", app_name, "DATOS_PARTIDOS", "volleyball.db"))
        
    # Ejecutar la limpieza
    archivos_borrados = 0
    print("🧹 Iniciando protocolo de limpieza de base de datos...")
    
    for ruta in rutas_posibles:
        if os.path.exists(ruta):
            try:
                os.remove(ruta)
                print(f"✅ 🗑️ ELIMINADA: {ruta}")
                archivos_borrados += 1
            except Exception as e:
                print(f"❌ Error al intentar borrar {ruta}: {e}")
                
    if archivos_borrados == 0:
        print("🤷‍♂️ No se encontró ninguna base de datos. ¡Ya estaba limpia!")
    else:
        print(f"✨ ¡Limpieza completada! Se borraron {archivos_borrados} archivo(s).")
        print("🏐 La próxima vez que inicies la app, se creará una BD totalmente fresca.")

if __name__ == "__main__":
    # ⚠️ IMPORTANTE: 
    # Kivy nombra la carpeta basándose en tu clase principal en minúsculas.
    # Ej: Si tu clase es "VolleyApp", la carpeta será "volley" (quita la palabra 'app').
    # Si tu clase es "MainApp", la carpeta es "main".
    # Cambia "volley" por el nombre correcto de tu app.
    
    NOMBRE_CARPETA_KIVY = "volleyballstats"
    
    limpiar_base_de_datos(NOMBRE_CARPETA_KIVY)