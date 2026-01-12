"""
Block Service - Gestión de librería de bloques eléctricos
"""
import ezdxf
from pathlib import Path
from typing import Dict, List, Optional
import json
import uuid


class BlockService:
    """Servicio para gestión de bloques eléctricos personalizados"""
    
    def __init__(self, blocks_dir: Path, config_path: Path):
        self.blocks_dir = blocks_dir
        self.config_path = config_path
        self.metadata_path = blocks_dir / "blocks_metadata.json"
        
        # Cargar o crear metadatos
        self.metadata = self._load_metadata()
    
    def _load_metadata(self) -> dict:
        """Carga metadatos de bloques desde JSON"""
        if self.metadata_path.exists():
            with open(self.metadata_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {"blocks": {}, "libraries": []}
    
    def _save_metadata(self):
        """Guarda metadatos de bloques a JSON"""
        with open(self.metadata_path, 'w', encoding='utf-8') as f:
            json.dump(self.metadata, f, indent=2, ensure_ascii=False)
    
    def list_blocks(self) -> dict:
        """Lista todos los bloques disponibles con sus metadatos"""
        # Combinar bloques de config original con personalizados
        blocks = []
        
        # Cargar desde config_reglas.json
        if self.config_path.exists():
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
                
            # Bloques de iluminación
            for item in config.get('lighting_library', []):
                blocks.append({
                    "id": item['id'],
                    "name": item['name'],
                    "block_name": item['block'],
                    "watts": item.get('watts', 0),
                    "type": "lighting",
                    "source": "config",
                    "custom_name": self.metadata.get('blocks', {}).get(item['id'], {}).get('custom_name'),
                    "custom_watts": self.metadata.get('blocks', {}).get(item['id'], {}).get('custom_watts')
                })
            
            # Bloques de tomacorrientes
            mapping = config.get('blocks_mapping', {})
            for key, block_name in mapping.items():
                if key in ['outlet_general', 'outlet_gfci']:
                    blocks.append({
                        "id": key,
                        "name": key.replace('_', ' ').title(),
                        "block_name": block_name,
                        "watts": 180 if 'general' in key else 180,
                        "type": "power",
                        "source": "config",
                        "custom_name": self.metadata.get('blocks', {}).get(key, {}).get('custom_name'),
                        "custom_watts": self.metadata.get('blocks', {}).get(key, {}).get('custom_watts')
                    })
        
        # Agregar bloques importados/personalizados
        for block_id, block_data in self.metadata.get('blocks', {}).items():
            if block_data.get('source') == 'imported':
                blocks.append({
                    "id": block_id,
                    "name": block_data.get('name', block_id),
                    "block_name": block_data.get('block_name', block_id),
                    "watts": block_data.get('watts', 0),
                    "type": block_data.get('type', 'unknown'),
                    "source": "imported",
                    "custom_name": block_data.get('custom_name'),
                    "custom_watts": block_data.get('custom_watts'),
                    "library_file": block_data.get('library_file')
                })
        
        return {
            "blocks": blocks,
            "libraries": self.metadata.get('libraries', [])
        }
    
    async def import_from_file(self, file) -> dict:
        """Importa bloques desde un archivo DXF"""
        # Guardar archivo
        file_id = str(uuid.uuid4())[:8]
        file_path = self.blocks_dir / f"{file_id}_{file.filename}"
        content = await file.read()
        file_path.write_bytes(content)
        
        try:
            # Leer DXF y extraer bloques
            doc = ezdxf.readfile(str(file_path))
            
            imported_blocks = []
            for block in doc.blocks:
                # Ignorar bloques del sistema
                if block.name.startswith('*'):
                    continue
                
                block_id = f"imported_{file_id}_{block.name}"
                
                # Guardar metadatos del bloque
                if 'blocks' not in self.metadata:
                    self.metadata['blocks'] = {}
                    
                self.metadata['blocks'][block_id] = {
                    "name": block.name,
                    "block_name": block.name,
                    "type": self._guess_block_type(block.name),
                    "watts": self._guess_block_watts(block.name),
                    "source": "imported",
                    "library_file": file.filename
                }
                
                imported_blocks.append({
                    "id": block_id,
                    "name": block.name,
                    "type": self._guess_block_type(block.name)
                })
            
            # Registrar librería
            if 'libraries' not in self.metadata:
                self.metadata['libraries'] = []
                
            self.metadata['libraries'].append({
                "id": file_id,
                "filename": file.filename,
                "path": str(file_path),
                "block_count": len(imported_blocks)
            })
            
            self._save_metadata()
            
            return {
                "library_id": file_id,
                "filename": file.filename,
                "blocks_imported": len(imported_blocks),
                "blocks": imported_blocks
            }
            
        except Exception as e:
            file_path.unlink(missing_ok=True)
            raise e
    
    def update_metadata(self, block_name: str, metadata: dict) -> dict:
        """Actualiza metadatos de un bloque (nombre personalizado, potencia)"""
        if 'blocks' not in self.metadata:
            self.metadata['blocks'] = {}
        
        if block_name not in self.metadata['blocks']:
            self.metadata['blocks'][block_name] = {}
        
        # Actualizar campos permitidos
        if 'custom_name' in metadata:
            self.metadata['blocks'][block_name]['custom_name'] = metadata['custom_name']
        if 'custom_watts' in metadata:
            self.metadata['blocks'][block_name]['custom_watts'] = metadata['custom_watts']
        if 'type' in metadata:
            self.metadata['blocks'][block_name]['type'] = metadata['type']
        
        self._save_metadata()
        
        return {
            "block_name": block_name,
            "metadata": self.metadata['blocks'][block_name]
        }
    
    def _guess_block_type(self, name: str) -> str:
        """Intenta adivinar el tipo de bloque por su nombre"""
        name_upper = name.upper()
        
        lighting_keywords = ['LUZ', 'LIGHT', 'LAMP', 'BALA', 'PANEL', 'LED', 
                           'REFLECTOR', 'INTERRUPTOR', 'SWITCH', 'INT']
        power_keywords = ['TOMA', 'OUTLET', 'ENCHUFE', 'GFCI', 'MONO', 'DOBLE']
        
        for keyword in lighting_keywords:
            if keyword in name_upper:
                return 'lighting'
        
        for keyword in power_keywords:
            if keyword in name_upper:
                return 'power'
        
        return 'unknown'
    
    def _guess_block_watts(self, name: str) -> int:
        """Intenta extraer vatios del nombre del bloque"""
        import re
        
        # Buscar patrones como "10W", "10w", "10 W", "10 vatios"
        patterns = [
            r'(\d+)\s*[wW]',
            r'(\d+)\s*vatios',
            r'(\d+)\s*watts'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, name)
            if match:
                return int(match.group(1))
        
        return 0
