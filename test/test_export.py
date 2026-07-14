
"""
Script de prueba para la exportación a CSV.
Busca el último set registrado en la base de datos y genera su archivo CSV.
"""

from APP.DATA.database import get_connection
from APP.SERVICIOS.export_service import exportar_set_a_csv

def obtener_ultimo_set_id() -> int:
    """Busca el ID del set más reciente en la base de datos."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Ordenamos por ID de forma descendente y tomamos el primero
    cursor.execute("SELECT id FROM sets ORDER BY id DESC LIMIT 1")
    resultado = cursor.fetchone()
    
    conn.close()
    
    if resultado:
        return resultado[0]
    return None

def probar_exportacion():
    print("🔍 Buscando el último set en la base de datos...")
    set_id = obtener_ultimo_set_id()
    
    if not set_id:
        print("❌ No se encontraron sets en la base de datos.")
        print("💡 Sugerencia: Abre tu aplicación, crea un partido, registra un par de acciones y vuelve a correr este script.")
        return
        
    print(f"✅ Se encontró el set con ID: {set_id}")
    print("⏳ Generando archivo CSV...")
    
    try:
        # Llamamos a nuestro nuevo servicio
        ruta_archivo = exportar_set_a_csv(set_id)
        print("🎉 ¡ÉXITO! Exportación completada.")
        print(f"📁 Tu archivo está listo en: {ruta_archivo}")
    except Exception as e:
        print(f"❌ Ocurrió un error al exportar: {e}")

if __name__ == "__main__":
    probar_exportacion()