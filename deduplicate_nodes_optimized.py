"""
Memory-efficient deduplication function using spatial indexing (R-tree).

This module replaces the naive distance-based approach with efficient spatial indexing
to handle large datasets (710K+ nodes) without memory exhaustion.

Key improvements:
1. Uses GeoDataFrame's STRtree spatial index for efficient neighbor lookup
2. Processes distances only for nearby geometries, not all pairs
3. Avoids creating large intermediate arrays
"""

import math
from typing import Tuple

import geopandas as gpd
import networkx as nx
import numpy as np
from shapely.strtree import STRtree
from tqdm.auto import tqdm


def remove_duplicate_nodes_spatial(
    G: nx.MultiGraph,
    node_gdf: gpd.GeoDataFrame,
    tolerance: float = 1.0,
    verbose: bool = True
) -> Tuple[nx.MultiGraph, gpd.GeoDataFrame]:
    """
    Remove duplicate nodes using spatial indexing (R-tree) for memory efficiency.
    
    This function uses GeoDataFrame's built-in spatial index to efficiently find
    nearby nodes without computing all pairwise distances.
    
    Usage in notebook:
    ```python
    from deduplicate_nodes_optimized import remove_duplicate_nodes_spatial
    
    print(f"Before dedup: {len(G_filtered.nodes())} nodes")
    G_filtered, node_gdf_filtered = remove_duplicate_nodes_spatial(
        G_filtered, node_gdf_filtered, tolerance=1.0, verbose=True
    )
    print(f"After dedup: {len(G_filtered.nodes())} nodes")
    ```
    
    Parameters:
    -----------
    G : nx.MultiGraph
        Road network graph
    node_gdf : gpd.GeoDataFrame
        GeoDataFrame of nodes (node IDs in the "node" column, or as index)
    tolerance : float
        Max distance to consider as duplicate (projected CRS units)
    verbose : bool
        Print progress information
    
    Returns:
    --------
    G_clean : nx.MultiGraph
        Graph with duplicates merged
    node_gdf_clean : gpd.GeoDataFrame
        Updated node GDF
    """
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("tolerance must be a finite non-negative distance")
    if node_gdf.empty:
        return G, node_gdf

    node_ids = node_gdf["node"] if "node" in node_gdf.columns else node_gdf.index
    if not node_ids.is_unique:
        raise ValueError("node IDs must be unique")
    if any(node not in G for node in node_ids):
        raise ValueError("node GeoDataFrame contains IDs absent from the graph")

    if verbose:
        print("Building node spatial index...")
    geometries = node_gdf.geometry.to_numpy()
    tree = STRtree(geometries)
    processed = np.zeros(len(node_gdf), dtype=bool)
    node_ids = list(node_ids)
    mapping = {}
    group_count = 0

    if verbose:
        print(f"Searching {len(node_gdf)} nodes within {tolerance} CRS units...")

    for position, geometry in enumerate(
        tqdm(geometries, desc="Finding duplicate nodes", disable=not verbose)
    ):
        if processed[position] or geometry is None or geometry.is_empty:
            continue
        nearby = tree.query(geometry, predicate="dwithin", distance=tolerance)
        nearby = nearby[~processed[nearby]]
        if len(nearby) < 2:
            continue
        processed[nearby] = True
        group = [node_ids[index] for index in nearby]
        representative = min(group)
        mapping.update((node, representative) for node in group if node != representative)
        group_count += 1

    if not mapping:
        if verbose:
            print("No duplicate nodes found.")
        return G, node_gdf

    # Relabeling preserves parallel edges, including edges between merged nodes.
    if verbose:
        print(f"Merging {len(mapping)} duplicate nodes and copying the graph...")
    G_clean = nx.relabel_nodes(G, mapping, copy=True)
    for representative in set(mapping.values()):
        G_clean.nodes[representative].clear()
        G_clean.nodes[representative].update(G.nodes[representative])
    keep = [node not in mapping for node in node_ids]
    node_gdf_clean = node_gdf.loc[keep].copy()
    if verbose:
        print(f"Merged {len(mapping)} nodes in {group_count} groups.")
        print(f"Result: {len(G_clean)} nodes, {G_clean.number_of_edges()} edges")
    return G_clean, node_gdf_clean


