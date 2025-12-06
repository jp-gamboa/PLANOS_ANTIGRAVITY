import logging
import sys
from pathlib import Path
import ezdxf

sys.path.append(str(Path(__file__).parent))

from config_loader import ConfigLoader
from dxf_handler import DXFManager
from interactive_editor import InteractiveRoomEditor
from electrical_rules import ElectricalDistributor, ElectricalPoint
from circuit_designer import CircuitDesigner

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')
logger = logging.getLogger("AutoElectroDesign")


def main():
    BASE_DIR = Path(__file__).parent.parent
    CONFIG_PATH = BASE_DIR / "config_reglas.json"
    INPUT_DXF = BASE_DIR / "input" / "arquitectura_limpia.dxf"
    LIB_DXF = BASE_DIR / "input" / "libreria_bloques.dxf"

    POWER_OUTPUT_DXF = BASE_DIR / "output" / "plano_potencia.dxf"
    LIGHTING_OUTPUT_DXF = BASE_DIR / "output" / "plano_iluminacion.dxf"

    try:
        config = ConfigLoader(str(CONFIG_PATH))
    except Exception:
        logger.error("Error cargando configuración. Terminando.")
        return

    # 0. CARGA INICIAL
    dxf_manager_interactive = DXFManager(str(INPUT_DXF), str(LIB_DXF))
    try:
        dxf_manager_interactive.load_model()
        mapping = config.config['blocks_mapping']
        all_blocks = list(mapping.values()) + ["TABLERO GENERAL"]
        dxf_manager_interactive.import_blocks_from_library(all_blocks)
        dxf_manager_interactive.create_layer_if_missing('E-RED-POTENCIA', 1)
        dxf_manager_interactive.create_layer_if_missing('E-RED-ILUMINACION', 2)
        dxf_manager_interactive.create_layer_if_missing('E-TUBERIA', 4)
    except Exception as e:
        logger.error(f"Error inicializando DXF: {e}.")
        return

    # 1. INTERACCIÓN
    logger.info("Iniciando Editor Gráfico...")
    editor = InteractiveRoomEditor(dxf_manager_interactive, config.config)
    processed_rooms, panel_point = editor.show()

    if not processed_rooms or not panel_point:
        logger.warning("Faltan datos. Finalizando.")
        return

    # 2. GENERACIÓN DE PUNTOS (Ya vienen clasificados)
    distributor = ElectricalDistributor(config.config, dxf_manager_interactive.msp)
import logging
import sys
from pathlib import Path
import ezdxf

sys.path.append(str(Path(__file__).parent))

from config_loader import ConfigLoader
from dxf_handler import DXFManager
from interactive_editor import InteractiveRoomEditor
from electrical_rules import ElectricalDistributor, ElectricalPoint
from circuit_designer import CircuitDesigner
from geometry_processor import GeometryProcessor

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')
logger = logging.getLogger("AutoElectroDesign")


