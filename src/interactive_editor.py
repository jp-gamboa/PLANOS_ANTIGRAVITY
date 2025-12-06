import matplotlib.pyplot as plt
from matplotlib.widgets import Button
from shapely.geometry import Polygon, LineString, Point
import logging
import tkinter as tk
from tkinter import filedialog

from electrical_rules import ElectricalDistributor
from room_classifier import Room, RoomClassifier, SubZone

from ezdxf.addons.drawing import RenderContext, Frontend
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
from tkinter import filedialog

from electrical_rules import ElectricalDistributor
from room_classifier import Room, RoomClassifier, SubZone

from ezdxf.addons.drawing import RenderContext, Frontend
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
from ezdxf.addons.drawing.properties import LayoutProperties

logger = logging.getLogger(__name__)


class InteractiveRoomEditor:
    def __init__(self, dxf_manager, config):
        self.dxf_manager = dxf_manager
        self.msp = dxf_manager.msp
        self.doc = dxf_manager.doc
        self.config = config
        
        # Store initial blocks for re-importing if plan changes
        self.all_blocks = []
        if 'blocks_mapping' in config:
             self.all_blocks = list(config['blocks_mapping'].values()) + ["TABLERO GENERAL"]

        self.rooms_data = []
        self.panel_point = None

        # Variables de Dibujo
        self.current_points = []
        self.current_room_type = 'general'
        self.state = 'DRAWING'
        self.current_wall_types = []
        self.guide_line = None

        # Variables de Fase Interruptores
        self.switch_room_queue = []
        self.current_switch_room = None
        self.highlight_poly_artist = None

        # Variables de Sub-zonas
        self.sub_zone_points = []
        self.current_subzone_lights = 1
        self.current_subzone_type = "bala_10w"
        self.parent_room_for_subzone = None

        # Variables de Iluminación
        self.lighting_library = config.get('lighting_library', [])
        self.current_lighting_idx = 0 if self.lighting_library else -1

        self.distributor = ElectricalDistributor(config, self.msp)
        self.classifier = RoomClassifier(config, self.msp)

        # Configurar Ventana
        self.fig = plt.figure(figsize=(16, 10))
        self.fig.canvas.manager.set_window_title('AutoElectroDesign v6 - Con Panel de Ayuda')

        # Área de dibujo principal (reducida para panel)
        self.ax = self.fig.add_axes([0.05, 0.15, 0.68, 0.80])
        self.switch_room_queue = []
        self.sub_zone_points = []
        self._render_background_dxf()
        self.fig.canvas.draw()

    def finish_session(self, event):
        logger.info("Datos completos. Generando ingeniería...")
        plt.close(self.fig)

    def show(self):
        try:
            mng = plt.get_current_fig_manager()
            mng.resize(*mng.window.maxsize())
        except:
            pass
        plt.show()
        # Retornar también la ruta del archivo actual (puede haber cambiado)
        return self.rooms_data, self.panel_point, str(self.dxf_manager.input_path)