
"""
Parser extensible para acciones de voleibol.

Formato actual: <accion><jugador><zona><calidad>
Ejemplos: s26a, a24k, r36p, d15+, b33k

Diseñado para ser extensible a VEREN en el futuro.
"""

from typing import Dict, Any
from abc import ABC, abstractmethod


class ActionParser(ABC):
    """Clase base para parsers de acciones."""
    
    @abstractmethod
    def parse(self, code: str) -> Dict[str, Any]:
        """
        Parsea código de acción.
        
        Returns:
            {
                "raw": código original,
                "pos": posición ("1"-"6" o "q"),
                "zone": zona (1-6),
                "skill": tipo ("serve", "attack", "reception", "dig", "block"),
                "result": resultado
            }
        """
        pass


class CompactParser(ActionParser):
    """
    Parser para formato compacto: <accion><jugador><zona><calidad>
    
    Acciones:
        a = attack, s = serve, r = reception, d = dig, b = block
    
    Jugador:
        1-6 = posiciones, q = líbero
    
    Zona:
        1-6 = zonas de cancha
    
    Calidad (depende de la acción):
        attack: k=kill, c=cont, e=error, m=blocked
        serve: a=ace, i=in_play, e=error
        reception/dig: p=perfecta, +=positiva, !=neutral, -=error
        block: k=point, t=touch, n=none
    """
    
    def parse(self, code: str) -> Dict[str, Any]:
        code = code.strip()
        
        if len(code) < 4:
            raise ValueError(f"Código muy corto: '{code}' (mínimo 4 caracteres)")
        
        action = code[0].lower()
        pos = code[1].lower()
        zone_ch = code[2]
        quality = code[3]
        
        # Validar posición
        if pos not in list("123456") + ["q"]:
            raise ValueError(
                f"Posición inválida: '{pos}'. Usa 1-6 o 'q' (líbero)"
            )
        
        # Validar zona
        if not zone_ch.isdigit():
            raise ValueError(f"Zona inválida: '{zone_ch}'. Debe ser 1-6")
        
        zone = int(zone_ch)
        if zone < 1 or zone > 6:
            raise ValueError(f"Zona fuera de rango: {zone}. Debe ser 1-6")
        
        # Mapear acción a skill
        skill_map = {
            "a": "attack",
            "s": "serve",
            "r": "reception",
            "d": "dig",
            "b": "block",
            "e": "set"
        }
        
        if action not in skill_map:
            raise ValueError(
                f"Acción desconocida: '{action}'. "
                f"Usa: a/s/r/d/b/e"
            )
        
        skill = skill_map[action]
        
        # Mapear calidad según skill
        result = self._map_quality(skill, quality, code)
        
        return {
            "raw": code,
            "pos": pos,
            "zone": zone,
            "skill": skill,
            "result": result,
        }
    
    def _map_quality(self, skill: str, quality: str, code: str) -> str:
        """Mapea calidad según tipo de acción."""
        
        quality_maps = {
            "attack": {
                "k": "kill",
                "c": "cont",
                "e": "error",
                "m": "blocked"
            },
            "serve": {
                "a": "ace",
                "i": "in_play",
                "e": "error"
            },
            "reception": {
                "p": "p",  # perfecta
                "P": "p",
                "+": "+",
                "!": "!",
                "-": "-"
            },
            "dig": {
                "p": "p",
                "P": "p",
                "+": "+",
                "!": "!",
                "-": "-"
            },
            "block": {
                "k": "point",
                "t": "touch",
                "n": "none"
            },
            "set": {
                "p": "perfect", # Perfecta
                "P": "perfect",
                "+": "good",    # Buena
                "-": "bad",     # Mala
                "e": "error",   # Error de voleo
                "d": "dump"     # Toque de segunda
            }
        }
        
        qmap = quality_maps.get(skill, {})
        
        if quality not in qmap:
            valid = ", ".join(qmap.keys())
            raise ValueError(
                f"Calidad '{quality}' inválida para '{skill}' en '{code}'. "
                f"Válidos: {valid}"
            )
        
        return qmap[quality]


class VerenParser(ActionParser):
    """Parser futuro para formato VEREN (placeholder)."""
    
    def parse(self, code: str) -> Dict[str, Any]:
        raise NotImplementedError(
            "Parser VEREN no implementado aún. Usa formato compacto."
        )


def get_parser(formato: str = "compact") -> ActionParser:
    """
    Factory para obtener parser según formato.
    
    Args:
        formato: "compact" o "veren"
    
    Returns:
        Instancia del parser
    """
    parsers = {
        "compact": CompactParser,
        "veren": VerenParser,
    }
    
    if formato.lower() not in parsers:
        raise ValueError(
            f"Formato desconocido: '{formato}'. "
            f"Disponibles: {', '.join(parsers.keys())}"
        )
    
    return parsers[formato.lower()]()


def parse_compact(code: str) -> Dict[str, Any]:
    """
    Función de conveniencia para parsear formato compacto.
    
    Args:
        code: Código tipo "s26a"
    
    Returns:
        Dict con acción parseada
    
    Example:
        >>> parse_compact("s26a")
        {'raw': 's26a', 'pos': '2', 'zone': 6, 'skill': 'serve', 'result': 'ace'}
    """
    parser = CompactParser()
    return parser.parse(code)