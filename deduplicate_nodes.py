"""
Utilities to detect and remove duplicate nodes in road networks.

Duplicate nodes (nodes at the exact same location) cause:
1. Ambiguous nearest-node assignments
2. Wasted computation
3. Incorrect accessibility calculations when centroid picks one of several equivalent nodes

This module provides functions to identify and merge duplicate nodes while preserving
graph connectivity and attributes.
"""

import networkx as nx
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point
from typing import Dict, List, Tuple
import numpy as np


def find_duplicate_nodes(
    node_gdf: gpd.GeoDataFrame,
    tolerance: float = 1e-9
) -> List[List[int]]:
    """
    Find groups of nodes at the same location (within tolerance).
    
    Parameters:
    -----------
    node_gdf : gpd.GeoDataFrame
        GeoDataFrame with node IDs as index and geometry column
    tolerance : float
        Maximum distance to consider as "duplicate" (in CRS units, typically meters)
    
    Returns:
    --------
    List[List[int]]
        List of node ID groups where each group contains duplicate nodes.
        Groups with single nodes are NOT included.
    
    Example:
    --------
    >>> duplicates = find_duplicate_nodes(node_gdf, tolerance=1.0)
    >>> for group in duplicates:
    ...     print(f"Nodes {group} are at the same location")
    """
    duplicate_groups = []
    processed = set()
    
    for idx, (node_id, row) in enumerate(node_gdf.iterrows()):
        if node_id in processed:
            continue
            
        geometry = row.geometry
        # Find all nodes within tolerance
        nearby = node_gdf[node_gdf.geometry.distance(geometry) <= tolerance]
        nearby_nodes = nearby.index.tolist()
        
        if len(nearby_nodes) > 1:
            duplicate_groups.append(nearby_nodes)
            processed.update(nearby_nodes)
    
    return duplicate_groups


def merge_duplicate_nodes(
    G: nx.MultiGraph,
    duplicate_groups: List[List[int]],
    keep_strategy: str = "first"
) -> Tuple[nx.MultiGraph, Dict[int, int]]:
    """
    Merge duplicate nodes in a graph, keeping one representative and updating edges.
    
    Parameters:
    -----------
    G : nx.MultiGraph
        Input graph with duplicate nodes
    duplicate_groups : List[List[int]]
        List of node ID groups that are duplicates
    keep_strategy : str
        Which node to keep:
        - "first": Keep the first node in each group
        - "lowest": Keep the node with lowest ID
        - "highest": Keep the node with highest ID
        - "degree": Keep the node with highest degree
    
    Returns:
    --------
    Tuple[nx.MultiGraph, Dict[int, int]]
        - Merged graph with duplicates removed
        - Mapping dict: {old_node_id: representative_node_id}
    
    Example:
    --------
    >>> G_merged, node_mapping = merge_duplicate_nodes(G, duplicate_groups)
    >>> print(f"Merged {len(node_mapping)} nodes")
    >>> print(f"Representative mapping: {node_mapping}")
    """
    G_merged = G.copy()
    node_mapping = {}
    
    for group in duplicate_groups:
        # Determine which node to keep
        if keep_strategy == "first":
            representative = group[0]
        elif keep_strategy == "lowest":
            representative = min(group)
        elif keep_strategy == "highest":
            representative = max(group)
        elif keep_strategy == "degree":
            representative = max(group, key=lambda n: G_merged.degree(n))
        else:
            raise ValueError(f"Unknown keep_strategy: {keep_strategy}")
        
        duplicates_to_remove = [n for n in group if n != representative]
        
        # Redirect all edges from duplicates to representative
        for dup_node in duplicates_to_remove:
            if dup_node not in G_merged.nodes():
                continue
                
            # Get all edges connected to the duplicate node
            edges_to_add = []
            
            # Incoming edges (u -> dup_node)
            for u in list(G_merged.predecessors(dup_node)) if isinstance(G_merged, nx.DiGraph) else list(G_merged.neighbors(dup_node)):
                for key, data in G_merged[u].get(dup_node, {}).items() if isinstance(G_merged, nx.MultiGraph) else [(None, G_merged[u][dup_node])]:
                    edge_data = data if isinstance(G_merged, nx.MultiGraph) else G_merged[u][dup_node]
                    # Only add if edge doesn't already exist between u and representative
                    if not G_merged.has_edge(u, representative) or not any(
                        (key, edge_data) for key, edge_data in G_merged[u][representative].items()
                        if edge_data == data
                    ):
                        edges_to_add.append((u, representative, edge_data.copy() if isinstance(edge_data, dict) else edge_data))
            
            # Outgoing edges (dup_node -> v)
            for v in list(G_merged.successors(dup_node)) if isinstance(G_merged, nx.DiGraph) else list(G_merged.neighbors(dup_node)):
                if v == u:  # Skip if already processed above
                    continue
                for key, data in G_merged[dup_node].get(v, {}).items() if isinstance(G_merged, nx.MultiGraph) else [(None, G_merged[dup_node][v])]:
                    edge_data = data if isinstance(G_merged, nx.MultiGraph) else G_merged[dup_node][v]
                    if not G_merged.has_edge(representative, v) or not any(
                        (key, edge_data) for key, edge_data in G_merged[representative][v].items()
                        if edge_data == data
                    ):
                        edges_to_add.append((representative, v, edge_data.copy() if isinstance(edge_data, dict) else edge_data))
            
            # Add the edges
            for u, v, edge_data in edges_to_add:
                G_merged.add_edge(u, v, **edge_data)
            
            # Remove the duplicate node
            G_merged.remove_node(dup_node)
            node_mapping[dup_node] = representative
    
    return G_merged, node_mapping


