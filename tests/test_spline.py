import ezdxf
from shapely.geometry import Point

def test_spline():
    print("Testing spline...")
    try:
        doc = ezdxf.new()
        msp = doc.modelspace()
        
        points = [(0.0, 0.0), (2.5, 1.0), (5.0, 0.0)]
        print(f"Points: {points}")
        
        # Try default
        print("Attempt 1: Default add_spline")
        try:
            msp.add_spline(points)
            print("Success 1")
        except Exception as e:
            print(f"Fail 1: {e}")
            
        # Try degree 2
        print("Attempt 2: Degree 2")
        try:
            msp.add_spline(points, degree=2)
            print("Success 2")
        except Exception as e:
            print(f"Fail 2: {e}")

    except Exception as e:
        print(f"General Error: {e}")

if __name__ == "__main__":
    test_spline()