def main():
    BASE_DIR = Path(__file__).parent.parent
    CONFIG_PATH = BASE_DIR / "config_reglas.json"
    INPUT_DXF = BASE_DIR / "input" / "arquitectura_limpia.dxf"
    LIB_DXF = BASE_DIR / "input" / "libreria_bloques.dxf"

    POWER_OUTPUT_DXF = BASE_DIR / "output" / "plano_potencia.dxf"
    LIGHTING_OUTPUT_DXF = BASE_DIR / "output" / "plano_iluminacion.dxf"

    try:
        config = ConfigLoader(str(CONFIG_PATH))
    except Exception:
        logger.error("Error cargando configuración. Terminando.")
        return

    # 0. CARGA INICIAL
    dxf_manager_interactive = DXFManager(str(INPUT_DXF), str(LIB_DXF))
    try:
        dxf_manager_interactive.load_model()
        mapping = config.config['blocks_mapping']
        all_blocks = list(mapping.values()) + ["TABLERO GENERAL"]
        dxf_manager_interactive.import_blocks_from_library(all_blocks)
        dxf_manager_interactive.create_layer_if_missing('E-RED-POTENCIA', 1)
        dxf_manager_interactive.create_layer_if_missing('E-RED-ILUMINACION', 2)
        dxf_manager_interactive.create_layer_if_missing('E-TUBERIA', 4)
    except Exception as e:
        logger.error(f"Error inicializando DXF: {e}.")
        return

    # 1. INTERACCIÓN
    logger.info("Iniciando Editor Gráfico...")
    editor = InteractiveRoomEditor(dxf_manager_interactive, config.config)
    processed_rooms, panel_point, selected_dxf_path = editor.show()

    if not processed_rooms or not panel_point:
        logger.warning("Faltan datos. Finalizando.")
        return

    # Actualizar INPUT_DXF con el archivo que realmente usó el usuario
    INPUT_DXF = Path(selected_dxf_path)
    logger.info(f"Usando plano base: {INPUT_DXF}")

    # 2. GENERACIÓN DE PUNTOS (Ya vienen clasificados)
    # Re-inicializar el manager con el plano seleccionado para asegurar consistencia
    dxf_manager_interactive = DXFManager(str(INPUT_DXF), str(LIB_DXF))
    dxf_manager_interactive.load_model()
    
    # Asegurar que los bloques estén presentes
    mapping = config.config['blocks_mapping']
    all_blocks = list(mapping.values()) + ["TABLERO GENERAL"]
    dxf_manager_interactive.import_blocks_from_library(all_blocks)
    
    distributor = ElectricalDistributor(config.config, dxf_manager_interactive.msp)
    all_elec_points = []

    for room in processed_rooms:
        pts = distributor.distribute_points_in_room(room)
        all_elec_points.extend(pts)

    # 3. DISEÑO DE CIRCUITOS (Usa .pt_type internamente)
    logger.info("Diseñando circuitos...")
    designer = CircuitDesigner(processed_rooms, panel_point, config.config)
    designer.collect_points(all_elec_points)
    circuits = designer.generate_circuits()

    # Separación estricta usando el nuevo atributo pt_type
    power_pts = [p for p in all_elec_points if p.pt_type == 'power']
    light_pts = [p for p in all_elec_points if p.pt_type == 'lighting']

    # 4. PLANO POTENCIA
    logger.info("Generando Plano de Potencia...")
    dxf_manager_power = DXFManager(str(INPUT_DXF), str(LIB_DXF))
    dxf_manager_power.load_model()
    dxf_manager_power.import_blocks_from_library(all_blocks)
    dxf_manager_power.create_layer_if_missing('E-RED-POTENCIA', 1)
    dxf_manager_power.create_layer_if_missing('E-TUBERIA', 4)
    dxf_manager_power.create_layer_if_missing('E-TEXTO', 7)

    # Insertar Bloques Potencia
    for p in power_pts:
        try:
            dxf_manager_power.msp.add_blockref(p.block_name, (p.x, p.y),
                                               dxfattribs={'layer': 'E-RED-POTENCIA', 'rotation': p.rotation})
        except:
            pass

    # Tubería Potencia (Redondeada)
    
    for circ in circuits:
        if circ.type == 'power':
            # route_circuit ahora devuelve lista de listas de puntos (polilíneas)
            polylines = designer.route_circuit(circ)
            
            for poly_points in polylines:
                # Aplicar redondeo con radio más pequeño
                filleted_points = GeometryProcessor.create_filleted_polyline(poly_points, radius=0.15)
                dxf_manager_power.msp.add_lwpolyline(filleted_points, format='xyseb', dxfattribs={'layer': 'E-TUBERIA', 'color': 4})
            
            # Etiquetado de Circuitos
            # Extraer solo el número del ID (ej: "C_TOM_GEN_1" -> "01")
            import re
            match = re.search(r'(\d+)$', circ.id)
            circuit_num = match.group(1).zfill(2) if match else "00"
            label_text = f"TG_CTO{circuit_num}"
            
            for pt in circ.points:
                text_pos = (pt[0] + 0.3, pt[1] + 0.3)
                dxf_manager_power.add_text(label_text, text_pos, height=0.09, layer='E-TEXTO', color=7)

    try:
        dxf_manager_power.msp.add_blockref("TABLERO GENERAL", panel_point, dxfattribs={'layer': 'E-RED-POTENCIA'})
    except:
        pass

    dxf_manager_power.save(str(POWER_OUTPUT_DXF))

    # 5. PLANO ILUMINACIÓN
    logger.info("Generando Plano de Iluminación...")
    dxf_manager_lighting = DXFManager(str(INPUT_DXF), str(LIB_DXF))
    dxf_manager_lighting.load_model()
    dxf_manager_lighting.import_blocks_from_library(all_blocks)
    dxf_manager_lighting.create_layer_if_missing('E-RED-ILUMINACION', 2)
    dxf_manager_lighting.create_layer_if_missing('E-TUBERIA', 4)
    dxf_manager_lighting.create_layer_if_missing('E-TEXTO', 7)
    
    # Cargar tipo de línea DASHED si no existe
    if 'DASHED' not in dxf_manager_lighting.doc.linetypes:
        try:
            dxf_manager_lighting.doc.linetypes.new('DASHED', dxfattribs={'description': 'Dashed line', 'pattern': [0.5, 0.5, -0.25]})
        except:
            pass

    # Insertar Bloques Iluminación
    for p in light_pts:
        try:
            dxf_manager_lighting.msp.add_blockref(p.block_name, (p.x, p.y),
                                                  dxfattribs={'layer': 'E-RED-ILUMINACION', 'rotation': p.rotation})
        except:
            pass

    # Interruptores
    sw_block = config.config['blocks_mapping']['switch_simple']
    for room in processed_rooms:
        if room.switch_point:
            try:
                dxf_manager_lighting.msp.add_blockref(sw_block, room.switch_point,
                                                      dxfattribs={'layer': 'E-RED-ILUMINACION'})
            except:
                pass

    # Tubería Iluminación (Redondeada) + Líneas de Control (Parabólicas)
    for circ in circuits:
        if circ.type == 'lighting':
            # 1. Dibujar tubería recta con esquinas redondeadas
            polylines = designer.route_circuit(circ)
            
            for poly_points in polylines:
                # Aplicar redondeo con radio más pequeño
                filleted_points = GeometryProcessor.create_filleted_polyline(poly_points, radius=0.15)
                dxf_manager_lighting.msp.add_lwpolyline(filleted_points, format='xyseb', dxfattribs={'layer': 'E-TUBERIA', 'color': 4})
            
            # 2. Dibujar líneas de control punteadas (del interruptor a las luces)
            ordered_points = designer.get_ordered_points(circ)
            
            for i in range(len(ordered_points) - 1):
                p1 = ordered_points[i]
                p2 = ordered_points[i+1]
                
                control_points = GeometryProcessor.generate_parabolic_path(p1, p2, height=0.4)
                dxf_manager_lighting.msp.add_spline(control_points, dxfattribs={'layer': 'E-TUBERIA', 'color': 2, 'linetype': 'DASHED'})

            # Etiquetado (Opcional, pero consistente)
            # Extraer solo el número del ID (ej: "C_LUZ_HAB_2" -> "02")
            import re
            match = re.search(r'(\d+)$', circ.id)
            circuit_num = match.group(1).zfill(2) if match else "00"
            label_text = f"TG_CTO{circuit_num}"
            for pt in circ.points:
                 text_pos = (pt[0] + 0.3, pt[1] + 0.3)
                 dxf_manager_lighting.add_text(label_text, text_pos, height=0.09, layer='E-TEXTO', color=7)

    try:
        dxf_manager_lighting.msp.add_blockref("TABLERO GENERAL", panel_point, dxfattribs={'layer': 'E-RED-ILUMINACION'})
    except:
        pass

    dxf_manager_lighting.save(str(LIGHTING_OUTPUT_DXF))
    print(f"\nÉXITO. Planos generados en: /output/")


if __name__ == "__main__":
    main()