"""
Script to fix the notebook by replacing remove_duplicate_nodes_simple calls
with remove_duplicate_nodes_spatial calls.
"""

import json
from pathlib import Path

notebook_path = Path(r"C:\Repos\Hex-Accessibility\scripts\3.Accessibility_method.ipynb")

# Load the notebook
with open(notebook_path, 'r', encoding='utf-8') as f:
    notebook = json.load(f)

# Counter for changes
changes_made = 0

# Process each cell
for cell_idx, cell in enumerate(notebook['cells']):
    if cell['cell_type'] != 'code':
        continue
    
    source = cell.get('source', [])
    if isinstance(source, str):
        source = source.split('\n')
    
    # Join source lines to search
    source_text = '\n'.join(source)
    
    # Replace the function call
    if 'remove_duplicate_nodes_simple' in source_text:
        # Replace in source
        new_source_text = source_text.replace(
            'remove_duplicate_nodes_simple',
            'remove_duplicate_nodes_spatial'
        )
        
        # Also add print statement after the call
        new_source_text = new_source_text.replace(
            'G_filtered, node_gdf_filtered = remove_duplicate_nodes_spatial(\n    G_filtered, node_gdf_filtered, tolerance=1.0, verbose=True\n)',
            'G_filtered, node_gdf_filtered = remove_duplicate_nodes_spatial(\n    G_filtered, node_gdf_filtered, tolerance=1.0, verbose=True\n)\nprint(f"After dedup: {len(G_filtered.nodes())} nodes")'
        )
        
        cell['source'] = new_source_text.split('\n') if isinstance(source, list) else new_source_text
        changes_made += 1
        print(f"✅ Cell {cell_idx}: Updated remove_duplicate_nodes_simple to remove_duplicate_nodes_spatial")

# Save the notebook
with open(notebook_path, 'w', encoding='utf-8') as f:
    json.dump(notebook, f, indent=1)

print(f"\n✅ Total changes made: {changes_made}")
print(f"✅ Notebook saved to: {notebook_path}")
