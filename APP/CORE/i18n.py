import json
from pathlib import Path

class I18n:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._strings = {}
            cls._instance.idioma_actual = "es"
        return cls._instance

    def cargar(self, idioma: str) -> None:
        ruta = Path("LOCALES") / f"{idioma}.json"
        if not ruta.exists():
            ruta = Path("LOCALES") / "es.json"
        with open(ruta, encoding="utf-8") as f:
            self._strings = json.load(f)
        self.idioma_actual = idioma

    def t(self, clave: str, fallback: str = None) -> str:
        partes = clave.split(".")
        valor = self._strings
        for parte in partes:
            if isinstance(valor, dict):
                valor = valor.get(parte)
            else:
                valor = None
                break
        if isinstance(valor, str):
            return valor
        return fallback if fallback else clave

# Instancia global
i18n = I18n()