from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
from shapely.geometry import Polygon, Point
from ezdxf.layouts import Modelspace
import logging

logger = logging.getLogger(__name__)


@dataclass
class SubZone:
    """
    Zona secundaria de iluminación dentro de una habitación.
    """
    polygon: Polygon
    lighting_type_id: str
    num_lights: int = 1


@dataclass
class Room:
    """
    Representación lógica de una habitación.
    """
    id: int
    polygon: Polygon
    room_type: str = "unknown"
    detected_keywords: List[str] = field(default_factory=list)
    detected_blocks: List[str] = field(default_factory=list)

    # Propiedades de Muros y Geometría
    wall_types: List[str] = field(default_factory=list)
    original_points: List[Tuple[float, float]] = field(default_factory=list)

    # Propiedades Eléctricas
    num_lights: int = 1
    lighting_type_id: str = "bala_10w"  # ID por defecto de la librería
    sub_zones: List[SubZone] = field(default_factory=list)
    switch_point: Optional[Tuple[float, float]] = None  # Coordenada (x, y) del interruptor

    @property
    def area(self) -> float:
        return self.polygon.area

    @property
    def centroid(self):
        return self.polygon.centroid

    def contains_point(self, x: float, y: float) -> bool:
        """
        Verifica si una coordenada (x, y) está dentro del polígono de la habitación.
        """
        return self.polygon.contains(Point(x, y))


class RoomClassifier:
    def __init__(self, config: Dict, msp: Modelspace):
        self.definitions = config.get('room_definitions', {})
        self.msp = msp
        self.layer_text = config['project_settings']['layer_names'].get('text', 'A-TEXTO')
        self.layer_furniture = config['project_settings']['layer_names'].get('furniture', 'A-MUEBLES')

    def classify_rooms(self, polygons: List[Polygon]) -> List[Room]:
        """
        Toma una lista de polígonos geométricos y devuelve objetos Room clasificados.
        """
        rooms = []

        # Cachear entidades de contexto para no consultar el DXF por cada polígono
        text_entities = self._get_text_entities()
        block_entities = self._get_block_entities()

        for idx, poly in enumerate(polygons):
            room = Room(id=idx + 1, polygon=poly)

            # 1. Analizar Texto dentro del polígono
            for text, location in text_entities:
                if poly.contains(Point(location)):
                    room.detected_keywords.append(text.upper())

            # 2. Analizar Bloques dentro del polígono
            for block_name, location in block_entities:
                if poly.contains(Point(location)):
                    room.detected_blocks.append(block_name.upper())

            # 3. Determinar Tipo basado en reglas
            room.room_type = self._match_rules(room.detected_keywords, room.detected_blocks)

            rooms.append(room)
            logger.info(f"Habitación #{room.id} clasificada como: {room.room_type.upper()} "
                        f"(Area: {room.area:.2f}m2)")

        return rooms

    def _get_text_entities(self) -> List[tuple]:
        """Retorna lista de (contenido_texto, (x,y))."""
        entities = []
        # Soporta TEXT y MTEXT
        query = f'*[layer=="{self.layer_text}"]'
        for e in self.msp.query(query):
            if e.dxftype() in ['TEXT', 'MTEXT']:
                # insert es el punto de inserción
                content = e.dxf.text if e.dxftype() == 'TEXT' else e.text
                entities.append((content, e.dxf.insert.xyz[:2]))
        return entities

    def _get_block_entities(self) -> List[tuple]:
        """Retorna lista de (nombre_bloque, (x,y))."""
        entities = []
        query = f'INSERT[layer=="{self.layer_furniture}"]'
        for e in self.msp.query(query):
            entities.append((e.dxf.name, e.dxf.insert.xyz[:2]))
        return entities

    def _match_rules(self, found_texts: List[str], found_blocks: List[str]) -> str:
        """
        Compara lo encontrado con las definiciones del JSON.
        Sistema de puntuación simple.
        """
        scores = {rtype: 0 for rtype in self.definitions.keys()}

        for rtype, rules in self.definitions.items():
            # Puntos por Texto
            for keyword in rules.get('keywords', []):
                for found in found_texts:
                    if keyword in found:  # Ej: "COCINA" en "COCINA INTEGRAL"
                        scores[rtype] += 5  # El texto tiene mucho peso

            # Puntos por Bloques
            for trigger in rules.get('block_triggers', []):
                for block in found_blocks:
                    if trigger in block:  # Ej: "INODORO" en "BLOQUE_INODORO_V1"
                        scores[rtype] += 3

        # Encontrar el ganador
        best_match = max(scores, key=scores.get)

        if scores[best_match] > 0:
            return best_match

        # Regla por defecto: Si no es nada especial pero es grande, es Sala/Comedor?
        # Por ahora devolvemos 'bedroom' o 'general' si no hay match.
        return 'general_room'