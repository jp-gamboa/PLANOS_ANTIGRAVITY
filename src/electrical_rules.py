from dataclasses import dataclass
from typing import List, Dict, Tuple
from shapely.geometry import Polygon, Point, LineString
import logging
import math
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class ElectricalPoint:
    x: float
    y: float
    block_name: str
    layer: str
    rotation: float = 0.0
    # NUEVOS CAMPOS PARA CLASIFICACIÓN ESTRICTA
    pt_type: str = 'unknown'  # 'power' o 'lighting'
    room_id: int = 0


class ElectricalDistributor:
    def __init__(self, config: Dict, dxf_msp):
        self.config = config
        self.msp = dxf_msp
        self.spacing = config['spacing_rules']
        self.mapping = config['blocks_mapping']

        # Cargar listas de clasificación
        self.lighting_blocks = set(config.get('block_classification', {}).get('lighting', []))
        self.power_blocks = set(config.get('block_classification', {}).get('power', []))

        self.layer_power = config['project_settings']['layer_names']['output_power']
        self.layer_lighting = config['project_settings']['layer_names']['output_lighting']
        
        # Mapa de ID -> Bloque
        self.lighting_library_map = {item['id']: item['block'] for item in config.get('lighting_library', [])}

    def _determine_type(self, block_name: str) -> str:
        if block_name in self.lighting_blocks:
            return 'lighting'
        if block_name in self.power_blocks:
            return 'power'
        # Fallback por nombre si no está en lista explicita
        if "LUZ" in block_name or "LIGHT" in block_name or "SALIDA" in block_name or "INTERRUPTOR" in block_name:
            return 'lighting'
        return 'power'

    def distribute_points_in_room(self, room) -> List[ElectricalPoint]:
        points = []

        # 1. ILUMINACIÓN (Principal + Sub-zonas)
        # Principal
        if room.num_lights > 0:
            light_points = self._calculate_lighting_grid(room.polygon, room.num_lights, room.lighting_type_id, room.id)
            points.extend(light_points)
            
        # Sub-zonas
        for sub in room.sub_zones:
            sub_points = self._calculate_lighting_grid(sub.polygon, sub.num_lights, sub.lighting_type_id, room.id)
            points.extend(sub_points)

        # 2. TOMACORRIENTES
        outlet_points = self._calculate_wall_outlets(room)
        points.extend(outlet_points)

        return points

    def _create_point(self, x, y, block, layer, rot, room_id) -> ElectricalPoint:
        """Helper para crear puntos consistentemente con tipo."""
        pt_type = self._determine_type(block)
        return ElectricalPoint(x, y, block, layer, rot, pt_type, room_id)

    def _calculate_lighting_grid(self, polygon: Polygon, num_lights: int, type_id: str, room_id: int) -> List[ElectricalPoint]:
        points = []
        n = num_lights
        
        # Obtener bloque desde la librería o usar default
        block_name = self.lighting_library_map.get(type_id, self.mapping['light_center'])

        if n <= 1:
            cx, cy = polygon.centroid.x, polygon.centroid.y
            points.append(self._create_point(cx, cy, block_name, self.layer_lighting, 0, room_id))
            return points

        minx, miny, maxx, maxy = polygon.bounds
        width = maxx - minx
        height = maxy - miny

        best_r, best_c = 1, n
        min_diff = float('inf')

        for r in range(1, int(math.sqrt(n)) + 1):
            if n % r == 0:
                c = n // r
                ratio_1 = (width / c) / (height / r)
                diff_1 = abs(1 - ratio_1)
                ratio_2 = (width / r) / (height / c)
                diff_2 = abs(1 - ratio_2)

                if diff_1 < min_diff:
                    min_diff = diff_1
                    best_r, best_c = r, c
                if diff_2 < min_diff:
                    min_diff = diff_2
                    best_r, best_c = c, r

        rows, cols = best_r, best_c
        x_step = width / cols
        y_step = height / rows

        for r in range(rows):
            for c in range(cols):
                px = minx + (c * x_step) + (x_step / 2)
                py = miny + (r * y_step) + (y_step / 2)
                if polygon.contains(Point(px, py)):
                    points.append(self._create_point(px, py, block_name, self.layer_lighting, 0, room_id))

        return points

    def _calculate_wall_outlets(self, room) -> List[ElectricalPoint]:
        points = []
        raw_coords = room.original_points
        wall_types = room.wall_types

        if not raw_coords or not wall_types: return []

        num_walls = len(wall_types)
        is_kitchen = room.room_type == 'kitchen'
        is_wet = room.room_type in ['kitchen', 'bathroom']
        block_type = self.mapping['outlet_gfci'] if is_wet else self.mapping['outlet_general']
        spacing = self.spacing['kitchen_wall_spacing'] if is_kitchen else self.spacing['general_wall_spacing']
        offset_dist = 0.1

        for i in range(num_walls):
            if wall_types[i] != 'wall': continue

            p1 = raw_coords[i]
            p2 = raw_coords[(i + 1) % num_walls]

            segment = LineString([p1, p2])
            length = segment.length
            if length < 0.6: continue

            dx = p2[0] - p1[0]
            dy = p2[1] - p1[1]
            dist_norm = math.sqrt(dx * dx + dy * dy)
            if dist_norm == 0: continue

            ux, uy = dx / dist_norm, dy / dist_norm
            nx, ny = -uy, ux
            mid_x, mid_y = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2

            if not room.contains_point(mid_x + nx * offset_dist, mid_y + ny * offset_dist):
                nx, ny = -nx, -ny

            start_x = p1[0] + nx * offset_dist
            start_y = p1[1] + ny * offset_dist
            end_x = p2[0] + nx * offset_dist
            end_y = p2[1] + ny * offset_dist

            install_line = LineString([(start_x, start_y), (end_x, end_y)])
            num_outlets = max(1, int(round(length / spacing)))
            t_vals = np.linspace(0.2, 0.8, num_outlets)

            rot = math.degrees(math.atan2(ny, nx))

            for t in t_vals:
                pt = install_line.interpolate(t, normalized=True)
                points.append(self._create_point(pt.x, pt.y, block_type, self.layer_power, rot, room.id))

        return points

    def place_blocks_on_dxf(self, points: List[ElectricalPoint]):
        for p in points:
            try:
                self.msp.add_blockref(p.block_name, (p.x, p.y), dxfattribs={'layer': p.layer, 'rotation': p.rotation})
            except Exception:
                pass