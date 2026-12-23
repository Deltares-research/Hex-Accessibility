"""
Simplified deduplication function to add directly to your notebook.
Copy the remove_duplicate_nodes_simple function into a cell in your notebook.
"""

import networkx as nx
import geopandas as gpd
from typing import Dict, List, Tuple


def remove_duplicate_nodes_simple(
    G: nx.MultiGraph,
    node_gdf: gpd.GeoDataFrame,
    tolerance: float = 1.0
) -> Tuple[nx.MultiGraph, gpd.GeoDataFrame]:
    """
    Remove duplicate nodes (nodes at same location) from graph and node GDF.
    
    Usage in notebook:
    ```
    # After: node_gdf_filtered = build_node_gdf(G_filtered, to_crs)
    
    print(f"Before dedup: {len(G_filtered.nodes())} nodes")
    G_filtered, node_gdf_filtered = remove_duplicate_nodes_simple(G_filtered, node_gdf_filtered, tolerance=1.0)
    print(f"After dedup: {len(G_filtered.nodes())} nodes")
    ```
    
    Parameters:
    -----------
    G : nx.MultiGraph
        Road network graph
    node_gdf : gpd.GeoDataFrame
        GeoDataFrame of nodes (node IDs as index)
    tolerance : float
        Max distance to consider as duplicate (meters)
    
    Returns:
    --------
    G_clean : nx.MultiGraph
        Graph with duplicates merged
    node_gdf_clean : gpd.GeoDataFrame
        Updated node GDF
    """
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
        print(f"✓ No duplicates found (tolerance={tolerance}m)")
        return G, node_gdf
    
    # Print what we found
    n_dups = sum(len(group) - 1 for group in duplicate_groups)
    print(f"Found {len(duplicate_groups)} duplicate groups with {n_dups} total duplicates:")
    for group in duplicate_groups[:5]:
        print(f"  Nodes {group}")
    if len(duplicate_groups) > 5:
        print(f"  ... and {len(duplicate_groups) - 5} more groups")
    
    # Merge duplicates
    G_clean = G.copy()
    nodes_to_remove = set()
    
    for group in duplicate_groups:
        representative = min(group)  # Keep lowest ID
        duplicates = [n for n in group if n != representative]
        
        # Redirect edges from duplicates to representative
        for dup_node in duplicates:
            if dup_node not in G_clean.nodes():
                continue
            
            # Get all neighbors of duplicate node
            for neighbor in list(G_clean.neighbors(dup_node)):
                # Copy edges to representative if they don't exist
                for key, data in G_clean[dup_node][neighbor].items():
                    if not G_clean.has_edge(representative, neighbor):
                        G_clean.add_edge(representative, neighbor, **data)
                    # Also handle reverse direction for undirected graphs
                    if not G_clean.has_edge(neighbor, representative):
                        G_clean.add_edge(neighbor, representative, **data)
            
            nodes_to_remove.add(dup_node)
    
    # Remove duplicate nodes
    G_clean.remove_nodes_from(nodes_to_remove)
    
    # Update node GDF
    node_gdf_clean = node_gdf[~node_gdf.index.isin(nodes_to_remove)].copy()
    
    print(f"Result: {len(G_clean.nodes())} nodes, {len(G_clean.edges())} edges")
    print(f"Removed {len(nodes_to_remove)} duplicate nodes\n")
    
    return G_clean, node_gdf_clean


# Example usage for testing:
if __name__ == "__main__":
    from shapely.geometry import Point
    
    # Create test graph with duplicates
    G = nx.MultiGraph()
    G.add_node(1, geometry=Point(0, 0))
    G.add_node(2, geometry=Point(0.0001, 0.0001))  # Very close duplicate
    G.add_node(3, geometry=Point(10, 10))
    G.add_edge(1, 3)
    G.add_edge(2, 3)
    
    nodes_data = [
        {"node": n, "geometry": G.nodes[n]["geometry"]}
        for n in G.nodes()
    ]
    node_gdf = gpd.GeoDataFrame(nodes_data, geometry="geometry", crs="EPSG:28992")
    node_gdf.set_index("node", inplace=True)
    
    print(f"Before: {len(G.nodes())} nodes, {list(G.edges())}")
    
    G_clean, node_gdf_clean = remove_duplicate_nodes_simple(G, node_gdf, tolerance=1.0)
    
    print(f"After: {len(G_clean.nodes())} nodes, {list(G_clean.edges())}")
