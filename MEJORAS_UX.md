# Mejoras de UX para Interactive Editor

## Resumen
Documento con los cambios específicos necesarios para mejorar la interfaz de usuario.

## Cambios Necesarios

### 1. Panel de Instrucciones Permanente

**Ubicación**: Después de la línea 68 (después de `self._print_controls()`)

**Agregar nuevo método**:
```python
def _create_help_panel(self):
    """Crea panel permanente de instrucciones en el lado derecho"""
    help_text = (
        "═══ ATAJOS DE TECLADO ═══\\n\\n"
        "TIPOS DE HABITACIÓN:\\n"
        "  K = Cocina\\n"
        "  B = Baño\\n"
        "  R = Habitación\\n"
        "  L o S = Sala/Comedor\\n\\n"
        "DIBUJO:\\n"
        "  Clic Izq = Añadir punto\\n"
        "  Shift+Clic = Línea ortogonal\\n"
        "  Clic Der = Cerrar polígono\\n\\n"
        "IL UMINACIÓN:\\n"
        "  L = Cambiar tipo luminaria\\n"
        "  + / - = Ajustar cantidad\\n"
        "  Z = Crear sub-zona\\n\\n"
        "EDICIÓN:\\n"
        "  Clic = Cambiar muro\\n"
        "  Enter = Guardar\\n"
        "  Esc = Cancelar\\n\\n"
        "TIPOS DISPONIBLES:\\n"
    )
    
    # Agregar lista de tipos de luminaria
    if self.lighting_library:
        for idx, light in enumerate(self.lighting_library[:5], 1):
            help_text += f"  • {light['name']}\\n"
    
    self.ax_help.text(
        0.05, 0.98, help_text,
        verticalalignment='top',
        fontsize=9,
        family='monospace',
        bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.8, pad=0.5)
    )
```

### 2. Cambios en Configuración de Figura

**Líneas 51-64, reemplazar por**:
```python
        # Configurar Ventana (más grande para incluir panel de ayuda)
        self.fig = plt.figure(figsize=(16, 10))
        self.fig.canvas.manager.set_window_title('AutoElectroDesign v6 - Con Panel de Ayuda')

        # Área de dibujo principal (70% del ancho)
        self.ax = self.fig.add_axes([0.05, 0.15, 0.68, 0.80])

        # Panel de ayuda (lado derecho, 25% del ancho)
        self.ax_help = self.fig.add_axes([0.75, 0.15, 0.23, 0.80])
        self.ax_help.axis('off')
        self._create_help_panel()

        # Botones (ajustados para nueva disposición)
        ax_reset = self.fig.add_axes([0.10, 0.05, 0.12, 0.05])
        ax_next = self.fig.add_axes([0.58, 0.05, 0.15, 0.05])

        self.btn_reset = Button(ax_reset, 'Reiniciar', color='tomato')
        self.btn_next = Button(ax_next, 'Siguiente Fase >>', color='lightblue')

        self.btn_reset.on_clicked(self.reset_all)
        self.btn_next.on_clicked(self.next_phase_handler)
```

### 3. Arreglar Problema de Resize

**Buscar todas las ocurrencias de**:
```python
self.fig.canvas.draw()
```

**Reemplazar por** (donde apropiado, especialmente después de Enter):
```python
self.fig.canvas.draw_idle()
```

**Específicamente en estas líneas**:
- Línea ~435: `on_key` cuando presionas Enter
- Línea ~451: después de ajustar número de luces con +/-
- Línea ~469: después de cambiar tipo de luminaria con L

### 4. Selector Numérico de Luminarias (Opcional Adicional)

**Agregar en método `on_key`, después de la línea ~475**:
```python
        # Selector numérico rápido de luminarias (1-5)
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
```

## Prueba de los Cambios

Después de aplicar los cambios:
1. Ejecutar `python src/main.py`
2. Ver ificar que aparece el panel de ayuda a la derecha
3. Presionar Enter varias veces y confirmar que la ventana NO se redimensiona
4. Probar teclas 1-5 para selección rápida de luminarias

## Beneficios

1. **Panel visible**: No necesitas recordar los atajos, están siempre visibles
2. **Sin resize**: La ventana mantiene su tamaño al presionar Enter
3. **Selección rápida**: Teclas 1-5 para cambiar tipo de luminaria sin ciclar con L
