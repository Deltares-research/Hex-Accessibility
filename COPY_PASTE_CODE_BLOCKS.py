"""
COPY-PASTE CODE for your notebook

These are the exact code blocks to add to your 3.Accessibility_method.ipynb
No modifications needed - just copy the entire block and paste into a new cell.
"""

# ==============================================================================
# CELL 1: Add this AFTER the imports at the top of your notebook
# ==============================================================================
"""
If you don't want to import from a file, add this function directly in a new cell
right after your imports section (after the tqdm.pandas() line).
"""

CODE_BLOCK_1 = """
# ============================================================================
# NODE DEDUPLICATION FUNCTION
# ============================================================================
def remove_duplicate_nodes_simple(G, node_gdf, tolerance=1.0, verbose=True):
    \"\"\"
    Remove duplicate nodes (nodes at the same location) from a road network.
    
    When nodes are stacked on top of each other (like your nodes 4878519 and 4878672),
    this function:
    1. Finds all groups of duplicate nodes
    2. Keeps one representative (lowest ID)
    3. Redirects all edges to the representative
    4. Removes the duplicate nodes
    
    Parameters:
    -----------
    G : nx.MultiGraph
        Road network graph
    node_gdf : gpd.GeoDataFrame
        GeoDataFrame of nodes (node IDs must be index)
    tolerance : float
        Maximum distance to consider as duplicate (in meters, default=1.0)
    verbose : bool
        Print summary statistics
    
    Returns:
    --------
    G_clean : nx.MultiGraph
        Graph with duplicates merged
    node_gdf_clean : gpd.GeoDataFrame
        Updated node GeoDataFrame with duplicates removed
    \"\"\"
    if verbose:
        print(f"\\nSearching for duplicate nodes within {tolerance}m...")
    
    # Find duplicate nodes
    duplicate_groups = []
    processed = set()
    
    for node_id, row in node_gdf.iterrows():
        if node_id in processed:
            continue
        
        geometry = row.geometry
        nearby = node_gdf[node_gdf.geometry.distance(geometry) <= tolerance]
        nearby_nodes = nearby.index.tolist()
        
        if len(nearby_nodes) > 1:
            duplicate_groups.append(nearby_nodes)
            processed.update(nearby_nodes)
    
    if not duplicate_groups:
        if verbose:
            print(f"✓ No duplicates found\\n")
        return G, node_gdf
    
    # Print what we found
    n_dups = sum(len(group) - 1 for group in duplicate_groups)
    if verbose:
        print(f"Found {len(duplicate_groups)} duplicate groups with {n_dups} duplicates:")
        for i, group in enumerate(duplicate_groups[:5]):
            print(f"  Group {i+1}: {group}")
        if len(duplicate_groups) > 5:
            print(f"  ... and {len(duplicate_groups) - 5} more groups")
    
    # Merge duplicates into graph
    G_clean = G.copy()
    nodes_to_remove = set()
    
    for group in duplicate_groups:
        representative = min(group)  # Keep node with lowest ID
        duplicates = [n for n in group if n != representative]
        
        # Redirect all edges from duplicates to representative
        for dup_node in duplicates:
            if dup_node not in G_clean.nodes():
                continue
            
            # Get all neighbors of the duplicate node
            for neighbor in list(G_clean.neighbors(dup_node)):
                # Copy edges to representative if they don't already exist
                for key, data in G_clean[dup_node][neighbor].items():
                    if not G_clean.has_edge(representative, neighbor):
                        G_clean.add_edge(representative, neighbor, **data)
                    if not G_clean.has_edge(neighbor, representative):
                        G_clean.add_edge(neighbor, representative, **data)
            
            nodes_to_remove.add(dup_node)
    
    # Remove duplicate nodes
    G_clean.remove_nodes_from(nodes_to_remove)
    
    # Update node GeoDataFrame
    node_gdf_clean = node_gdf[~node_gdf.index.isin(nodes_to_remove)].copy()
    
    if verbose:
        print(f"Result: {len(G_clean.nodes())} nodes (removed {len(nodes_to_remove)} duplicates)")
        print(f"Graph still has {len(list(nx.connected_components(G_clean)))} connected component(s)\\n")
    
    return G_clean, node_gdf_clean
"""