def remove_duplicate_nodes_chunked(
    G: nx.MultiGraph,
    node_gdf: gpd.GeoDataFrame,
    tolerance: float = 1.0,
    chunk_size: int = 10000,
    verbose: bool = True
) -> Tuple[nx.MultiGraph, gpd.GeoDataFrame]:
    """
    Alternative: Remove duplicates by processing nodes in chunks.
    
    Useful if spatial index still uses too much memory.
    
    Parameters:
    -----------
    G : nx.MultiGraph
        Road network graph
    node_gdf : gpd.GeoDataFrame
        GeoDataFrame of nodes
    tolerance : float
        Max distance to consider as duplicate
    chunk_size : int
        Number of nodes to process at once
    verbose : bool
        Print progress
    
    Returns:
    --------
    G_clean : nx.MultiGraph
        Graph with duplicates merged
    node_gdf_clean : gpd.GeoDataFrame
        Updated node GDF
    """
    if verbose:
        print(f"\n{'='*70}")
        print("NODE DEDUPLICATION (Chunked Processing)")
        print(f"{'='*70}")
        print(f"Input: {len(G.nodes())} nodes, {len(G.edges())} edges")
        print(f"Processing in chunks of {chunk_size}...")
    
    duplicate_groups = []
    processed = set()
    
    # Process in chunks to avoid memory issues
    for chunk_start in range(0, len(node_gdf), chunk_size):
        chunk_end = min(chunk_start + chunk_size, len(node_gdf))
        chunk = node_gdf.iloc[chunk_start:chunk_end]
        
        if verbose:
            print(f"  Chunk {chunk_start}-{chunk_end}...")
        
        for node_id, row in chunk.iterrows():
            if node_id in processed:
                continue
            
            geometry = row.geometry
            
            # Compare with all nodes (but only compute distances)
            distances = node_gdf.geometry.distance(geometry)
            nearby_mask = distances <= tolerance
            nearby_nodes = node_gdf[nearby_mask].index.tolist()
            
            if len(nearby_nodes) > 1:
                duplicate_groups.append(nearby_nodes)
                processed.update(nearby_nodes)
    
    if not duplicate_groups:
        if verbose:
            print(f"✓ No duplicates found (tolerance={tolerance}m)")
            print(f"{'='*70}\n")
        return G, node_gdf
    
    # Merge duplicates (same as above)
    n_dups = sum(len(group) - 1 for group in duplicate_groups)
    if verbose:
        print(f"\nFound {len(duplicate_groups)} groups with {n_dups} duplicates")
        print(f"Merging...")
    
    G_clean = G.copy()
    nodes_to_remove = set()
    
    for group in duplicate_groups:
        representative = min(group)
        duplicates = [n for n in group if n != representative]
        
        for dup_node in duplicates:
            if dup_node not in G_clean.nodes():
                continue
            
            for neighbor in list(G_clean.neighbors(dup_node)):
                for key, data in G_clean[dup_node][neighbor].items():
                    if not G_clean.has_edge(representative, neighbor):
                        G_clean.add_edge(representative, neighbor, **data)
                    if not G_clean.has_edge(neighbor, representative):
                        G_clean.add_edge(neighbor, representative, **data)
            
            nodes_to_remove.add(dup_node)
    
    G_clean.remove_nodes_from(nodes_to_remove)
    node_gdf_clean = node_gdf[~node_gdf.index.isin(nodes_to_remove)].copy()
    
    if verbose:
        print(f"\n{'='*70}")
        print(f"Result: {len(G_clean.nodes())} nodes, {len(G_clean.edges())} edges")
        print(f"Removed {len(nodes_to_remove)} duplicate nodes")
        print(f"{'='*70}\n")
    
    return G_clean, node_gdf_clean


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
    
    print(f"Before: {len(G.nodes())} nodes")
    
    G_clean, node_gdf_clean = remove_duplicate_nodes_spatial(G, node_gdf, tolerance=1.0)
    
    print(f"After: {len(G_clean.nodes())} nodes")
