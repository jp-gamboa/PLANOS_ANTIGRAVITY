"""
DXF Service - Manejo de archivos DXF, renderizado SVG y extracción de geometría
"""
import ezdxf
from ezdxf.addons.drawing import RenderContext, Frontend
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
from ezdxf.addons.drawing.properties import LayoutProperties
import io
import uuid
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import json
import matplotlib
matplotlib.use('Agg')  # Backend sin GUI para servidor
import matplotlib.pyplot as plt


class DXFService:
    """Servicio para procesamiento de archivos DXF"""
    
    def __init__(self, input_dir: Path, output_dir: Path, config_path: Path):
        self.input_dir = input_dir
        self.output_dir = output_dir
        self.config_path = config_path
        self.cache_dir = input_dir / ".cache"
        self.cache_dir.mkdir(exist_ok=True)
        
        # Mapa de archivos cargados: file_id -> path
        self.loaded_files: Dict[str, Path] = {}
        
        # Cache de geometría extraída
        self.geometry_cache: Dict[str, dict] = {}
    
    async def upload_and_process(self, file) -> dict:
        """Sube un archivo DXF, lo procesa y retorna info + SVG"""
        # Generar ID único
        file_id = str(uuid.uuid4())[:8]
        
        # Guardar archivo
        file_path = self.input_dir / f"{file_id}_{file.filename}"
        content = await file.read()
        file_path.write_bytes(content)
        
        # Registrar en mapa
        self.loaded_files[file_id] = file_path
        
        # Cargar y procesar
        try:
            doc = ezdxf.readfile(str(file_path))
            msp = doc.modelspace()
            
            # Obtener información del archivo
            bounds = self._get_bounds(msp)
            layer_count = len(doc.layers)
            entity_count = len(list(msp))
            
            # Generar SVG
            svg_content = self._render_to_svg(doc, msp)
            svg_path = self.cache_dir / f"{file_id}.svg"
            svg_path.write_text(svg_content, encoding='utf-8')
            
            # Extraer geometría para snap
            geometry = self._extract_geometry(msp)
            self.geometry_cache[file_id] = geometry
            
            # Guardar geometría en cache
            geom_path = self.cache_dir / f"{file_id}_geometry.json"
            with open(geom_path, 'w', encoding='utf-8') as f:
                json.dump(geometry, f)
            
            return {
                "file_id": file_id,
                "filename": file.filename,
                "bounds": bounds,
                "layers": layer_count,
                "entities": entity_count,
                "svg_url": f"/api/dxf/{file_id}/svg"
            }
            
        except Exception as e:
            # Limpiar archivo si falló
            file_path.unlink(missing_ok=True)
            raise e
    
    def get_svg(self, file_id: str) -> str:
        """Obtiene el SVG cacheado de un archivo"""
        svg_path = self.cache_dir / f"{file_id}.svg"
        if not svg_path.exists():
            raise FileNotFoundError(f"SVG no encontrado para {file_id}")
        return svg_path.read_text(encoding='utf-8')
    
    def get_geometry(self, file_id: str) -> dict:
        """Obtiene la geometría extraída para snap-to-vertex"""
        # Intentar cache en memoria
        if file_id in self.geometry_cache:
            return self.geometry_cache[file_id]
        
        # Intentar cache en disco
        geom_path = self.cache_dir / f"{file_id}_geometry.json"
        if geom_path.exists():
            with open(geom_path, 'r', encoding='utf-8') as f:
                geometry = json.load(f)
                self.geometry_cache[file_id] = geometry
                return geometry
        
        raise FileNotFoundError(f"Geometría no encontrada para {file_id}")
    
    def _get_bounds(self, msp) -> dict:
        """Calcula los bounds del modelspace"""
        min_x, min_y = float('inf'), float('inf')
        max_x, max_y = float('-inf'), float('-inf')
        
        for entity in msp:
            try:
                if hasattr(entity, 'dxf'):
                    if hasattr(entity.dxf, 'start'):
                        pt = entity.dxf.start
                        min_x, min_y = min(min_x, pt.x), min(min_y, pt.y)
                        max_x, max_y = max(max_x, pt.x), max(max_y, pt.y)
                    if hasattr(entity.dxf, 'end'):
                        pt = entity.dxf.end
                        min_x, min_y = min(min_x, pt.x), min(min_y, pt.y)
                        max_x, max_y = max(max_x, pt.x), max(max_y, pt.y)
                    if hasattr(entity.dxf, 'insert'):
                        pt = entity.dxf.insert
                        min_x, min_y = min(min_x, pt.x), min(min_y, pt.y)
                        max_x, max_y = max(max_x, pt.x), max(max_y, pt.y)
                    
                # LWPOLYLINE
                if entity.dxftype() == 'LWPOLYLINE':
                    for pt in entity.get_points(format='xy'):
                        min_x, min_y = min(min_x, pt[0]), min(min_y, pt[1])
                        max_x, max_y = max(max_x, pt[0]), max(max_y, pt[1])
            except:
                continue
        
        # Valores por defecto si no se encontraron entidades
        if min_x == float('inf'):
            return {"min_x": 0, "min_y": 0, "max_x": 100, "max_y": 100}
        
        return {
            "min_x": min_x,
            "min_y": min_y,
            "max_x": max_x,
            "max_y": max_y,
            "width": max_x - min_x,
            "height": max_y - min_y
        }
    
    def _render_to_svg(self, doc, msp) -> str:
        """Renderiza el DXF a SVG usando matplotlib"""
        # Crear figura con tamaño apropiado
        fig = plt.figure(figsize=(16, 12))
        ax = fig.add_axes([0, 0, 1, 1])
        ax.axis('off')
        
        # Configurar renderizado
        ctx = RenderContext(doc)
        layout_properties = LayoutProperties.from_layout(msp)
        layout_properties.set_colors(bg='#FFFFFF')
        
        out = MatplotlibBackend(ax)
        frontend = Frontend(ctx, out)
        frontend.draw_layout(msp, finalize=True, layout_properties=layout_properties)
        
        ax.set_aspect('equal', 'box')
        
        # Guardar a SVG en memoria
        svg_buffer = io.StringIO()
        fig.savefig(svg_buffer, format='svg', bbox_inches='tight', pad_inches=0.1)
        plt.close(fig)
        
        svg_content = svg_buffer.getvalue()
        svg_buffer.close()
        
        return svg_content
    
    def _extract_geometry(self, msp) -> dict:
        """Extrae vértices, líneas y polígonos para snap"""
        vertices = []
        lines = []
        polylines = []
        
        vertex_set = set()  # Para evitar duplicados
        
        for entity in msp:
            try:
                etype = entity.dxftype()
                
                if etype == 'LINE':
                    start = (round(entity.dxf.start.x, 3), round(entity.dxf.start.y, 3))
                    end = (round(entity.dxf.end.x, 3), round(entity.dxf.end.y, 3))
                    
                    lines.append({"start": start, "end": end, "layer": entity.dxf.layer})
                    vertex_set.add(start)
                    vertex_set.add(end)
                    
                elif etype == 'LWPOLYLINE':
                    points = [(round(p[0], 3), round(p[1], 3)) for p in entity.get_points(format='xy')]
                    polylines.append({
                        "points": points,
                        "closed": entity.closed,
                        "layer": entity.dxf.layer
                    })
                    for pt in points:
                        vertex_set.add(pt)
                        
                elif etype == 'CIRCLE':
                    center = (round(entity.dxf.center.x, 3), round(entity.dxf.center.y, 3))
                    vertex_set.add(center)
                    
                elif etype == 'ARC':
                    center = (round(entity.dxf.center.x, 3), round(entity.dxf.center.y, 3))
                    vertex_set.add(center)
                    
            except:
                continue
        
        # Convertir set a lista
        vertices = [{"x": v[0], "y": v[1]} for v in vertex_set]
        
        return {
            "vertices": vertices,
            "lines": lines,
            "polylines": polylines,
            "vertex_count": len(vertices)
        }
