"""
Fix script to add invisible flag reset
"""
import fileinput
import sys

# Read the file
with open('src/dxf_handler.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find the line with "entity.dxf.lineweight = -1 # ByLayer"
# and add the invisible fix after it
output = []
for i, line in enumerate(lines):
    output.append(line)
    if 'entity.dxf.lineweight = -1 # ByLayer' in line:
        # Add blank line and the fix
        output.append('            \r\n')
        output.append('            # CRÍTICO: Forzar que la entidad sea visible\r\n')
        output.append('            # Esto elimina el flag "invisible" que causa que ezdxf las salte\r\n')
        output.append('            if hasattr(entity.dxf, \'invisible\'):\r\n')
        output.append('                entity.dxf.invisible = 0\r\n')

# Write back
with open('src/dxf_handler.py', 'w', encoding='utf-8') as f:
    f.writelines(output)

print("✓ Fixed dxf_handler.py - added invisible flag reset")
