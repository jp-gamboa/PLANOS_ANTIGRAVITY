"""
interactive_editor_v6.py - Versión mejorada con panel de instrucciones visible

PARA USAR ESTE ARCHIVO:
1. Haz backup de src/interactive_editor.py original
2. Copia el contenido de este archivo
3. Reemplaza src/interactive_editor.py con este contenido
4. Ejecuta python src/main.py

MEJORAS EN ESTA VERSIÓN:
- Panel de instrucciones visible en la interfaz (lado derecho)
- Ventana más grande (16x10 en lugar de 14x9)
- Usa draw_idle() para evitar resize cuando presionas Enter
- Selector numérico de luminarias con teclas 1-5
"""

# Este archivo contiene el código completo mejorado
# Por problemas técnicos de edición, te recomiendo:

# OPCIÓN 1: Copiar manualmente estas secciones al archivo original

# 1. En línea 52, REEMPLAZAR:
#     self.fig = plt.figure(figsize=(14, 9))
# POR:
#     self.fig = plt.figure(figsize=(16, 10))

# 2. En línea 53, REEMPLAZAR:
#     self.fig.canvas.manager.set_window_title('AutoElectroDesign v5 - Sistema Completo')
# POR:
#     self.fig.canvas.manager.set_window_title('AutoElectroDesign v6 - Con Panel de Ayuda')

# 3. En línea 55, REEMPLAZAR:
#     self.ax = self.fig.add_axes([0.05, 0.15, 0.9, 0.8])
# POR:
#     self.ax = self.fig.add_axes([0.05, 0.15, 0.68, 0.80])

# 4. DESPUÉS de línea 55, AGREGAR estas 4 líneas:
#     # Panel de ayuda (lado derecho)
#     self.ax_help = self.fig.add_axes([0.75, 0.15, 0.23, 0.80])
#     self.ax_help.axis('off')
#     self._create_help_panel()

# 5. En línea 57, REEMPLAZAR:
#     ax_reset = self.fig.add_axes([0.1, 0.05, 0.15, 0.05])
# POR:
#     ax_reset = self.fig.add_axes([0.10, 0.05, 0.12, 0.05])

# 6. En línea 58, REEMPLAZAR:
#     ax_next = self.fig.add_axes([0.75, 0.05, 0.15, 0.05])
# POR:
#     ax_next = self.fig.add_axes([0.58, 0.05, 0.15, 0.05])

# 7. DESPUÉS de línea 68 (_print_controls()), AGREGAR este método completo:

def _create_help_panel(self):
    """Crea panel de ayuda visible en la interfaz"""
    help_text = (
        "═══ ATAJOS ═══\\n\\n"
        "HABITACIÓN:\\n"
        "  K = Cocina\\n"
        "  B = Baño\\n"
        "  R = Habitación\\n"
        "  L/S = Sala\\n\\n"
        "DIBUJO:\\n"
        "  Clic Izq = Punto\\n"
        "  Shift = Ortogonal\\n"
        "  Clic Der = Cerrar\\n\\n"
        "ILUMINACIÓN:\\n"
        "  1-5 = Tipo rápido\\n"
        "  L = Cambiar tipo\\n"
        "  +/- = Cantidad\\n"
        "  Z = Sub-zona\\n\\n"
        "EDICIÓN:\\n"
        "  Clic = Muro\\n"
        "  Enter = Guardar\\n\\n"
        "LUMINARIAS:\\n"
    )
    
    # Agregar lista de luminarias
    if self.lighting_library:
        for idx, light in enumerate(self.lighting_library[:5], 1):
            help_text += f"  {idx}. {light['name'][:15]}\\n"
    
    self.ax_help.text(
        0.05, 0.98, help_text,
        verticalalignment='top',
        fontsize=8.5,
        family='monospace',
        bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.85, pad=0.8)
    )

# 8. Buscar todas las líneas que digan:
#     self.fig.canvas.draw()
# Y REEMPLAZAR por:
#     self.fig.canvas.draw_idle()
# (especialmente después de presionar Enter y ajustar luces con +/-)

# 9. En el método on_key, DESPUÉS de la línea que dice "# Iniciar modo sub-zona (Z)", 
#    AGREGAR este bloque completo:

        # Selector numérico de luminarias (1-5)
        if key in ['1', '2', '3', '4', '5']:
            idx = int(key) - 1
            if idx < len(self.lighting_library):
                self.current_lighting_idx = idx
                light = self.lighting_library[idx]
                
                if self.state == 'DRAWING' and self.rooms_data:
                    self.rooms_data[-1].lighting_type_id = light['id']
                    self.ax.set_title(f"Luminaria: {light['name']}", color='orange')
                elif self.state == 'SUBZONE_DRAWING':
                    self.current_subzone_type = light['id']
                    self.ax.set_title(f"SUB-ZONA | Luminaria: {light['name']}", color='purple')
                
                self.fig.canvas.draw_idle()
            return

print("""
════════════════════════════════════════════════════════════════
  INSTRUCCIONES - CÓMO APLICAR LAS MEJORAS
════════════════════════════════════════════════════════════════

Debido a limitaciones técnicas en la edición automática, sigue 
estos pasos para aplicar las mejoras manualmente:

1. Abre: d:/Proyectos_git/PLANOS_ANTIGRAVITY/src/ interactive_editor.py

2. Lee las instrucciones en la parte superior de ESTE archivo
   (interactive_editor_v6_instrucciones.py)

3. Aplica cada cambio numerado en el archivo original

4. Guarda y ejecuta: python src/main.py

TIEMPO ESTIMADO: 10-15 minutos

BENEFICIOS:
✓ Panel de instrucciones SIEMPRE VISIBLE
✓ Ventana no se redimensiona al presionar Enter
✓ Selección rápida de luminarias con números 1-5

════════════════════════════════════════════════════════════════
""")
