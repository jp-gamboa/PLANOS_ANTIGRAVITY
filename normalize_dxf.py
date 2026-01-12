"""
Manual normalize and test
Run this manually to normalize your DXF and make it usable.
"""
import sys
sys.path.insert(0, 'src')

from dxf_handler import DXFManager

# Ask user for file
input("Press Enter to normalize the current floor plan...")

INPUT_DXF = "input/arquitectura_limpia.dxf"
LIB_DXF = "input/libreria_bloques.dxf"

print(f"\nLoading: {INPUT_DXF}")
manager = DXFManager(INPUT_DXF, LIB_DXF)
manager.load_model()

print("\n=== Original Layers ===")
manager.analyze_layers()

print("\n=== Normalizing (forcing all entities visible) ===")
manager.normalize_to_single_layer()

# Save
output_path = "input/arquitectura_normalizada.dxf"
manager.doc.saveas(output_path)
print(f"\n✓ Normalized DXF saved to: {output_path}")
print("\nNow you can load this file in the application and it should be visible!")
