"""
Project Service - Gestión de proyectos y generación de planos
"""
from pathlib import Path
from typing import Dict, List, Optional
import json
import uuid
from datetime import datetime
import sys

# Agregar ruta para importar módulos existentes
sys.path.append(str(Path(__file__).parent.parent.parent))

from electrical_rules import ElectricalDistributor, ElectricalPoint
from circuit_designer import CircuitDesigner, Circuit
from room_classifier import Room, SubZone
from shapely.geometry import Polygon


class ProjectService:
    """Servicio para gestión de proyectos de diseño eléctrico"""
    
    def __init__(self, projects_dir: Path):
        self.projects_dir = projects_dir
        self.projects_dir.mkdir(exist_ok=True)
    
    def list_projects(self) -> dict:
        """Lista todos los proyectos guardados"""
        projects = []
        for f in self.projects_dir.glob("*.json"):
            try:
                with open(f, 'r', encoding='utf-8') as file:
                    data = json.load(file)
                    projects.append({
                        "id": f.stem,
                        "name": data.get('name', 'Sin nombre'),
                        "created_at": data.get('created_at'),
                        "updated_at": data.get('updated_at'),
                        "rooms_count": len(data.get('rooms', []))
                    })
            except:
                continue
        
        return {"projects": projects}
    
    def create(self, project_data: dict) -> dict:
        """Crea un nuevo proyecto"""
        project_id = str(uuid.uuid4())[:8]
        now = datetime.now().isoformat()
        
        project = {
            "id": project_id,
            "name": project_data.get('name', f'Proyecto {project_id}'),
            "created_at": now,
            "updated_at": now,
            "dxf_file_id": project_data.get('dxf_file_id'),
            "dxf_filename": project_data.get('dxf_filename'),
            "panel_point": project_data.get('panel_point'),
            "rooms": [],
            "config": project_data.get('config', {})
        }
        
        self._save_project(project_id, project)
        return project
    
    def get(self, project_id: str) -> dict:
        """Obtiene un proyecto por ID"""
        project_path = self.projects_dir / f"{project_id}.json"
        if not project_path.exists():
            raise FileNotFoundError(f"Proyecto {project_id} no encontrado")
        
        with open(project_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def update(self, project_id: str, project_data: dict) -> dict:
        """Actualiza un proyecto existente"""
        project = self.get(project_id)
        
        # Actualizar campos permitidos
        updatable = ['name', 'panel_point', 'config', 'dxf_file_id', 'dxf_filename']
        for field in updatable:
            if field in project_data:
                project[field] = project_data[field]
        
        project['updated_at'] = datetime.now().isoformat()
        self._save_project(project_id, project)
        return project
    
    def delete(self, project_id: str):
        """Elimina un proyecto"""
        project_path = self.projects_dir / f"{project_id}.json"
        if not project_path.exists():
            raise FileNotFoundError(f"Proyecto {project_id} no encontrado")
        project_path.unlink()
    
    def add_room(self, project_id: str, room_data: dict) -> dict:
        """Añade una habitación/zona al proyecto"""
        project = self.get(project_id)
        
        room_id = str(uuid.uuid4())[:8]
        room = {
            "id": room_id,
            "name": room_data.get('name', f'Zona {len(project["rooms"]) + 1}'),
            "room_type": room_data.get('room_type', 'general'),
            "polygon": room_data.get('polygon', []),  # Lista de [x, y]
            "wall_types": room_data.get('wall_types', []),
            "num_lights": room_data.get('num_lights', 1),
            "lighting_type_id": room_data.get('lighting_type_id', 'bala_10w'),
            "switch_point": room_data.get('switch_point'),
            "sub_zones": room_data.get('sub_zones', []),
            "outlets": room_data.get('outlets', []),  # Para colocación manual
            "lights": room_data.get('lights', [])  # Para colocación manual
        }
        
        project['rooms'].append(room)
        project['updated_at'] = datetime.now().isoformat()
        self._save_project(project_id, project)
        
        return room
    
    def update_room(self, project_id: str, room_id: str, room_data: dict) -> dict:
        """Actualiza una habitación existente"""
        project = self.get(project_id)
        
        for i, room in enumerate(project['rooms']):
            if room['id'] == room_id:
                # Actualizar campos
                for key, value in room_data.items():
                    if key != 'id':  # No permitir cambiar ID
                        project['rooms'][i][key] = value
                
                project['updated_at'] = datetime.now().isoformat()
                self._save_project(project_id, project)
                return project['rooms'][i]
        
        raise FileNotFoundError(f"Zona {room_id} no encontrada")
    
    def delete_room(self, project_id: str, room_id: str):
        """Elimina una habitación del proyecto"""
        project = self.get(project_id)
        
        original_count = len(project['rooms'])
        project['rooms'] = [r for r in project['rooms'] if r['id'] != room_id]
        
        if len(project['rooms']) == original_count:
            raise FileNotFoundError(f"Zona {room_id} no encontrada")
        
        project['updated_at'] = datetime.now().isoformat()
        self._save_project(project_id, project)
    
    def generate_preview(self, project_id: str) -> dict:
        """Genera preview del proyecto con elementos eléctricos"""
        project = self.get(project_id)
        
        # Cargar configuración
        config = self._load_config()
        
        # Convertir rooms JSON a objetos Room
        rooms = self._json_to_rooms(project['rooms'])
        
        # Generar distribución eléctrica (sin DXF real, solo cálculos)
        distributor_mock = MockElectricalDistributor(config)
        
        all_points = []
        for room in rooms:
            pts = distributor_mock.distribute_points_in_room(room)
            all_points.extend(pts)
        
        # Generar circuitos
        if project.get('panel_point'):
            panel = tuple(project['panel_point'])
            designer = CircuitDesigner(rooms, panel, config)
            designer.collect_points(all_points)
            circuits = designer.generate_circuits()
        else:
            circuits = []
        
        # Preparar respuesta con datos para visualización
        preview_data = {
            "rooms": [],
            "outlets": [],
            "lights": [],
            "switches": [],
            "circuits": [],
            "panel_point": project.get('panel_point')
        }
        
        # Procesar habitaciones
        for room in rooms:
            preview_data["rooms"].append({
                "id": room.id,
                "name": getattr(room, 'name', f'Zona {room.id}'),
                "type": room.room_type,
                "polygon": list(room.polygon.exterior.coords),
                "centroid": [room.centroid.x, room.centroid.y]
            })
            
            if room.switch_point:
                preview_data["switches"].append({
                    "room_id": room.id,
                    "x": room.switch_point[0],
                    "y": room.switch_point[1]
                })
        
        # Procesar puntos eléctricos
        for pt in all_points:
            point_data = {
                "x": pt.x,
                "y": pt.y,
                "block_name": pt.block_name,
                "room_id": pt.room_id,
                "rotation": pt.rotation
            }
            
            if pt.pt_type == 'power':
                preview_data["outlets"].append(point_data)
            else:
                preview_data["lights"].append(point_data)
        
        # Procesar circuitos
        for circ in circuits:
            preview_data["circuits"].append({
                "id": circ.id,
                "type": circ.type,
                "points": circ.points,
                "color": circ.color_index
            })
        
        return preview_data
    
    def generate_output(self, project_id: str) -> dict:
        """Genera los archivos de salida (DXF y JSON de circuitos)"""
        project = self.get(project_id)
        config = self._load_config()
        
        # Convertir rooms JSON a objetos Room
        rooms = self._json_to_rooms(project['rooms'])
        
        # Generar distribución eléctrica
        distributor_mock = MockElectricalDistributor(config)
        
        all_points = []
        for room in rooms:
            pts = distributor_mock.distribute_points_in_room(room)
            all_points.extend(pts)
        
        # Generar circuitos
        panel = tuple(project.get('panel_point', [0, 0]))
        designer = CircuitDesigner(rooms, panel, config)
        designer.collect_points(all_points)
        circuits = designer.generate_circuits()
        
        # Generar JSON de circuitos con información completa
        circuits_output = self._generate_circuits_json(rooms, circuits, all_points, config)
        
        # Guardar JSON de circuitos
        output_dir = self.projects_dir.parent / "output"
        output_dir.mkdir(exist_ok=True)
        
        circuits_path = output_dir / f"{project_id}_circuits.json"
        with open(circuits_path, 'w', encoding='utf-8') as f:
            json.dump(circuits_output, f, indent=2, ensure_ascii=False)
        
        return {
            "project_id": project_id,
            "circuits_json": str(circuits_path),
            "circuits_summary": {
                "power_circuits": len([c for c in circuits if c.type == 'power']),
                "lighting_circuits": len([c for c in circuits if c.type == 'lighting']),
                "total_outlets": len([p for p in all_points if p.pt_type == 'power']),
                "total_lights": len([p for p in all_points if p.pt_type == 'lighting'])
            }
        }
    
    def get_output_file(self, project_id: str, file_type: str) -> Path:
        """Obtiene la ruta de un archivo de salida"""
        output_dir = self.projects_dir.parent / "output"
        
        if file_type == 'circuits_json':
            path = output_dir / f"{project_id}_circuits.json"
        elif file_type == 'power':
            path = output_dir / f"{project_id}_potencia.dxf"
        elif file_type == 'lighting':
            path = output_dir / f"{project_id}_iluminacion.dxf"
        else:
            raise ValueError(f"Tipo de archivo desconocido: {file_type}")
        
        if not path.exists():
            raise FileNotFoundError(f"Archivo no encontrado: {path}")
        
        return path
    
    def _save_project(self, project_id: str, project: dict):
        """Guarda proyecto a archivo JSON"""
        project_path = self.projects_dir / f"{project_id}.json"
        with open(project_path, 'w', encoding='utf-8') as f:
            json.dump(project, f, indent=2, ensure_ascii=False)
    
    def _load_config(self) -> dict:
        """Carga configuración desde config_reglas.json"""
        config_path = self.projects_dir.parent / "config_reglas.json"
        if config_path.exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    
    def _json_to_rooms(self, rooms_data: list) -> list:
        """Convierte datos JSON de habitaciones a objetos Room"""
        rooms = []
        for i, room_data in enumerate(rooms_data):
            polygon_points = room_data.get('polygon', [])
            if len(polygon_points) < 3:
                continue
            
            polygon = Polygon(polygon_points)
            
            room = Room(
                id=i + 1,
                polygon=polygon,
                room_type=room_data.get('room_type', 'general'),
                wall_types=room_data.get('wall_types', ['wall'] * len(polygon_points)),
                original_points=polygon_points,
                num_lights=room_data.get('num_lights', 1),
                lighting_type_id=room_data.get('lighting_type_id', 'bala_10w'),
                switch_point=tuple(room_data['switch_point']) if room_data.get('switch_point') else None
            )
            
            # Procesar sub-zonas
            for sub_data in room_data.get('sub_zones', []):
                if len(sub_data.get('polygon', [])) >= 3:
                    sub = SubZone(
                        polygon=Polygon(sub_data['polygon']),
                        lighting_type_id=sub_data.get('lighting_type_id', 'bala_10w'),
                        num_lights=sub_data.get('num_lights', 1)
                    )
                    room.sub_zones.append(sub)
            
            # Atributo adicional para nombre
            room.name = room_data.get('name', f'Zona {i + 1}')
            
            rooms.append(room)
        
        return rooms
    
    def _generate_circuits_json(self, rooms: list, circuits: list, 
                                 all_points: list, config: dict) -> dict:
        """Genera JSON completo con información de circuitos"""
        
        # Obtener potencias de configuración
        outlet_watts = config.get('circuit_limits', {}).get('default_outlet_watts', 180)
        
        # Potencia especial para cocinas
        kitchen_circuit_watts = 1500
        
        output = {
            "generated_at": datetime.now().isoformat(),
            "summary": {
                "total_rooms": len(rooms),
                "total_circuits": len(circuits),
                "power_circuits": 0,
                "lighting_circuits": 0,
                "total_watts": 0
            },
            "rooms": [],
            "circuits": {
                "power": [],
                "lighting": []
            }
        }
        
        # Procesar habitaciones
        for room in rooms:
            room_outlets = [p for p in all_points if p.room_id == room.id and p.pt_type == 'power']
            room_lights = [p for p in all_points if p.room_id == room.id and p.pt_type == 'lighting']
            
            # Calcular potencia según tipo de habitación
            if room.room_type == 'kitchen':
                room_power_watts = kitchen_circuit_watts
            else:
                room_power_watts = len(room_outlets) * outlet_watts
            
            # Potencia de iluminación
            light_watts = 0
            lighting_lib = {item['id']: item.get('watts', 10) for item in config.get('lighting_library', [])}
            light_watts_per = lighting_lib.get(room.lighting_type_id, 10)
            light_watts = len(room_lights) * light_watts_per
            
            output["rooms"].append({
                "id": room.id,
                "name": getattr(room, 'name', f'Zona {room.id}'),
                "type": room.room_type,
                "area_m2": round(room.polygon.area, 2),
                "outlets_count": len(room_outlets),
                "lights_count": len(room_lights),
                "power_watts": room_power_watts,
                "lighting_watts": light_watts,
                "total_watts": room_power_watts + light_watts
            })
        
        # Procesar circuitos
        for circ in circuits:
            circuit_data = {
                "id": circ.id,
                "points_count": len(circ.points),
                "points": circ.points
            }
            
            if circ.type == 'power':
                # Determinar si es cocina
                is_kitchen = 'COC' in circ.id.upper()
                watts = kitchen_circuit_watts if is_kitchen else len(circ.points) * outlet_watts
                
                circuit_data.update({
                    "outlets": len(circ.points),
                    "watts": watts,
                    "is_dedicated": is_kitchen,
                    "notes": "Circuito dedicado cocina 1500W" if is_kitchen else None
                })
                
                output["circuits"]["power"].append(circuit_data)
                output["summary"]["power_circuits"] += 1
                output["summary"]["total_watts"] += watts
                
            else:  # lighting
                # Calcular potencia de iluminación
                light_watts_per = lighting_lib.get('bala_10w', 10)  # Default
                watts = len(circ.points) * light_watts_per
                
                circuit_data.update({
                    "fixtures": len(circ.points),
                    "watts_per_fixture": light_watts_per,
                    "total_watts": watts
                })
                
                output["circuits"]["lighting"].append(circuit_data)
                output["summary"]["lighting_circuits"] += 1
                output["summary"]["total_watts"] += watts
        
        return output


class MockElectricalDistributor:
    """Versión simplificada del distribuidor para usar sin DXF"""
    
    def __init__(self, config: dict):
        self.config = config
        self.spacing = config.get('spacing_rules', {'general_wall_spacing': 2.0, 'kitchen_wall_spacing': 1.0})
        self.mapping = config.get('blocks_mapping', {'outlet_general': 'TO-MONO', 'outlet_gfci': 'Toma GFCI', 'light_center': 'bala 10w'})
        
        self.lighting_blocks = set(config.get('block_classification', {}).get('lighting', []))
        self.power_blocks = set(config.get('block_classification', {}).get('power', []))
        
        self.layer_power = config.get('project_settings', {}).get('layer_names', {}).get('output_power', 'E-RED-POTENCIA')
        self.layer_lighting = config.get('project_settings', {}).get('layer_names', {}).get('output_lighting', 'E-RED-ILUMINACION')
        
        self.lighting_library_map = {item['id']: item['block'] for item in config.get('lighting_library', [])}
    
    def distribute_points_in_room(self, room) -> list:
        """Distribuye puntos eléctricos en una habitación"""
        from electrical_rules import ElectricalPoint
        import math
        from shapely.geometry import Point, LineString
        import numpy as np
        
        points = []
        
        # 1. ILUMINACIÓN
        if room.num_lights > 0:
            light_points = self._calculate_lighting_grid(room.polygon, room.num_lights, room.lighting_type_id, room.id)
            points.extend(light_points)
        
        for sub in room.sub_zones:
            sub_points = self._calculate_lighting_grid(sub.polygon, sub.num_lights, sub.lighting_type_id, room.id)
            points.extend(sub_points)
        
        # 2. TOMACORRIENTES
        outlet_points = self._calculate_wall_outlets(room)
        points.extend(outlet_points)
        
        return points
    
    def _calculate_lighting_grid(self, polygon, num_lights: int, type_id: str, room_id: int) -> list:
        from electrical_rules import ElectricalPoint
        from shapely.geometry import Point
        import math
        
        points = []
        n = num_lights
        block_name = self.lighting_library_map.get(type_id, self.mapping.get('light_center', 'bala 10w'))
        
        if n <= 1:
            cx, cy = polygon.centroid.x, polygon.centroid.y
            points.append(ElectricalPoint(cx, cy, block_name, self.layer_lighting, 0, 'lighting', room_id))
            return points
        
        minx, miny, maxx, maxy = polygon.bounds
        width = maxx - minx
        height = maxy - miny
        
        best_r, best_c = 1, n
        min_diff = float('inf')
        
        for r in range(1, int(math.sqrt(n)) + 1):
            if n % r == 0:
                c = n // r
                ratio_1 = (width / c) / (height / r) if height > 0 and r > 0 else 1
                diff_1 = abs(1 - ratio_1)
                
                if diff_1 < min_diff:
                    min_diff = diff_1
                    best_r, best_c = r, c
        
        rows, cols = best_r, best_c
        x_step = width / cols if cols > 0 else width
        y_step = height / rows if rows > 0 else height
        
        for r in range(rows):
            for c in range(cols):
                px = minx + (c * x_step) + (x_step / 2)
                py = miny + (r * y_step) + (y_step / 2)
                if polygon.contains(Point(px, py)):
                    points.append(ElectricalPoint(px, py, block_name, self.layer_lighting, 0, 'lighting', room_id))
        
        return points
    
    def _calculate_wall_outlets(self, room) -> list:
        from electrical_rules import ElectricalPoint
        from shapely.geometry import LineString, Point
        import math
        import numpy as np
        
        points = []
        raw_coords = room.original_points
        wall_types = room.wall_types
        
        if not raw_coords or not wall_types:
            return []
        
        num_walls = len(wall_types)
        is_kitchen = room.room_type == 'kitchen'
        is_wet = room.room_type in ['kitchen', 'bathroom']
        block_type = self.mapping.get('outlet_gfci', 'Toma GFCI') if is_wet else self.mapping.get('outlet_general', 'TO-MONO')
        spacing = self.spacing.get('kitchen_wall_spacing', 1.0) if is_kitchen else self.spacing.get('general_wall_spacing', 2.0)
        offset_dist = 0.1
        
        for i in range(num_walls):
            if wall_types[i] != 'wall':
                continue
            
            p1 = raw_coords[i]
            p2 = raw_coords[(i + 1) % num_walls]
            
            segment = LineString([p1, p2])
            length = segment.length
            if length < 0.6:
                continue
            
            dx = p2[0] - p1[0]
            dy = p2[1] - p1[1]
            dist_norm = math.sqrt(dx * dx + dy * dy)
            if dist_norm == 0:
                continue
            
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
                points.append(ElectricalPoint(pt.x, pt.y, block_type, self.layer_power, rot, 'power', room.id))
        
        return points
