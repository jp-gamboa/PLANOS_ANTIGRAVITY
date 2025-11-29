# INSTRUCCIONES PARA USO DEL EDITOR INTERACTIVO

## 🎮 ATAJOS DE TECLADO COMPLETOS

### TIPOS DE HABITACIÓN
- **K** = Cocina
- **B** = Baño  
- **R** = Habitación
- **L** o **S** = Sala/Comedor

### DIBUJO
- **Clic Izquierdo** = Añadir punto/esquina
- **Shift + Clic** = Línea ortogonal (horizontal/vertical)
- **Clic Derecho** = Cerrar polígono

### ILUMINACIÓN
- **L** = Cambiar tipo de luminaria (cicla entre opciones)
- **+** o **=** = Aumentar cantidad de luces
- **-** = Disminuir cantidad de luces
- **Z** = Crear sub-zona de iluminación

### EDICIÓN DE MUROS
- **Clic en muro** = Cambiar tipo (wall → window → open → wall)
- **Enter** = Guardar habitación y volver a modo dibujo
- **Esc** = Cancelar (en fase de dibujo)

## 📋 FLUJO DE TRABAJO

### FASE 1: DIBUJAR HABITACIONES
1. Selecciona tipo de habitación (K/B/R/L)
2. Dibuja el polígono con clics izquierdos
3. Cierra con clic derecho
4. Edita muros (clic para cambiar tipo)
5. Ajusta iluminación (+/- para cantidad, L para tipo)
6. (Opcional) Presiona Z para crear sub-zonas
7. Presiona Enter para guardar
8. Repite para cada habitación
9. Clic en "Siguiente Fase"

### FASE 2: UBICAR TABLERO
1. Haz clic donde quieres el tablero eléctrico principal
2. Automáticamente pasa a fase 3

### FASE 3: UBICAR INTERRUPTORES  
1. Para cada habitación con luces, clic en el muro donde va el interruptor
2. Se muestra en azul la habitación actual
3. Continúa hasta terminar todas

## 🔦 TIPOS DE LUMINARIAS DISPONIBLES

Según tu `config_reglas.json`:

1. **Bala LED 10W** (bala_10w) - Por defecto
2. **Panel LED 60x60** (panel_60x60) - 36W
3. **Bala Piso 5W** (bala_piso) - 5W  
4. **Reflector 50W** (reflector) - 50W
5. **Panel LED 18W** (panel_led_18w) - 18W

Para cambiar: presiona **L** repetidamente hasta llegar al tipo deseado.

## 🎨 SUB-ZONAS DE ILUMINACIÓN

Las sub-zonas te permiten tener diferentes tipos de iluminación en una misma habitación.

**Ejemplo**: En una sala, puedes tener:
- Zona principal con Panel LED 60x60
- Zona de lectura con Bala LED 10W
- Zona decorativa con Bala de Piso

**Cómo usarlas**:
1. Dibuja y guarda la habitación principal
2. Presiona **Z** para entrar a modo sub-zona
3. Dibuja el polígono de la sub-zona DENTRO de la habitación
4. Usa **L** para cambiar el tipo de la sub-zona
5. Usa **+/-** para ajustar cantidad
6. Cierra con clic derecho
7. Repite si necesitas más sub-zonas

## ⚠️ CONSEJOS Y TIPS

### Para evitar que la ventana se redimensione:
- Si la ventana se reduce al presionar Enter, maximízala manualmente
- Este comportamiento es un issue conocido de matplotlib en Windows

### Para recordar controles:
- Las instrucciones se muestran en consola al iniciar
- También aparecen al cambiar de fase
- Mantén esta guía abierta durante el trabajo

### Para mejorar precisión:
- Usa **Shift** para líneas perfectamente ortogonales
- Las coordenadas se muestran al dibujar
- El zoom/pan de matplotlib funciona (toolbar)

### Para trabajar más rápido:
- Presiona **L** varias veces rápido para ciclar tipos de luminaria
- Si tienes varias habitaciones iguales, puedes usar el mismo tipo de luminaria
- Las subzonas se visualizan en morado/púrpura

## 📝 VALORES POR DEFECTO

- Tipo de habitación inicial: `general`
- Cantidad de luces: `1`
- Tipo de luminaria: `bala_10w` (Bala LED 10W)
- Todos los muros: `wall` (cerrados)

## 🐛 SOLUCIÓN DE PROBLEMAS

**La ventana no responde:**
- Cierra y vuelve a ejecutar `python src/main.py`

**No aparecen las habitaciones:**
- Verifica que la capa "MUROS" exista en tu DXF
- Revisa el log de consola para errores

**Los bloques no se insertan:**
- Verifica que existan en `libreria_bloques.dxf`
- Revisa el log: "bloques no se encontraron en la librería"

**Las sub-zonas no se guardan:**
- Asegúrate que el polígono esté COMPLETAMENTE dentro de la habitación padre

---

**Versión del documento**: 1.0  
**Compatible con**: AutoElectroDesign v5/v6  
**Fecha**: 2025-11-29
