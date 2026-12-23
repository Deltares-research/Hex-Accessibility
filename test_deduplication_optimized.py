"""
Test script to verify the memory-efficient deduplication works.

Run this to test the new function before using it on your full dataset.
"""

import sys
import networkx as nx
import geopandas as gpd
from shapely.geometry import Point
import numpy as np

# Import the optimized function
from deduplicate_nodes_optimized import (
    remove_duplicate_nodes_spatial,
    remove_duplicate_nodes_chunked
)


def create_test_graph(n_nodes: int = 1000, duplicate_ratio: float = 0.1):
    """
    Create a test graph with some duplicate nodes.
    
    Parameters:
    -----------
    n_nodes : int
        Number of nodes to create
    duplicate_ratio : float
        Fraction of nodes that should be duplicates (0.0-1.0)
    """
    G = nx.MultiGraph()
    nodes_data = []
    
    # Create unique nodes
    n_unique = int(n_nodes * (1 - duplicate_ratio))
    for i in range(n_unique):
        x = np.random.uniform(0, 100)
        y = np.random.uniform(0, 100)
        G.add_node(i, geometry=Point(x, y))
        nodes_data.append({"node": i, "geometry": Point(x, y)})
    
    # Create duplicate nodes (at same locations as unique nodes)
    n_duplicates = n_nodes - n_unique
    for i in range(n_duplicates):
        # Pick a random existing node and add a duplicate nearby
        base_node = np.random.randint(0, n_unique)
        base_geom = nodes_data[base_node]["geometry"]
        
        # Add small offset to avoid being exactly the same
        offset_x = np.random.uniform(-0.0001, 0.0001)
        offset_y = np.random.uniform(-0.0001, 0.0001)
        dup_geom = Point(base_geom.x + offset_x, base_geom.y + offset_y)
        
        node_id = n_unique + i
        G.add_node(node_id, geometry=dup_geom)
        nodes_data.append({"node": node_id, "geometry": dup_geom})
    
    # Add some random edges
    for _ in range(n_nodes // 2):
        u = np.random.randint(0, n_nodes)
        v = np.random.randint(0, n_nodes)
        if u != v and not G.has_edge(u, v):
            G.add_edge(u, v, geometry=None)
    
    # Create GeoDataFrame
    node_gdf = gpd.GeoDataFrame(nodes_data, geometry="geometry", crs="EPSG:28992")
    node_gdf.set_index("node", inplace=True)
    
    return G, node_gdf


def test_spatial_indexing():
    """Test the spatial indexing function."""
    print("\n" + "="*70)
    print("TEST 1: Spatial Indexing (Recommended)")
    print("="*70)
    
    print("Creating test graph with 1000 nodes (10% duplicates)...")
    G, node_gdf = create_test_graph(n_nodes=1000, duplicate_ratio=0.1)
    
    print(f"Initial graph: {len(G.nodes())} nodes, {len(G.edges())} edges")
    
    try:
        G_clean, node_gdf_clean = remove_duplicate_nodes_spatial(
            G, node_gdf, tolerance=1.0, verbose=True
        )
        
        print(f"✓ SUCCESS")
        print(f"  Duplicates removed: {len(G.nodes()) - len(G_clean.nodes())}")
        print(f"  Final graph: {len(G_clean.nodes())} nodes, {len(G_clean.edges())} edges")
        return True
        
    except Exception as e:
        print(f"✗ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_chunked_processing():
    """Test the chunked processing function."""
    print("\n" + "="*70)
    print("TEST 2: Chunked Processing (Alternative)")
    print("="*70)
    
    print("Creating test graph with 1000 nodes (10% duplicates)...")
    G, node_gdf = create_test_graph(n_nodes=1000, duplicate_ratio=0.1)
    
    print(f"Initial graph: {len(G.nodes())} nodes, {len(G.edges())} edges")
    
    try:
        G_clean, node_gdf_clean = remove_duplicate_nodes_chunked(
            G, node_gdf, 
            tolerance=1.0,
            chunk_size=100,  # Small chunks for testing
            verbose=True
        )
        
        print(f"✓ SUCCESS")
        print(f"  Duplicates removed: {len(G.nodes()) - len(G_clean.nodes())}")
        print(f"  Final graph: {len(G_clean.nodes())} nodes, {len(G_clean.edges())} edges")
        return True
        
    except Exception as e:
        print(f"✗ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_memory_usage():
    """Compare memory usage of spatial indexing vs naive approach."""
    print("\n" + "="*70)
    print("TEST 3: Memory Usage Comparison")
    print("="*70)
    
    sizes = [100, 500, 1000]
    
    print("Node Count | Approx Memory (Spatial) | Approx Memory (Naive)")
    print("-" * 60)
    
    for size in sizes:
        # Rough estimate: naive approach creates distance array for each node
        # Spatial index only creates for nearby candidates
        approx_naive = (size * size * 8) / (1024 ** 2)  # MB (float64 = 8 bytes)
        approx_spatial = (size * 100 * 8) / (1024 ** 2)  # MB (avg 100 candidates)
        
        print(f"{size:10d} | {approx_spatial:22.2f} MB | {approx_naive:19.2f} MB")
    
    print("\nNote: Naive approach creates one distance array per node!")
    print("      For 710K nodes, this would be ~5.68 MB × 710K = impossible!")


def test_correctness():
    """Verify that spatial and chunked methods produce same results."""
    print("\n" + "="*70)
    print("TEST 4: Correctness (Both methods produce same results)")
    print("="*70)
    
    print("Creating test graph...")
    G, node_gdf = create_test_graph(n_nodes=500, duplicate_ratio=0.15)
    
    print(f"Original: {len(G.nodes())} nodes")
    
    # Method 1: Spatial indexing
    print("\nRunning spatial indexing...")
    G1, gdf1 = remove_duplicate_nodes_spatial(
        G.copy(), node_gdf.copy(), tolerance=1.0, verbose=False
    )
    nodes1 = set(G1.nodes())
    n_removed1 = len(G.nodes()) - len(G1.nodes())
    
    # Method 2: Chunked
    print("Running chunked processing...")
    G2, gdf2 = remove_duplicate_nodes_chunked(
        G.copy(), node_gdf.copy(), tolerance=1.0, chunk_size=50, verbose=False
    )
    nodes2 = set(G2.nodes())
    n_removed2 = len(G.nodes()) - len(G2.nodes())
    
    # Compare results
    if nodes1 == nodes2 and n_removed1 == n_removed2:
        print(f"✓ SUCCESS: Both methods produce identical results")
        print(f"  Nodes removed: {n_removed1}")
        print(f"  Remaining nodes: {len(nodes1)}")
        return True
    else:
        print(f"✗ FAILED: Methods produced different results")
        print(f"  Spatial: removed {n_removed1}, kept {len(nodes1)}")
        print(f"  Chunked: removed {n_removed2}, kept {len(nodes2)}")
        return False


if __name__ == "__main__":
    print("\n")
    print("╔" + "="*68 + "╗")
    print("║" + " "*68 + "║")
    print("║" + "  MEMORY-EFFICIENT DEDUPLICATION - TEST SUITE".center(68) + "║")
    print("║" + " "*68 + "║")
    print("╚" + "="*68 + "╝")
    
    results = []
    
    # Run tests
    results.append(("Spatial Indexing", test_spatial_indexing()))
    results.append(("Chunked Processing", test_chunked_processing()))
    results.append(("Correctness", test_correctness()))
    
    test_memory_usage()
    
    # Summary
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    
    for test_name, passed in results:
        status = "✓ PASSED" if passed else "✗ FAILED"
        print(f"{test_name:30s} {status}")
    
    all_passed = all(result[1] for result in results)
    
    if all_passed:
        print("\n✓ All tests passed! You can safely use the optimized function.")
        print("\nNext steps:")
        print("1. Copy deduplicate_nodes_optimized.py to your project")
        print("2. Update your notebook to use remove_duplicate_nodes_spatial()")
        print("3. Run your 710K node deduplication")
        sys.exit(0)
    else:
        print("\n✗ Some tests failed. Check the error messages above.")
        sys.exit(1)
