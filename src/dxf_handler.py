import ezdxf
from ezdxf.addons import Importer
from ezdxf.document import Drawing
from ezdxf.enums import TextEntityAlignment
from typing import List, Optional, Set, Tuple
from pathlib import Path
import logging
import os

# Configuración básica de logging para esta clase
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class DXFManager:
    """
    Clase responsable de la gestión de archivos DXF: Carga, Guardado e Importación de recursos.
    """

    def __init__(self, input_path: str, library_path: str):
        """
        Inicializa el gestor con las rutas de los archivos.

        :param input_path: Ruta al plano arquitectónico base (cliente).
        :param library_path: Ruta al DXF que contiene la librería de bloques eléctricos.
        """
        self.input_path = Path(input_path)
        self.library_path = Path(library_path)
        self.doc: Optional[Drawing] = None
        self.msp = None  # Modelspace

        self._validate_paths()

    def _validate_paths(self):
        """Verifica que los archivos de entrada existan."""
        if not self.input_path.exists():
            raise FileNotFoundError(f"El archivo de entrada no existe: {self.input_path}")
        if not self.library_path.exists():
            raise FileNotFoundError(f"La librería de bloques no existe: {self.library_path}")

    def load_model(self) -> None:
        """
        Carga el archivo DXF arquitectónico en memoria y establece el ModelSpace.
        """
        try:
            logger.info(f"Cargando plano arquitectónico: {self.input_path}")
            self.doc = ezdxf.readfile(self.input_path)
            self.msp = self.doc.modelspace()
            logger.info(f"DXF versión: {self.doc.dxfversion} cargado exitosamente.")
        except IOError as e:
            logger.error(f"Error de E/S al leer el archivo DXF: {e}")
            raise
        except ezdxf.DXFStructureError as e:
            logger.error(f"Archivo DXF corrupto o inválido: {e}")
            raise

    def import_blocks_from_library(self, required_blocks: List[str]) -> None:
        """
        Importa definiciones de bloques específicos desde la librería externa al documento actual.

        :param required_blocks: Lista de nombres de bloques a importar (ej: ['E-TOMA-DOBLE', 'E-SALIDA-LUZ']).
        """
        if not self.doc:
            raise RuntimeError("El documento destino no está cargado. Ejecute load_model() primero.")

        logger.info(f"Abriendo librería de bloques: {self.library_path}")
        try:
            source_doc = ezdxf.readfile(self.library_path)
        except Exception as e:
            logger.error(f"No se pudo leer la librería de bloques: {e}")
            raise

        # Instanciar el importador
        importer = Importer(source_doc, self.doc)

        # Verificar qué bloques existen realmente en la librería
        source_blocks = set(block.name for block in source_doc.blocks)
        blocks_to_import = [b for b in required_blocks if b in source_blocks]
        missing_blocks = set(required_blocks) - source_blocks

        if missing_blocks:
            logger.warning(f"Los siguientes bloques no se encontraron en la librería: {missing_blocks}")

        if not blocks_to_import:
            logger.warning("No hay bloques válidos para importar.")
            return

        logger.info(f"Importando bloques: {blocks_to_import}")

        # Importar las definiciones (geometría del bloque)
        importer.import_blocks(blocks_to_import)

        # Finalizar importación (resuelve dependencias internas del DXF)
        importer.finalize()
        logger.info("Importación de bloques finalizada.")

    def get_layer_names(self) -> Set[str]:
        """Retorna un conjunto con los nombres de todas las capas existentes."""
        if not self.doc:
            return set()
        return {layer.dxf.name for layer in self.doc.layers}

    def create_layer_if_missing(self, layer_name: str, color: int = 7) -> None:
        """
        Crea una capa si no existe.

        :param layer_name: Nombre de la capa.
        :param color: Índice de color ACI (1=Rojo, 2=Amarillo, 7=Blanco/Negro).
        """
        if layer_name not in self.doc.layers:
            self.doc.layers.new(name=layer_name, dxfattribs={'color': color})
            logger.info(f"Capa creada: {layer_name}")

    def save(self, output_path: str) -> None:
        """
        Guarda el documento actual en una nueva ruta, creando carpetas si es necesario.
        """
        if not self.doc:
            raise RuntimeError("No hay documento para guardar.")

        out_path_obj = Path(output_path)

        # CORRECCIÓN: Crear directorio padre si no existe
        if not out_path_obj.parent.exists():
            try:
                out_path_obj.parent.mkdir(parents=True, exist_ok=True)
                logger.info(f"Directorio de salida creado: {out_path_obj.parent}")
            except OSError as e:
                logger.error(f"No se pudo crear el directorio de salida: {e}")
                raise

        try:
            self.doc.saveas(output_path)
            logger.info(f"Archivo guardado exitosamente en: {output_path}")
        except IOError as e:
            logger.error(f"Error al guardar el archivo: {e}")
            raise

    def add_text(self, text: str, insert: Tuple[float, float], height: float = 0.2, layer: str = "0", color: int = 7, rotation: float = 0) -> None:
        """
        Agrega una entidad de texto al ModelSpace.
        """
        if not self.msp:
            return
        
        self.msp.add_text(
            text,
            dxfattribs={
                'height': height,
                'layer': layer,
                'color': color,
                'rotation': rotation
            }
        ).set_placement(insert, align=TextEntityAlignment.MIDDLE_CENTER)

    def analyze_layers(self) -> None:
        """
        Analiza las capas del documento y reporta qué hay en cada una.
        """
        if not self.doc:
            return

        logger.info("=== ANÁLISIS DE CAPAS ===")
        layer_counts = {}
        
        # Contar entidades en ModelSpace
        for entity in self.msp:
            layer = entity.dxf.layer
            layer_counts[layer] = layer_counts.get(layer, 0) + 1
            
        # Imprimir reporte
        print("\n--- REPORTE DE CONTENIDO DEL PLANO ---")
        for layer_name in sorted(self.doc.layers.entries.keys()):
            count = layer_counts.get(layer_name, 0)
            # Obtener color
            layer = self.doc.layers.get(layer_name)
            color = layer.dxf.color
            print(f"Capa: '{layer_name}' | Color: {color} | Entidades: {count}")
        print("--------------------------------------\n")

    def normalize_to_single_layer(self, target_layer: str = "A-FONDO-NORMALIZADO", color: int = 252) -> None:
        """
        Mueve TODAS las entidades del ModelSpace a una única capa y fuerza sus propiedades.
        Útil para planos con colores/capas caóticas.
        
        :param target_layer: Nombre de la capa destino.
        :param color: Color ACI para la capa (252 = Gris suave).
        """
        if not self.doc:
            return

        logger.info(f"Normalizando plano a capa: {target_layer}")
        
        # Crear capa destino si no existe
        if target_layer not in self.doc.layers:
            self.doc.layers.new(name=target_layer, dxfattribs={'color': color})
        
        # Iterar sobre todas las entidades del ModelSpace
        # Nota: No explotamos bloques recursivamente para no destruir la geometría,
        # pero cambiamos las propiedades de las referencias.
        for entity in self.msp:
            entity.dxf.layer = target_layer
            entity.dxf.color = 256  # BYLAYER
            entity.dxf.linetype = 'ByLayer'
            entity.dxf.lineweight = -1 # ByLayer
            
            # CRÍTICO: Forzar que la entidad sea visible
            # Esto elimina el flag "invisible" que causa que ezdxf las salte
            if hasattr(entity.dxf, 'invisible'):
                entity.dxf.invisible = 0
            
        logger.info("Normalización completada.")