def remove_duplicate_nodes(
    G: nx.MultiGraph,
    node_gdf: gpd.GeoDataFrame,
    tolerance: float = 1e-9,
    keep_strategy: str = "lowest",
    verbose: bool = True
) -> Tuple[nx.MultiGraph, gpd.GeoDataFrame, Dict[int, int]]:
    """
    Complete pipeline: find and remove duplicate nodes from a graph.
    
    Parameters:
    -----------
    G : nx.MultiGraph
        Input road network graph
    node_gdf : gpd.GeoDataFrame
        GeoDataFrame of nodes (must have node IDs as index)
    tolerance : float
        Maximum distance to consider as "duplicate" (in CRS units, typically meters)
    keep_strategy : str
        Which node to keep when merging duplicates
    verbose : bool
        Print summary statistics
    
    Returns:
    --------
    Tuple[nx.MultiGraph, gpd.GeoDataFrame, Dict[int, int]]
        - Cleaned graph
        - Updated node GeoDataFrame (duplicates removed)
        - Mapping of removed nodes to their representative
    
    Example:
    --------
    >>> from shapely.geometry import Point
    >>> # Create sample graph with duplicate nodes
    >>> G = nx.MultiGraph()
    >>> G.add_node(1, geometry=Point(0, 0))
    >>> G.add_node(2, geometry=Point(0, 0))  # Duplicate of node 1
    >>> G.add_node(3, geometry=Point(10, 10))
    >>> G.add_edge(1, 3, geometry=...)
    >>> G.add_edge(2, 3, geometry=...)
    >>> 
    >>> # Build node GDF
    >>> nodes = [{"node": n, "geometry": G.nodes[n]["geometry"]} for n in G.nodes()]
    >>> node_gdf = gpd.GeoDataFrame(nodes, geometry="geometry", crs="EPSG:28992")
    >>> node_gdf.set_index("node", inplace=True)
    >>> 
    >>> # Remove duplicates
    >>> G_clean, nodes_clean, mapping = remove_duplicate_nodes(G, node_gdf, tolerance=1.0)
    >>> print(f"Removed {len(mapping)} duplicate nodes")
    """
    if verbose:
        print(f"\n{'='*60}")
        print("NODE DEDUPLICATION")
        print(f"{'='*60}")
        print(f"Input: {len(G.nodes())} nodes, {len(G.edges())} edges")
        print(f"Searching for duplicates within {tolerance} units...")
    
    # Find duplicates
    duplicate_groups = find_duplicate_nodes(node_gdf, tolerance=tolerance)
    
    if not duplicate_groups:
        if verbose:
            print("✓ No duplicate nodes found")
        return G, node_gdf, {}
    
    n_duplicates = sum(len(group) - 1 for group in duplicate_groups)
    if verbose:
        print(f"Found {len(duplicate_groups)} duplicate groups containing {n_duplicates} duplicate nodes:")
        for group in duplicate_groups[:10]:  # Show first 10
            print(f"  {group}")
        if len(duplicate_groups) > 10:
            print(f"  ... and {len(duplicate_groups) - 10} more groups")
    
    # Merge duplicates
    G_cleaned, node_mapping = merge_duplicate_nodes(G, duplicate_groups, keep_strategy=keep_strategy)
    
    # Update node GDF
    nodes_to_remove = list(node_mapping.keys())
    node_gdf_cleaned = node_gdf[~node_gdf.index.isin(nodes_to_remove)].copy()
    
    if verbose:
        print(f"\nResult: {len(G_cleaned.nodes())} nodes, {len(G_cleaned.edges())} edges")
        print(f"Removed {len(node_mapping)} nodes")
        print(f"Graph still connected: {nx.is_connected(G_cleaned) if isinstance(G_cleaned, nx.Graph) else 'N/A (directed)'}")
        print(f"{'='*60}\n")
    
    return G_cleaned, node_gdf_cleaned, node_mapping


