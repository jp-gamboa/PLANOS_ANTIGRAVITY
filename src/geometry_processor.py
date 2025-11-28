import ezdxf
from shapely.geometry import LineString, Polygon, Point
from shapely.ops import polygonize
from typing import List, Tuple
import logging
import numpy as np

logger = logging.getLogger(__name__)


class GeometryProcessor:
    """
    Se encarga de convertir entidades CAD en geometrías computables.
    Estrategia Híbrida:
    1. Busca Polilíneas explícitamente cerradas (Alta confiabilidad).
    2. Busca líneas sueltas e intenta cerrarlas con polygonize (Baja confiabilidad).
    """

    def __init__(self, msp):
        self.msp = msp

    def extract_walls_as_polygons(self, wall_layer: str) -> List[Polygon]:
        final_polygons = []
        lines_for_polygonize = []

        logger.info(f"--- Iniciando escaneo geométrico en capa: '{wall_layer}' ---")

        # Diagnóstico: Ver qué capas existen realmente
        layers_found = set(e.dxf.layer for e in self.msp)
        if wall_layer not in layers_found:
            logger.warning(f"¡ALERTA! La capa '{wall_layer}' NO se encontró en el DXF.")
            logger.warning(f"Capas disponibles: {list(layers_found)}")
            logger.warning("Revise config_reglas.json o el nombre de la capa en su CAD.")
            return []

        # Recorrer entidades
        query = f'*[layer=="{wall_layer}"]'
        entities = self.msp.query(query)
        logger.info(f"Entidades encontradas en '{wall_layer}': {len(entities)}")

        for entity in entities:
            etype = entity.dxftype()

            # ESTRATEGIA 1: Polilíneas Cerradas (Tu recuadro manual caerá aquí)
            if etype == 'LWPOLYLINE':
                # Verificar si está cerrada por propiedad o geometría
                points = entity.get_points(format='xy')
                is_closed = entity.closed or (points[0] == points[-1])

                if is_closed and len(points) >= 3:
                    # Crear polígono directo
                    poly = Polygon(points)
                    if poly.is_valid and poly.area > 0.5:
                        final_polygons.append(poly)
                        continue  # Ya lo procesamos, no lo mandamos a polygonize

                # Si no está cerrada, descomponer en líneas para intentar unirla después
                for i in range(len(points) - 1):
                    p1 = self._round_point(points[i])
                    p2 = self._round_point(points[i + 1])
                    lines_for_polygonize.append(LineString([p1, p2]))

            # ESTRATEGIA 2: Líneas sueltas
            elif etype == 'LINE':
                start = self._round_point(entity.dxf.start.xyz[:2])
                end = self._round_point(entity.dxf.end.xyz[:2])
                lines_for_polygonize.append(LineString([start, end]))

        # Ejecutar polygonize para las líneas sueltas (Muros arquitectónicos)
        if lines_for_polygonize:
            logger.info(f"Intentando unir {len(lines_for_polygonize)} segmentos sueltos...")
            try:
                potential_polys = list(polygonize(lines_for_polygonize))
                for p in potential_polys:
                    if p.is_valid and p.area > 0.5:
                        final_polygons.append(p)
            except Exception as e:
                logger.error(f"Error en algoritmo de poligonización: {e}")

        logger.info(f"TOTAL Habitaciones detectadas: {len(final_polygons)}")
        return final_polygons

    @staticmethod
    def _round_point(point: Tuple[float, float], decimals: int = 3) -> Tuple[float, float]:
        """Redondea coordenadas para asegurar que puntos cercanos se toquen."""
        return (round(point[0], decimals), round(point[1], decimals))

    @staticmethod
    def get_centroid(polygon: Polygon) -> Tuple[float, float]:
        return (polygon.centroid.x, polygon.centroid.y)

    @staticmethod
    def create_filleted_polyline(points: List[Tuple[float, float]], radius: float) -> List[Tuple[float, float, float, float, float]]:
        """
        Convierte una lista de puntos (polilínea recta) en una lista de vértices para LWPolyline
        con esquinas redondeadas (fillet).
        Retorna lista de tuplas: (x, y, start_width, end_width, bulge).
        """
        if len(points) < 3:
            return [(p[0], p[1], 0, 0, 0) for p in points]

        lw_points = []
        
        # Procesar cada segmento
        for i in range(len(points)):
            p_curr = np.array(points[i])
            
            # Primer punto - siempre se agrega
            if i == 0:
                lw_points.append((p_curr[0], p_curr[1], 0, 0, 0))
                continue
                
            # Último punto - siempre se agrega
            if i == len(points) - 1:
                lw_points.append((p_curr[0], p_curr[1], 0, 0, 0))
                continue
            
            # Puntos intermedios - aplicar redondeo
            p_prev = np.array(points[i-1])
            p_next = np.array(points[i+1])
            
            v1 = p_curr - p_prev
            v2 = p_next - p_curr
            len1 = np.linalg.norm(v1)
            len2 = np.linalg.norm(v2)
            
            # Verificar si hay espacio suficiente para el redondeo
            if len1 < 2 * radius or len2 < 2 * radius:
                lw_points.append((p_curr[0], p_curr[1], 0, 0, 0))
                continue
            
            # Calcular direcciones unitarias
            u1 = v1 / len1
            u2 = v2 / len2
            
            # Calcular bulge (cross product para determinar dirección)
            cross_val = u1[0]*u2[1] - u1[1]*u2[0]
            bulge = 0.41421356 if cross_val > 0 else -0.41421356
            
            # Puntos de inicio y fin del arco
            p_start_arc = p_curr - u1 * radius
            p_end_arc = p_curr + u2 * radius
            
            # Agregar punto de inicio del arco con bulge
            lw_points.append((p_start_arc[0], p_start_arc[1], 0, 0, bulge))
            # Agregar punto de fin del arco
            lw_points.append((p_end_arc[0], p_end_arc[1], 0, 0, 0))

        return lw_points

    @staticmethod
    def generate_parabolic_path(start: Tuple[float, float], end: Tuple[float, float], height: float = 0.5) -> List[Tuple[float, float]]:
        """
        Genera puntos de control para un Spline que simula una parábola/cateneria entre dos puntos.
        """
        p1 = np.array(start)
        p2 = np.array(end)
        mid = (p1 + p2) / 2
        
        # Vector dirección
        direction = p2 - p1
        length = np.linalg.norm(direction)
        if length == 0: return [start, end]
        
        # Vector perpendicular (rotar 90 grados)
        perp = np.array([-direction[1], direction[0]]) / length
        
        # Punto de control desplazado
        control_point = mid + perp * height
        
        # Retornamos los 3 puntos para un Spline cuadrático
        return [(float(p1[0]), float(p1[1])), 
                (float(control_point[0]), float(control_point[1])), 
                (float(p2[0]), float(p2[1]))]