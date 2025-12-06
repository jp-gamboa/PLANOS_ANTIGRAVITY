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
        
        # Panel de ayuda
        self.ax_help = self.fig.add_axes([0.75, 0.15, 0.23, 0.80])
        self.ax_help.axis('off')
        self._create_help_panel()

        ax_reset = self.fig.add_axes([0.1, 0.05, 0.15, 0.05])
        ax_load = self.fig.add_axes([0.34, 0.05, 0.15, 0.05])
        ax_next = self.fig.add_axes([0.58, 0.05, 0.15, 0.05])

        self.btn_reset = Button(ax_reset, 'Reiniciar', color='tomato')
        self.btn_load = Button(ax_load, 'Cargar Plano', color='lightgreen')
        self.btn_next = Button(ax_next, 'Siguiente Fase >>', color='lightblue')

        self.btn_reset.on_clicked(self.reset_all)
        self.btn_load.on_clicked(self._load_new_plan)
        self.btn_next.on_clicked(self.next_phase_handler)

        self._render_background_dxf()
        self._setup_events()
        self._print_controls()

    def _create_help_panel(self):
        """Crea panel de ayuda visible en la interfaz"""
        help_text = (
            "═══ ATAJOS ═══\n\n"
            "HABITACIÓN:\n"
            "  K = Cocina\n"
            "  B = Baño\n"
            "  R = Habitación\n"
            "  L/S = Sala\n\n"
            "DIBUJO:\n"
            "  Clic Izq = Punto\n"
            "  Shift = Ortogonal\n"
            "  Clic Der = Cerrar\n\n"
            "ILUMINACIÓN:\n"
            "  1-5 = Tipo rápido\n"
            "  L = Cambiar tipo\n"
            "  +/- = Cantidad\n"
            "  Z = Sub-zona\n\n"
            "EDICIÓN:\n"
            "  Clic = Muro\n"
            "  Enter = Guardar\n\n"
            "LUMINARIAS:\n"
        )
        
        # Agregar lista de luminarias
        if self.lighting_library:
            for idx, light in enumerate(self.lighting_library[:5], 1):
                help_text += f"  {idx}. {light['name'][:15]}\n"
        
        self.ax_help.text(
            0.05, 0.98, help_text,
            verticalalignment='top',
            fontsize=8.5,
            family='monospace',
            bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.85, pad=0.8)
        )

    def _render_background_dxf(self):
        self.ax.clear()
        ctx = RenderContext(self.doc)
        layout_properties = LayoutProperties.from_layout(self.msp)
        layout_properties.set_colors(bg='#FFFFFF')
        out = MatplotlibBackend(self.ax)
        frontend = Frontend(ctx, out)
        frontend.draw_layout(self.msp, finalize=True, layout_properties=layout_properties)
        self.ax.set_aspect('equal', 'box')

        for artist in self.ax.get_children():
            if hasattr(artist, 'set_alpha'): 
                artist.set_alpha(0.25)

        self._redraw_overlays()

    def _redraw_overlays(self):
        # Redibujar habitaciones guardadas
        for room_obj in self.rooms_data:
            poly = room_obj.polygon
            xs, ys = poly.exterior.xy
            self.ax.fill(xs, ys, alpha=0.1, color='gray')
            self.ax.plot(xs, ys, 'k-', linewidth=1)

            # Preview eléctrico
            points = self.distributor.distribute_points_in_room(room_obj)
            for p in points:
                if "LUZ" in p.block_name or "LIGHT" in p.block_name or "SALIDA" in p.block_name:
                    self.ax.plot(p.x, p.y, marker='*', color='gold', markersize=10, markeredgecolor='black')
                else:
                    self.ax.plot(p.x, p.y, marker='o', color='lime', markersize=4)

            # Interruptor
            if room_obj.switch_point:
                sx, sy = room_obj.switch_point
                self.ax.plot(sx, sy, marker='s', color='blue', markersize=6)
                self.ax.text(sx, sy, "S", color='blue', ha='center', va='bottom', fontsize=8, fontweight='bold')

            # Sub-zonas
            for sub_zone in room_obj.sub_zones:
                sub_xs, sub_ys = sub_zone.polygon.exterior.xy
                self.ax.fill(sub_xs, sub_ys, alpha=0.2, color='purple')
                self.ax.plot(sub_xs, sub_ys, 'm--', linewidth=1)

        # Tablero
        if self.panel_point:
            px, py = self.panel_point
            self.ax.plot(px, py, marker='D', color='magenta', markersize=12, markeredgecolor='black')
            self.ax.text(px, py + 0.5, "TABLERO", color='magenta', ha='center', fontweight='bold')

    def _redraw_drawing_phase(self):
        if hasattr(self, 'drawing_plot_artists'):
            for a in self.drawing_plot_artists:
                try: 
                    a.remove()
                except: 
                    pass
        self.drawing_plot_artists = []

        if self.current_points:
            x, y = zip(*self.current_points)
            p, = self.ax.plot(x, y, 'ro-', markersize=4, linewidth=1.5)
            self.drawing_plot_artists.append(p)
            
            last = self.current_points[-1]
            txt = self.ax.text(last[0], last[1], f"  ({last[0]:.2f}, {last[1]:.2f})", color='red', fontsize=8)
            self.drawing_plot_artists.append(txt)

        self.fig.canvas.draw()

    def _start_wall_editing(self):
        if len(self.current_points) < 3: 
            return
        
        poly = Polygon(self.current_points)
        
        # Clasificar
        classified_rooms = self.classifier.classify_rooms([poly])
        new_room = classified_rooms[0]
        new_room.id = len(self.rooms_data) + 1
        
        # Inicializar muros
        new_room.wall_types = ['wall'] * len(self.current_points)
        new_room.original_points = list(self.current_points)
        
        self.rooms_data.append(new_room)
        
        self.state = 'EDITING_WALLS'
        self.ax.set_title(f"EDITANDO MUROS: {new_room.room_type.upper()}. Clic en muro para cambiar. ENTER=Terminar.", color='green', fontweight='bold')
        self.current_points = []
        self._render_background_dxf()
        self.fig.canvas.draw()

    def _toggle_wall_at(self, x, y):
        if not self.rooms_data: 
            return
        room = self.rooms_data[-1]
        pts = room.original_points
        num_walls = len(pts)
        
        min_dist = float('inf')
        closest_idx = -1
        click_pt = Point(x, y)
        
        for i in range(num_walls):
            p1 = pts[i]
            p2 = pts[(i + 1) % num_walls]
            segment = LineString([p1, p2])
            dist = segment.distance(click_pt)
            if dist < min_dist:
                min_dist = dist
                closest_idx = i
        
        if closest_idx != -1 and min_dist < 1.0:
            current_type = room.wall_types[closest_idx]
            if current_type == 'wall': 
                new_type = 'window'
            elif current_type == 'window': 
                new_type = 'open'
            else: 
                new_type = 'wall'
            room.wall_types[closest_idx] = new_type
            self._render_background_dxf()
            self.fig.canvas.draw()

    def _start_subzone_drawing(self):
        self.state = 'SUBZONE_DRAWING'
        self.parent_room_for_subzone = self.rooms_data[-1]
        self.sub_zone_points = []
        self.current_subzone_lights = 1
        self.current_subzone_type = self.lighting_library[self.current_lighting_idx]['id'] if self.lighting_library else "bala_10w"
        
        # Resaltar habitación padre
        poly = self.parent_room_for_subzone.polygon
        xs, ys = poly.exterior.xy
        self.ax.plot(xs, ys, 'k--', linewidth=2, alpha=0.5)
        
        self.ax.set_title("MODO SUB-ZONA: Dibuja polígono interno. [L] Tipo, +/- Cantidad", color='purple', fontweight='bold')
        self.fig.canvas.draw()

    def _redraw_subzone_phase(self):
        if hasattr(self, 'subzone_artists'):
            for a in self.subzone_artists:
                try: 
                    a.remove()
                except: 
                    pass
        self.subzone_artists = []
        
        if self.sub_zone_points:
            x, y = zip(*self.sub_zone_points)
            p, = self.ax.plot(x, y, 'm.', markersize=6)
            l, = self.ax.plot(x, y, 'm--', linewidth=1)
            self.subzone_artists.extend([p, l])
        self.fig.canvas.draw()

    def _save_sub_zone(self):
        if len(self.sub_zone_points) < 3: 
            return
        
        poly = Polygon(self.sub_zone_points)
        if not self.parent_room_for_subzone.polygon.contains(poly):
            print("¡La sub-zona debe estar DENTRO de la habitación!")
        
        new_sub = SubZone(
            polygon=poly,
            lighting_type_id=self.current_subzone_type,
            num_lights=self.current_subzone_lights
        )
        self.parent_room_for_subzone.sub_zones.append(new_sub)
        
        # Limpieza
        self.state = 'DRAWING'
        self.sub_zone_points = []
        self.guide_line = None
        if hasattr(self, 'subzone_artists'):
            for a in self.subzone_artists:
                try: 
                    a.remove()
                except: 
                    pass
        
        self.ax.set_title("Sub-zona agregada. Continúa dibujando o Siguiente Fase.", color='darkblue')
        self._render_background_dxf()
        self.fig.canvas.draw()

    def _print_controls(self):
        print("\n" + "=" * 40)
        print(f"   MODO ACTUAL: {self.state}")
        print("=" * 40)
        if self.state == 'DRAWING':
            print("1. DIBUJAR: Clic Izq esquinas. Shift=Orto. Clic Der=Cerrar.")
            print("2. EDITAR: Clic en muros rojos/verdes. Enter=Guardar.")
            print("3. LUCES: Usa +/- para ajustar cantidad de luces.")
            print(">> Cuando termines todo, clic en 'Siguiente Fase'.")
        elif self.state == 'PANEL_PLACEMENT':
            print(">> Haz CLIC en el plano donde quieras el TABLERO GENERAL.")
        elif self.state == 'SWITCH_PLACEMENT':
            print(">> Haz CLIC en la pared donde va el INTERRUPTOR de la zona azul.")
        elif self.state == 'SUBZONE_DRAWING':
            print(">> DIBUJA la sub-zona dentro de la habitación. Clic Der=Cerrar.")
            print(">> Usa +/- para luces, L para cambiar tipo de lámpara.")

    def _setup_events(self):
        self.cid_click = self.fig.canvas.mpl_connect('button_press_event', self.on_click)
        self.cid_move = self.fig.canvas.mpl_connect('motion_notify_event', self.on_mouse_move)
        self.cid_key = self.fig.canvas.mpl_connect('key_press_event', self.on_key)

    def next_phase_handler(self, event):
        if self.state == 'DRAWING':
            if not self.rooms_data:
                print("¡Dibuja al menos una habitación!")
                return

            # Limpiar elementos temporales de dibujo
            self.current_points = []
            self.guide_line = None
            if hasattr(self, 'drawing_plot_artists'):
                for a in self.drawing_plot_artists:
                    try:
                        a.remove()
                    except:
                        pass
                self.drawing_plot_artists = []

            self.state = 'PANEL_PLACEMENT'
            self.ax.set_title("FASE 2: Haz CLIC para ubicar el TABLERO GENERAL (Magenta)", color='magenta', fontweight='bold')
            self._print_controls()
            self.fig.canvas.draw()

        elif self.state == 'PANEL_PLACEMENT':
            if not self.panel_point:
                print("¡Debes ubicar el tablero primero!")
                return

            # Preparar cola de habitaciones con luces
            self.switch_room_queue = [r for r in self.rooms_data if r.num_lights > 0 or r.sub_zones]
            if self.switch_room_queue:
                self.state = 'SWITCH_PLACEMENT'
                self._advance_switch_queue()
            else:
                self.finish_session(None)

        elif self.state == 'SWITCH_PLACEMENT':
            if not self.switch_room_queue:
                self.finish_session(None)

    def _advance_switch_queue(self):
        if self.switch_room_queue:
            self.current_switch_room = self.switch_room_queue.pop(0)
            rtype = self.current_switch_room.room_type.upper()
            self.ax.set_title(f"FASE 3: Ubica el interruptor para: {rtype} (Clic en muro)", color='blue', fontweight='bold')

            # Resaltar habitación actual
            poly = self.current_switch_room.polygon
            xs, ys = poly.exterior.xy

            if self.highlight_poly_artist:
                try:
                    self.highlight_poly_artist.remove()
                except:
                    pass

            self.highlight_poly_artist, = self.ax.plot(xs, ys, 'b-', linewidth=3, alpha=0.7)
            self.fig.canvas.draw()
        else:
            self.finish_session(None)

    def on_click(self, event):
        if event.inaxes != self.ax or self.fig.canvas.toolbar.mode != "": 
            return

        # --- FASE 1: DIBUJO ---
        if self.state == 'DRAWING':
            if event.button == 1:  # Punto
                x, y = event.xdata, event.ydata
                if event.key == 'shift' and self.current_points:
                    last_pt = self.current_points[-1]
                    if abs(x - last_pt[0]) > abs(y - last_pt[1]):
                        y = last_pt[1]
                    else:
                        x = last_pt[0]
                self.current_points.append((x, y))
                self._redraw_drawing_phase()
            elif event.button == 3:  # Cerrar
                if len(self.current_points) >= 3:
                    if self.guide_line:
                        try:
                            self.guide_line.remove()
                        except:
                            pass
                        self.guide_line = None
                    self._start_wall_editing()

        elif self.state == 'EDITING_WALLS':
            if event.button == 1:
                self._toggle_wall_at(event.xdata, event.ydata)

        # --- FASE 2: TABLERO ---
        elif self.state == 'PANEL_PLACEMENT':
            self.panel_point = (event.xdata, event.ydata)
            self._render_background_dxf()
            self.fig.canvas.draw()

        # --- FASE 3: INTERRUPTORES ---
        elif self.state == 'SWITCH_PLACEMENT':
            if self.current_switch_room:
                self.current_switch_room.switch_point = (event.xdata, event.ydata)

                # Dibujar una marca temporal
                self.ax.plot(event.xdata, event.ydata, 'bs')

                self._advance_switch_queue()

        # --- FASE 4: SUB-ZONAS ---
        elif self.state == 'SUBZONE_DRAWING':
            if event.button == 1:  # Punto
                self.sub_zone_points.append((event.xdata, event.ydata))
                self._redraw_subzone_phase()
            elif event.button == 3:  # Cerrar
                if len(self.sub_zone_points) >= 3:
                    self._save_sub_zone()

    def on_mouse_move(self, event):
        if event.inaxes != self.ax or self.state not in ['DRAWING', 'SUBZONE_DRAWING']: 
            return
        
        if self.state == 'DRAWING' and self.current_points:
            last_pt = self.current_points[-1]
            mx, my = event.xdata, event.ydata
            if event.key == 'shift':
                if abs(mx - last_pt[0]) > abs(my - last_pt[1]):
                    my = last_pt[1]
                else:
                    mx = last_pt[0]

            if self.guide_line:
                try:
                    self.guide_line.remove()
                except:
                    pass
            self.guide_line, = self.ax.plot([last_pt[0], mx], [last_pt[1], my], 'b--', linewidth=0.8, alpha=0.7)
            self.fig.canvas.draw_idle()

        elif self.state == 'SUBZONE_DRAWING' and self.sub_zone_points:
            last_pt = self.sub_zone_points[-1]
            mx, my = event.xdata, event.ydata
            if self.guide_line:
                try: 
                    self.guide_line.remove()
                except: 
                    pass
            self.guide_line, = self.ax.plot([last_pt[0], mx], [last_pt[1], my], 'm--', linewidth=0.8, alpha=0.7)
            self.fig.canvas.draw_idle()

    def on_key(self, event):
        if not event.key: 
            return
        key = event.key.lower()

        # Terminar edición de muros (ENTER)
        if self.state == 'EDITING_WALLS' and key == 'enter':
            self.state = 'DRAWING'
            self.ax.set_title("MODO DIBUJO: Clic Izq para nueva habitación.", color='black')
            self._print_controls()
            self.fig.canvas.draw_idle()
            return

        # Iniciar modo sub-zona (Z)
        if key == 'z' and self.state == 'DRAWING' and self.rooms_data:
            self._start_subzone_drawing()
            return

        # Ajuste de Luces (Solo si hay habitaciones y estamos en fase dibujo)
        if self.state == 'DRAWING' and key in ['+', '=', '-'] and self.rooms_data:
            last_room = self.rooms_data[-1]
            if key in ['+', '=']:
                last_room.num_lights += 1
            elif key == '-' and last_room.num_lights > 1:
                last_room.num_lights -= 1
            # Redibujar para ver cambios
            self._render_background_dxf()
            self.fig.canvas.draw_idle()
            return

        # Ajuste de Luces en Sub-zona
        if self.state == 'SUBZONE_DRAWING' and key in ['+', '=', '-'] and hasattr(self, 'current_subzone_lights'):
            if key in ['+', '=']:
                self.current_subzone_lights += 1
            elif key == '-' and self.current_subzone_lights > 1:
                self.current_subzone_lights -= 1
            self.ax.set_title(f"SUB-ZONA: {self.current_subzone_lights} luces. [L] Tipo. Clic Der=Terminar", color='purple')
            self.fig.canvas.draw_idle()
            return

        # Cambio de Tipo de Iluminación (L)
        if key == 'l' and self.lighting_library:
            self.current_lighting_idx = (self.current_lighting_idx + 1) % len(self.lighting_library)
            current_lib = self.lighting_library[self.current_lighting_idx]
            name = current_lib['name']
            
            if self.state == 'DRAWING':
                if self.rooms_data:
                    self.rooms_data[-1].lighting_type_id = current_lib['id']
                    self.ax.set_title(f"Lámpara seleccionada: {name}", color='orange')
                    self.fig.canvas.draw_idle()
            elif self.state == 'SUBZONE_DRAWING':
                self.current_subzone_type = current_lib['id']
                self.ax.set_title(f"SUB-ZONA: Lámpara: {name}", color='purple')
                self.fig.canvas.draw_idle()
            return

        # Selector numérico de luminarias (1-5)
        if key in ['1', '2', '3', '4', '5'] and self.lighting_library:
            idx = int(key) - 1
            if idx < len(self.lighting_library):
                self.current_lighting_idx = idx
                current_lib = self.lighting_library[idx]
                name = current_lib['name']
                
                if self.state == 'DRAWING' and self.rooms_data:
                    self.rooms_data[-1].lighting_type_id = current_lib['id']
                    self.ax.set_title(f"Luminaria #{key}: {name}", color='orange')
                elif self.state == 'SUBZONE_DRAWING':
                    self.current_subzone_type = current_lib['id']
                    self.ax.set_title(f"SUB-ZONA | Luminaria #{key}: {name}", color='purple')
                
                self.fig.canvas.draw_idle()
            return

    def _load_new_plan(self, event):
        """Abre diálogo para seleccionar nuevo DXF y recarga el entorno"""
        root = tk.Tk()
        root.withdraw()  # Ocultar ventana principal de tk
        file_path = filedialog.askopenfilename(
            title="Seleccionar Plano Arquitectónico",
            filetypes=[("DXF Files", "*.dxf"), ("All Files", "*.*")]
        )
        root.destroy()

        if not file_path:
            return

        try:
            # Crear nuevo manager con el archivo seleccionado
            # Asumimos que la librería de bloques sigue siendo la misma
            from dxf_handler import DXFManager
            new_manager = DXFManager(file_path, str(self.dxf_manager.library_path))
            new_manager.load_model()
            
            # Re-importar bloques necesarios
            if self.all_blocks:
                new_manager.import_blocks_from_library(self.all_blocks)
            
            # Crear capas necesarias
            new_manager.create_layer_if_missing('E-RED-POTENCIA', 1)
            new_manager.create_layer_if_missing('E-RED-ILUMINACION', 2)
            new_manager.create_layer_if_missing('E-TUBERIA', 4)

            # Actualizar referencias
            self.dxf_manager = new_manager
            self.msp = new_manager.msp
            self.doc = new_manager.doc
            
            # Reiniciar estado
            self.reset_all(None)
            self.ax.set_title(f"PLANO CARGADO: {file_path}", color='green')
            print(f"Nuevo plano cargado: {file_path}")

        except Exception as e:
            logger.error(f"Error cargando plano: {e}")
            print(f"Error cargando plano: {e}")

    def reset_all(self, event):
        self.rooms_data = []
        self.panel_point = None
        self.state = 'DRAWING'
        self.current_points = []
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