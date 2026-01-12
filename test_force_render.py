"""
Solución definitiva: Modificar cómo renderiza el DXF sin importar visibilidad.
"""
import sys
sys.path.insert(0, 'src')

from dxf_handler import DXFManager
import ezdxf
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
import matplotlib.pyplot as plt

# Load file
INPUT_DXF = "input/arquitectura_limpia.dxf"
LIB_DXF = "input/libreria_bloques.dxf"

print("Loading DXF...")
doc = ezdxf.readfile(INPUT_DXF)
msp = doc.modelspace()

print(f"Entities in modelspace: {len(msp)}")

# Create figure
fig, ax = plt.subplots(figsize=(12, 8))

# Create render context
ctx = Render Context(doc)

# SOLUCIÓN: Modificar el contexto para ignorar visibilidad
# Podemos hacer esto creando un backend personalizado que ignore el filtro

out = MatplotlibBackend(ax)
frontend = Frontend(ctx, out)

# Renderizar TODAS las entidades forzadamente
count = 0
for entity in msp:
    try:
        # Intentar renderizar cada entidad individualmente
        frontend.draw_entity(entity)
        count += 1
    except Exception as e:
        print(f"Error rendering {entity.dxftype()}: {e}")

print(f"Rendered {count} entities")

ax.set_aspect('equal')
ax.autoscale()
plt.title(f"DXF Rendered - {count} entities")
plt.show()
