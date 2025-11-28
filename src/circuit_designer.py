import networkx as nx
import math
import numpy as np
from typing import List, Tuple, Dict
from dataclasses import dataclass
from shapely.geometry import Point


@dataclass
class Circuit:
    id: str
    type: str  # 'power' o 'lighting'
    points: List[Tuple[float, float]]
    panel_point: Tuple[float, float]
    color_index: int = 1


class CircuitDesigner:
    def __init__(self, rooms, panel_point, config):
        self.rooms = rooms
        self.rooms_dict = {r.id: r for r in rooms}
        self.panel_point = panel_point
        self.config = config
        self.max_outlets = config['circuit_limits']['max_outlets_per_circuit']

        self.power_objects = []
        self.lighting_objects = []

    def collect_points(self, electrical_points):
        """Clasifica estrictamente usando el atributo pt_type."""
        self.power_objects = []
        self.lighting_objects = []

        for p in electrical_points:
            if p.pt_type == 'lighting':
                self.lighting_objects.append(p)
            elif p.pt_type == 'power':
                self.power_objects.append(p)
            else:
                if "LUZ" in p.block_name:
                    self.lighting_objects.append(p)
                else:
                    self.power_objects.append(p)

    def _group_points_by_room(self, points_objects) -> Dict[int, List[Tuple[float, float]]]:
        grouped = {}
        for p in points_objects:
            rid = p.room_id
            if rid not in grouped:
                grouped[rid] = []
            grouped[rid].append((p.x, p.y))
        return grouped

    def generate_circuits(self) -> List[Circuit]:
        circuits = []

        # Agrupar puntos por ID de habitación
        power_by_room = self._group_points_by_room(self.power_objects)
        lighting_by_room = self._group_points_by_room(self.lighting_objects)

        # Iterar sobre CADA habitación definida para crear circuitos independientes
        for room in self.rooms:
            rid = room.id
            rtype = room.room_type.upper()[:3]  # Ej: COC, SAL, HAB

            # --- 1. CIRCUITOS DE POTENCIA DE LA ZONA ---
            room_power_points = power_by_room.get(rid, [])

            if room_power_points:
                # Si hay puntos, los dividimos en chunks balanceados si exceden el máximo
                chunks = self._balanced_chunks(room_power_points, self.max_outlets)

                for i, chunk in enumerate(chunks):
                    # Nombre ej: C_TOMAS_HAB_1_A
                    suffix = chr(65 + i) if len(chunks) > 1 else ""
                    cid = f"C_TOM_{rtype}_{rid}{suffix}"
                    circuits.append(Circuit(cid, 'power', chunk, self.panel_point, 3))

            # --- 2. CIRCUITOS DE ILUMINACIÓN DE LA ZONA ---
            room_light_points = lighting_by_room.get(rid, [])

            # Añadir el interruptor de ESTA habitación (si existe)
            if room.switch_point:
                room_light_points.append(room.switch_point)

            if room_light_points:
                # Iluminación suele caber en uno, pero balanceamos por si acaso (max 12)
                l_chunks = self._balanced_chunks(room_light_points, 12)

                for i, chunk in enumerate(l_chunks):
                    suffix = chr(65 + i) if len(l_chunks) > 1 else ""
                    cid = f"C_LUZ_{rtype}_{rid}{suffix}"
                    circuits.append(Circuit(cid, 'lighting', chunk, self.panel_point, 2))

        return circuits

    def _balanced_chunks(self, points: List[Tuple[float, float]], max_size: int) -> List[List[Tuple[float, float]]]:
        """
        Divide una lista de puntos en grupos lo más equitativos posible.
        Ej: 12 puntos con max 10 -> [6, 6] en lugar de [10, 2].
        """
        total = len(points)
        if total == 0: return []

        # Calcular número mínimo de circuitos necesarios
        num_circuits = math.ceil(total / max_size)

        # Calcular tamaño objetivo por circuito (redondeando hacia arriba)
        # Usamos array_split de numpy para repartir el remanente equitativamente
        if num_circuits == 0: return []

        # Dividir la lista
        # Nota: np.array_split funciona bien con listas normales
        chunks_arrays = np.array_split(points, num_circuits)

        # Convertir de numpy array a lista de tuplas python estándar
        return [chunk.tolist() for chunk in chunks_arrays if len(chunk) > 0]

    def get_ordered_points(self, circuit: Circuit) -> List[Tuple[float, float]]:
        """
        Ordena los puntos del circuito usando Nearest Neighbor partiendo del tablero.
        """
        if not circuit.points: return []

        unvisited = circuit.points[:]
        current_node = circuit.panel_point
        ordered = [current_node]

        while unvisited:
            nearest_idx = -1
            min_dist = float('inf')

            for i, pt in enumerate(unvisited):
                dist = abs(pt[0] - current_node[0]) + abs(pt[1] - current_node[1])
                if dist < min_dist:
                    min_dist = dist
                    nearest_idx = i

            next_node = unvisited.pop(nearest_idx)
            ordered.append(next_node)
            current_node = next_node

        return ordered

    def route_circuit(self, circuit: Circuit) -> List[List[Tuple[float, float]]]:
        """
        Genera una ruta LINEAL (Daisy Chain) con geometría en L.
        Retorna lista de polilíneas (cada una es una lista de puntos).
        """
        ordered = self.get_ordered_points(circuit)
        polylines = []

        for i in range(len(ordered) - 1):
            p_start = ordered[i]
            p_end = ordered[i+1]
            
            # Geometría en L
            corner = (p_end[0], p_start[1])
            
            # Si es una línea recta, solo 2 puntos
            if p_start == corner or p_end == corner:
                polylines.append([p_start, p_end])
            else:
                polylines.append([p_start, corner, p_end])

        return polylines