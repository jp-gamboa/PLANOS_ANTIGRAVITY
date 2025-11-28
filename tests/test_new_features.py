import sys
import os
from pathlib import Path
import ezdxf
from shapely.geometry import Polygon

# Add src to path
sys.path.append(str(Path(__file__).parent.parent / "src"))

from circuit_designer import Circuit, CircuitDesigner
from geometry_processor import GeometryProcessor
from dxf_handler import DXFManager

def test_features():
    print("Testing new features...")
    
    # 1. Setup Dummy Data
    points = [(0, 0), (2, 0), (2, 2), (0, 2)]
    circuit = Circuit(
        id="C_TOM_COC_1",
        type='power',
        points=points,
        panel_point=(-1, -1),
        color_index=1
    )
    
    # 2. Test Circuit Routing (Daisy Chain)
    print("Testing route_circuit...")
    designer = CircuitDesigner([], (-1, -1), {'circuit_limits': {'max_outlets_per_circuit': 10}})
    # Mock collect_points not needed for route_circuit if we pass circuit directly
    
    polylines = designer.route_circuit(circuit)
    print(f"Generated {len(polylines)} polylines segments.")
    
    # 3. Test Fillet
    print("Testing create_filleted_polyline...")
    for poly in polylines:
        filleted = GeometryProcessor.create_filleted_polyline(poly, radius=0.3)
        print(f"Original points: {len(poly)}, Filleted points: {len(filleted)}")
        
    # 4. Test Parabolic Path
    print("Testing generate_parabolic_path...")
    p1 = (0, 0)
    p2 = (5, 0)
    control_points = GeometryProcessor.generate_parabolic_path(p1, p2, height=1.0)
    print(f"Control points: {control_points}")
    assert len(control_points) == 3
    
    # 5. Test DXF Output
    print("Testing DXF output...")
    try:
        doc = ezdxf.new()
        msp = doc.modelspace()
        
        # Add filleted polyline
        print("Adding polylines...")
        for poly in polylines:
            filleted = GeometryProcessor.create_filleted_polyline(poly, radius=0.3)
            # Ensure all values are floats
            filleted_floats = []
            for p in filleted:
                filleted_floats.append(tuple(float(x) for x in p))
            msp.add_lwpolyline(filleted_floats, format='xyseb')
            
        # Add spline
        print("Adding spline...")
        print(f"Control points: {control_points}")
        print(f"Type: {type(control_points)}")
        if control_points:
            print(f"Item type: {type(control_points[0])}")
            print(f"Item content: {control_points[0]}")
        msp.add_spline(control_points, degree=2)
        
        # Add text
        print("Adding text...")
        msp.add_text("TEST LABEL", dxfattribs={'height': 0.2}).set_placement((0, 0), align='MIDDLE_CENTER')
        
        output_path = Path(__file__).parent.parent / "output" / "test_features.dxf"
        output_path.parent.mkdir(exist_ok=True)
        doc.saveas(output_path)
        print(f"Saved test DXF to {output_path}")
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"DXF Error: {e}")

if __name__ == "__main__":
    test_features()