def update_node_mapping(
    grid: gpd.GeoDataFrame,
    node_col: str,
    node_mapping: Dict[int, int]
) -> gpd.GeoDataFrame:
    """
    Update grid assignments to reflect merged duplicate nodes.
    
    If a grid cell was assigned to a removed node, update it to the representative.
    
    Parameters:
    -----------
    grid : gpd.GeoDataFrame
        Grid with node assignments
    node_col : str
        Column name containing node assignments (e.g., "nearest_node", "nearest_node_hazard")
    node_mapping : Dict[int, int]
        Mapping from removed nodes to representatives
    
    Returns:
    --------
    gpd.GeoDataFrame
        Updated grid with assignments pointing to representative nodes
    """
    grid_updated = grid.copy()
    
    # Update node assignments
    for old_node, representative_node in node_mapping.items():
        mask = grid_updated[node_col] == old_node
        if mask.any():
            grid_updated.loc[mask, node_col] = representative_node
    
    return grid_updated


# ============================================================================
# Testing and Demonstration
# ============================================================================

def demo_remove_duplicates():
    """
    Demonstrate duplicate node removal on a simple test graph.
    """
    print("\nDEMO: Removing Duplicate Nodes")
    print("="*60)
    
    # Create a simple graph with duplicate nodes
    G = nx.MultiGraph()
    
    # Add nodes at same locations (duplicates)
    G.add_node(1, geometry=Point(0, 0))
    G.add_node(2, geometry=Point(0, 0))      # Duplicate of node 1
    G.add_node(3, geometry=Point(10, 10))
    G.add_node(4, geometry=Point(10, 10))    # Duplicate of node 3
    G.add_node(5, geometry=Point(20, 20))
    
    # Add edges
    G.add_edge(1, 3, geometry=None)
    G.add_edge(2, 3, geometry=None)  # From duplicate 2
    G.add_edge(3, 5, geometry=None)
    G.add_edge(4, 5, geometry=None)  # From duplicate 4
    
    # Build node GDF
    nodes_data = [
        {"node": n, "geometry": G.nodes[n]["geometry"]}
        for n in G.nodes()
    ]
    node_gdf = gpd.GeoDataFrame(nodes_data, geometry="geometry", crs="EPSG:28992")
    node_gdf.set_index("node", inplace=True)
    
    print(f"Before: {len(G.nodes())} nodes, {len(G.edges())} edges")
    print(f"Edges: {list(G.edges())}\n")
    
    # Remove duplicates
    G_clean, node_gdf_clean, mapping = remove_duplicate_nodes(
        G, node_gdf, tolerance=1.0, verbose=True
    )
    
    print(f"After: {len(G_clean.nodes())} nodes, {len(G_clean.edges())} edges")
    print(f"Edges: {list(G_clean.edges())}")
    print(f"Node mapping: {mapping}")


if __name__ == "__main__":
    demo_remove_duplicates()