# ==============================================================================
# CELL 2: BASE GRAPH DEDUPLICATION
# ==============================================================================
"""
Find this code (around line 1480):
    print("Building base graph node GDF...")
    node_gdf_filtered = build_node_gdf(G_filtered, to_crs)

Replace with this entire block:
"""

CODE_BLOCK_2 = """
print("Building base graph node GDF...")
node_gdf_filtered = build_node_gdf(G_filtered, to_crs)
print(f"Base graph has {len(node_gdf_filtered)} nodes\\n")

# ============================
# DEDUPLICATE BASE GRAPH NODES
# ============================
print("Deduplicating base graph nodes...")
print(f"  Before: {len(G_filtered.nodes())} nodes")
G_filtered, node_gdf_filtered = remove_duplicate_nodes_simple(
    G_filtered, 
    node_gdf_filtered, 
    tolerance=1.0,  # Adjust if needed: 0.1 = strict, 5.0 = lenient
    verbose=True
)
print(f"  After: {len(G_filtered.nodes())} nodes")
"""

# ==============================================================================
# CELL 3: HAZARD GRAPH DEDUPLICATION
# ==============================================================================
"""
Find this code (around line 1670):
    # Build node GDF — excludes nodes made isolated by edge removal (degree = 0)
    node_gdf_hazard = build_node_gdf(G_hazard, to_crs)

Replace with this entire block:
"""

CODE_BLOCK_3 = """
# Build node GDF — excludes nodes made isolated by edge removal (degree = 0)
print("Building hazard graph node GDF...")
node_gdf_hazard = build_node_gdf(G_hazard, to_crs)
print(f"Hazard graph has {len(node_gdf_hazard)} nodes\\n")

# ============================
# DEDUPLICATE HAZARD GRAPH NODES
# ============================
print("Deduplicating hazard graph nodes...")
print(f"  Before: {len(G_hazard.nodes())} nodes")
G_hazard, node_gdf_hazard = remove_duplicate_nodes_simple(
    G_hazard,
    node_gdf_hazard,
    tolerance=1.0,  # Same tolerance as base graph
    verbose=True
)
print(f"  After: {len(G_hazard.nodes())} nodes")
"""

# ==============================================================================
# INSTRUCTIONS
# ==============================================================================
"""
HOW TO APPLY THESE CHANGES:

1. FIRST: Add the function definition (CODE_BLOCK_1)
   - Open your notebook
   - Find the imports section (after `tqdm.pandas()`)
   - Create a NEW CELL and paste the entire CODE_BLOCK_1
   - Run the cell

2. SECOND: Update base graph processing (CODE_BLOCK_2)
   - Find the line: "print("Building base graph node GDF...")"
   - This is around line 1480
   - Replace that section and what follows with CODE_BLOCK_2
   - Run the cell

3. THIRD: Update hazard graph processing (CODE_BLOCK_3)
   - Find the line: "# Build node GDF — excludes nodes made isolated..."
   - This is around line 1670
   - Replace that section and what follows with CODE_BLOCK_3
   - Run the cell

4. Run the rest of your analysis as normal!

EXPECTED OUTPUT:
  Searching for duplicate nodes within 1.0m...
  Found 150 duplicate groups with 350 duplicates:
    Group 1: [4878519, 4878672]
    Group 2: [4878520, 4878673]
    ... and 148 more groups
  Result: 449650 nodes (removed 350 duplicates)
  Graph still has 1 connected component(s)

If you see "✓ No duplicates found" - your graph is already clean.
"""


if __name__ == "__main__":
    print("COPY-PASTE CODE BLOCKS")
    print("=" * 70)
    print("\nCODE BLOCK 1 (Function Definition):")
    print("-" * 70)
    print(CODE_BLOCK_1)
    print("\n\nCODE BLOCK 2 (Base Graph):")
    print("-" * 70)
    print(CODE_BLOCK_2)
    print("\n\nCODE BLOCK 3 (Hazard Graph):")
    print("-" * 70)
    print(CODE_BLOCK_3)
