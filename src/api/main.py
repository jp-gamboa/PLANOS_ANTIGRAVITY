"""
PLANOS_ANTIGRAVITY - API REST con FastAPI
Servidor para generación automática de planos eléctricos
"""
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
import uvicorn
import json
import uuid
from datetime import datetime

# Importar servicios
from services.dxf_service import DXFService
from services.block_service import BlockService
from services.project_service import ProjectService

# Configuración de rutas
BASE_DIR = Path(__file__).parent.parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output" 
BLOCKS_DIR = BASE_DIR / "blocks"
PROJECTS_DIR = BASE_DIR / "projects"
CONFIG_PATH = BASE_DIR / "config_reglas.json"

# Crear directorios si no existen
for d in [INPUT_DIR, OUTPUT_DIR, BLOCKS_DIR, PROJECTS_DIR]:
    d.mkdir(exist_ok=True)

# Inicializar FastAPI
app = FastAPI(
    title="PLANOS_ANTIGRAVITY API",
    description="API para generación automática de planos eléctricos",
    version="2.0.0"
)

# Configurar CORS para desarrollo local
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Montar archivos estáticos del frontend
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

# Inicializar servicios
dxf_service = DXFService(INPUT_DIR, OUTPUT_DIR, CONFIG_PATH)
block_service = BlockService(BLOCKS_DIR, CONFIG_PATH)
project_service = ProjectService(PROJECTS_DIR)


# ==================== ENDPOINTS PRINCIPALES ====================

@app.get("/", response_class=HTMLResponse)
async def root():
    """Servir la página principal"""
    index_path = FRONTEND_DIR / "index.html"
    if index_path.exists():
        return HTMLResponse(content=index_path.read_text(encoding='utf-8'))
    return HTMLResponse(content="<h1>PLANOS_ANTIGRAVITY - Frontend no encontrado</h1>")


@app.get("/api/health")
async def health_check():
    """Verificar estado del servidor"""
    return {"status": "ok", "version": "2.0.0", "timestamp": datetime.now().isoformat()}


# ==================== DXF ENDPOINTS ====================

@app.post("/api/dxf/upload")
async def upload_dxf(file: UploadFile = File(...)):
    """Subir archivo DXF y obtener su renderizado como SVG"""
    if not file.filename.lower().endswith(('.dxf', '.dwg')):
        raise HTTPException(status_code=400, detail="Solo se permiten archivos DXF o DWG")
    
    try:
        result = await dxf_service.upload_and_process(file)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/dxf/{file_id}/svg")
async def get_dxf_svg(file_id: str):
    """Obtener SVG renderizado de un archivo DXF"""
    try:
        svg_content = dxf_service.get_svg(file_id)
        return HTMLResponse(content=svg_content, media_type="image/svg+xml")
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Archivo no encontrado")


@app.get("/api/dxf/{file_id}/geometry")
async def get_dxf_geometry(file_id: str):
    """Obtener geometría extraída del DXF (vértices, muros) para snap"""
    try:
        geometry = dxf_service.get_geometry(file_id)
        return geometry
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Archivo no encontrado")


# ==================== BLOCKS ENDPOINTS ====================

@app.get("/api/blocks")
async def list_blocks():
    """Listar todos los bloques disponibles en la librería"""
    return block_service.list_blocks()


@app.post("/api/blocks/upload")
async def upload_block_library(file: UploadFile = File(...)):
    """Subir archivo DXF con bloques para añadir a la librería"""
    if not file.filename.lower().endswith('.dxf'):
        raise HTTPException(status_code=400, detail="Solo se permiten archivos DXF")
    
    try:
        result = await block_service.import_from_file(file)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.put("/api/blocks/{block_name}")
async def update_block_metadata(block_name: str, metadata: dict):
    """Actualizar metadatos de un bloque (nombre personalizado, potencia)"""
    try:
        result = block_service.update_metadata(block_name, metadata)
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ==================== PROJECT ENDPOINTS ====================

@app.get("/api/projects")
async def list_projects():
    """Listar todos los proyectos guardados"""
    return project_service.list_projects()


@app.post("/api/projects")
async def create_project(project_data: dict):
    """Crear nuevo proyecto"""
    try:
        result = project_service.create(project_data)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/projects/{project_id}")
async def get_project(project_id: str):
    """Obtener proyecto por ID"""
    try:
        project = project_service.get(project_id)
        return project
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")


@app.put("/api/projects/{project_id}")
async def update_project(project_id: str, project_data: dict):
    """Actualizar proyecto existente"""
    try:
        result = project_service.update(project_id, project_data)
        return result
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")


@app.delete("/api/projects/{project_id}")
async def delete_project(project_id: str):
    """Eliminar proyecto"""
    try:
        project_service.delete(project_id)
        return {"status": "deleted", "id": project_id}
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")


# ==================== ROOM/ZONE ENDPOINTS ====================

@app.post("/api/projects/{project_id}/rooms")
async def add_room(project_id: str, room_data: dict):
    """Añadir zona/habitación al proyecto"""
    try:
        result = project_service.add_room(project_id, room_data)
        return result
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")


@app.put("/api/projects/{project_id}/rooms/{room_id}")
async def update_room(project_id: str, room_id: str, room_data: dict):
    """Actualizar zona/habitación existente"""
    try:
        result = project_service.update_room(project_id, room_id, room_data)
        return result
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Zona no encontrada")


@app.delete("/api/projects/{project_id}/rooms/{room_id}")
async def delete_room(project_id: str, room_id: str):
    """Eliminar zona/habitación"""
    try:
        project_service.delete_room(project_id, room_id)
        return {"status": "deleted", "room_id": room_id}
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Zona no encontrada")


# ==================== GENERATION ENDPOINTS ====================

@app.post("/api/projects/{project_id}/preview")
async def generate_preview(project_id: str):
    """Generar preview del proyecto (SVG con elementos eléctricos)"""
    try:
        preview = project_service.generate_preview(project_id)
        return preview
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")


@app.post("/api/projects/{project_id}/generate")
async def generate_output(project_id: str):
    """Generar planos DXF y JSON de circuitos"""
    try:
        result = project_service.generate_output(project_id)
        return result
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")


@app.get("/api/projects/{project_id}/download/{file_type}")
async def download_output(project_id: str, file_type: str):
    """Descargar archivo generado (power, lighting, circuits_json)"""
    try:
        file_path = project_service.get_output_file(project_id, file_type)
        return FileResponse(file_path)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Archivo no encontrado")


# ==================== CONFIGURATION ENDPOINTS ====================

@app.get("/api/config")
async def get_config():
    """Obtener configuración actual"""
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


@app.put("/api/config")
async def update_config(config_data: dict):
    """Actualizar configuración"""
    try:
        with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
            json.dump(config_data, f, indent=2, ensure_ascii=False)
        return {"status": "updated"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== MAIN ====================

if __name__ == "__main__":
    print("\n" + "="*60)
    print("  PLANOS_ANTIGRAVITY - API Server")
    print("  http://localhost:8000")
    print("="*60 + "\n")
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
