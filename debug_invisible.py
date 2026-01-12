"""
Test to understand why entities are invisible
"""
import sys
sys.path.insert(0, 'src')

from dxf_handler import DXFManager
from ezdxf.addons.drawing import RenderContext

# Load normalized file
INPUT_DXF = "input/arquitectura_normalizada.dxf"
LIB_DXF = "input/libreria_bloques.dxf"

print("Loading normalized DXF...")
manager = DXFManager(INPUT_DXF, LIB_DXF)
manager.load_model()

# Check first few entities
print("\n=== Checking first 5 entities ===")
for i, entity in enumerate(list(manager.msp)[:5]):
    print(f"\nEntity {i}: {entity.dxftype()}")
    print(f"Layer: {entity.dxf.layer}")
    print(f"Color: {entity.dxf.color}")
    
    # Check all DXF attributes
    dxf_attrs = entity.dxf.all_existing_dxf_attribs()
    print(f"All DXF attribs: {dxf_attrs}")
    
    # Check if context marks it as invisible
    ctx = RenderContext(manager.doc)
    props = ctx.resolve_all(entity)
    print(f"Resolved properties: {props}")
    print(f"Is visible: {props.is_visible}")

print("\n✓ Analysis complete")
