"""
Quick test script to normalize a DXF file and check visibility.
"""
import sys
sys.path.insert(0, 'd:/Proyectos_git/PLANOS_ANTIGRAVITY/src')

from dxf_handler import DXFManager

# Load the problematic DXF
INPUT_DXF = "d:/Proyectos_git/PLANOS_ANTIGRAVITY/input/arquitectura_limpia.dxf"
LIB_DXF = "d:/Proyectos_git/PLANOS_ANTIGRAVITY/input/libreria_bloques.dxf"

manager = DXFManager(INPUT_DXF, LIB_DXF)
manager.load_model()

print("\n=== BEFORE NORMALIZATION ===")
manager.analyze_layers()

print("\n=== NORMALIZING ===")
manager.normalize_to_single_layer()

print("\n=== AFTER NORMALIZATION ===")
manager.analyze_layers()

# Save normalized version
output_path = "d:/Proyectos_git/PLANOS_ANTIGRAVITY/input/arquitectura_normalizada.dxf"
manager.doc.saveas(output_path)
print(f"\nNormalized DXF saved to: {output_path}")