# Ejemplo de uso (para pruebas unitarias manuales)
if __name__ == "__main__":
    # Esto asume que has creado las carpetas /input y los archivos .dxf de prueba
    BASE_DIR = Path(__file__).parent.parent
    INPUT_FILE = BASE_DIR / "input" / "arquitectura_limpia.dxf"
    LIB_FILE = BASE_DIR / "input" / "libreria_bloques.dxf"
    OUTPUT_FILE = BASE_DIR / "output" / "plano_con_bloques.dxf"

    # CONFIGURACIÓN DE PRUEBA
    BLOQUE_A_PROBAR = "TO-MONO"  # <--- Cambia esto según tu archivo

    # Mock de creación de archivos para que el script no falle si se ejecuta sin archivos reales
    if not INPUT_FILE.exists():
        logger.warning("Modo Prueba: Creando DXF dummy de entrada...")
        INPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
        ezdxf.new().saveas(INPUT_FILE)

    if not LIB_FILE.exists():
        logger.warning("Modo Prueba: Creando librería dummy...")
        doc_lib = ezdxf.new()
        doc_lib.blocks.new(name=BLOQUE_A_PROBAR)
        doc_lib.saveas(LIB_FILE)

    # Prueba de la clase
    try:
        manager = DXFManager(str(INPUT_FILE), str(LIB_FILE))
        manager.load_model()

        # Importamos el bloque que definiste
        manager.import_blocks_from_library([BLOQUE_A_PROBAR])
        manager.create_layer_if_missing("E-RED-POTENCIA", color=1)

        # Verificar importación
        if BLOQUE_A_PROBAR in manager.doc.blocks:
            logger.info(f"¡PRUEBA EXITOSA! El bloque '{BLOQUE_A_PROBAR}' existe en el archivo destino.")
        else:
            logger.error(f"FALLO: El bloque '{BLOQUE_A_PROBAR}' no se encontró en el destino.")

        manager.save(str(OUTPUT_FILE))

    except Exception as e:
        logger.error(f"Falló la ejecución:  {e}")