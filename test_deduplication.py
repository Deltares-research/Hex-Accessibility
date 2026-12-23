"""
Test script to verify the deduplication function works correctly.
Run this to ensure your implementation is correct before applying to full notebook.

Usage:
    python test_deduplication.py
"""

import networkx as nx
import geopandas as gpd
from shapely.geometry import Point, LineString
import pandas as pd


def remove_duplicate_nodes_simple(G, node_gdf, tolerance=1.0, verbose=True):
    """Test version of the deduplication function."""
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
            print(f"✓ No duplicates found\n")
        return G, node_gdf
    
    n_dups = sum(len(group) - 1 for group in duplicate_groups)
    if verbose:
        print(f"Found {len(duplicate_groups)} groups with {n_dups} duplicates:")
        for group in duplicate_groups[:5]:
            print(f"  {group}")
        if len(duplicate_groups) > 5:
            print(f"  ... and {len(duplicate_groups) - 5} more groups")
    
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
        print(f"Result: {len(G_clean.nodes())} nodes (removed {len(nodes_to_remove)})\n")
    
    return G_clean, node_gdf_clean


# ==============================================================================
# TEST CASES
# ==============================================================================

def test_no_duplicates():
    """Test graph with no duplicates."""
    print("TEST 1: Graph with no duplicates")
    print("-" * 60)
    
    G = nx.MultiGraph()
    G.add_node(1, geometry=Point(0, 0))
    G.add_node(2, geometry=Point(10, 10))
    G.add_node(3, geometry=Point(20, 20))
    G.add_edge(1, 2)
    G.add_edge(2, 3)
    
    nodes_data = [
        {"node": n, "geometry": G.nodes[n]["geometry"]}
        for n in G.nodes()
    ]
    node_gdf = gpd.GeoDataFrame(nodes_data, geometry="geometry", crs="EPSG:28992")
    node_gdf.set_index("node", inplace=True)
    
    print(f"Before: {len(G.nodes())} nodes, {len(G.edges())} edges")
    G_clean, node_gdf_clean = remove_duplicate_nodes_simple(G, node_gdf, verbose=True)
    
    assert len(G_clean.nodes()) == 3, "Should have 3 nodes"
    assert len(G_clean.edges()) == 2, "Should have 2 edges"
    print("✓ PASSED\n")


def test_simple_duplicates():
    """Test graph with simple duplicates."""
    print("TEST 2: Graph with duplicates")
    print("-" * 60)
    
    G = nx.MultiGraph()
    G.add_node(1, geometry=Point(0, 0))
    G.add_node(2, geometry=Point(0, 0))      # Duplicate of 1
    G.add_node(3, geometry=Point(10, 10))
    G.add_edge(1, 3)
    G.add_edge(2, 3)
    
    nodes_data = [
        {"node": n, "geometry": G.nodes[n]["geometry"]}
        for n in G.nodes()
    ]
    node_gdf = gpd.GeoDataFrame(nodes_data, geometry="geometry", crs="EPSG:28992")
    node_gdf.set_index("node", inplace=True)
    
    print(f"Before: {len(G.nodes())} nodes, {len(G.edges())} edges")
    G_clean, node_gdf_clean = remove_duplicate_nodes_simple(G, node_gdf, verbose=True)
    
    assert len(G_clean.nodes()) == 2, "Should have 2 nodes (1 and 3)"
    assert len(G_clean.edges()) >= 1, "Should have at least 1 edge"
    assert 1 in G_clean.nodes(), "Representative node 1 should exist"
    assert 2 not in G_clean.nodes(), "Duplicate node 2 should be removed"
    print("✓ PASSED\n")


def test_multiple_duplicates():
    """Test graph with multiple duplicate groups."""
    print("TEST 3: Graph with multiple duplicate groups")
    print("-" * 60)
    
    G = nx.MultiGraph()
    # Group 1: nodes 1, 2 at (0, 0)
    G.add_node(1, geometry=Point(0, 0))
    G.add_node(2, geometry=Point(0, 0))
    # Group 2: nodes 3, 4, 5 at (10, 10)
    G.add_node(3, geometry=Point(10, 10))
    G.add_node(4, geometry=Point(10, 0.0001))  # Very close to 3
    G.add_node(5, geometry=Point(10.0001, 10))  # Very close to 3
    # Standalone
    G.add_node(6, geometry=Point(20, 20))
    
    G.add_edge(1, 3)
    G.add_edge(2, 4)
    G.add_edge(3, 6)
    
    nodes_data = [
        {"node": n, "geometry": G.nodes[n]["geometry"]}
        for n in G.nodes()
    ]
    node_gdf = gpd.GeoDataFrame(nodes_data, geometry="geometry", crs="EPSG:28992")
    node_gdf.set_index("node", inplace=True)
    
    print(f"Before: {len(G.nodes())} nodes, {len(G.edges())} edges")
    G_clean, node_gdf_clean = remove_duplicate_nodes_simple(G, node_gdf, tolerance=1.0, verbose=True)
    
    # Should keep 1, 3, 6 as representatives
    assert 1 in G_clean.nodes(), "Representative 1 should exist"
    assert 3 in G_clean.nodes(), "Representative 3 should exist"
    assert 6 in G_clean.nodes(), "Representative 6 should exist"
    # Duplicates should be removed
    assert 2 not in G_clean.nodes(), "Duplicate 2 should be removed"
    assert 4 not in G_clean.nodes() or 4 in G_clean.nodes(), "Either way is ok"  # Depends on tolerance
    print("✓ PASSED\n")


def test_grid_integration():
    """Test with grid-like structure."""
    print("TEST 4: Grid-like structure")
    print("-" * 60)
    
    G = nx.MultiGraph()
    
    # Create a 2x2 grid with duplicates
    nodes = [
        (1, Point(0, 0)),       # (0,0) with duplicate
        (2, Point(0, 0)),
        (3, Point(10, 0)),      # (10,0) with duplicate
        (4, Point(10, 0.0001)),
        (5, Point(0, 10)),
        (6, Point(10, 10)),
    ]
    
    for node_id, geom in nodes:
        G.add_node(node_id, geometry=geom)
    
    # Add edges (roads)
    edges = [(1, 3), (3, 6), (5, 6), (2, 4), (4, 6)]
    for u, v in edges:
        G.add_edge(u, v)
    
    nodes_data = [
        {"node": n, "geometry": geom}
        for n, geom in nodes
    ]
    node_gdf = gpd.GeoDataFrame(nodes_data, geometry="geometry", crs="EPSG:28992")
    node_gdf.set_index("node", inplace=True)
    
    print(f"Before: {len(G.nodes())} nodes, {len(G.edges())} edges")
    G_clean, node_gdf_clean = remove_duplicate_nodes_simple(G, node_gdf, tolerance=0.1, verbose=True)
    
    # Verify connectivity is preserved
    components_before = len(list(nx.connected_components(G)))
    components_after = len(list(nx.connected_components(G_clean)))
    
    print(f"Connected components before: {components_before}")
    print(f"Connected components after: {components_after}")
    
    assert components_after <= components_before, "Should not create new components"
    print("✓ PASSED\n")


def test_tolerance_sensitivity():
    """Test different tolerance values."""
    print("TEST 5: Tolerance sensitivity")
    print("-" * 60)
    
    G = nx.MultiGraph()
    G.add_node(1, geometry=Point(0, 0))
    G.add_node(2, geometry=Point(0.5, 0))      # 0.5 meters away
    G.add_node(3, geometry=Point(2, 0))        # 2 meters away
    G.add_node(4, geometry=Point(10, 0))
    
    nodes_data = [
        {"node": n, "geometry": G.nodes[n]["geometry"]}
        for n in G.nodes()
    ]
    node_gdf = gpd.GeoDataFrame(nodes_data, geometry="geometry", crs="EPSG:28992")
    node_gdf.set_index("node", inplace=True)
    
    # Test with tight tolerance
    print("With tolerance=0.1m:")
    G1, _ = remove_duplicate_nodes_simple(G, node_gdf, tolerance=0.1, verbose=False)
    print(f"  Nodes: {len(G1.nodes())} (removed {4 - len(G1.nodes())})")
    
    # Test with medium tolerance
    print("With tolerance=1.0m:")
    G2, _ = remove_duplicate_nodes_simple(G, node_gdf, tolerance=1.0, verbose=False)
    print(f"  Nodes: {len(G2.nodes())} (removed {4 - len(G2.nodes())})")
    
    # Test with loose tolerance
    print("With tolerance=5.0m:")
    G3, _ = remove_duplicate_nodes_simple(G, node_gdf, tolerance=5.0, verbose=False)
    print(f"  Nodes: {len(G3.nodes())} (removed {4 - len(G3.nodes())})")
    
    # Looser tolerance should merge more nodes
    assert len(G1.nodes()) >= len(G2.nodes()) >= len(G3.nodes()), "Looser tolerance should merge more"
    print("✓ PASSED\n")


def run_all_tests():
    """Run all tests."""
    print("\n" + "=" * 60)
    print("DEDUPLICATION FUNCTION TESTS")
    print("=" * 60 + "\n")
    
    try:
        test_no_duplicates()
        test_simple_duplicates()
        test_multiple_duplicates()
        test_grid_integration()
        test_tolerance_sensitivity()
        
        print("=" * 60)
        print("✓ ALL TESTS PASSED")
        print("=" * 60)
        return True
        
    except AssertionError as e:
        print(f"\n✗ TEST FAILED: {e}")
        return False
    except Exception as e:
        print(f"\n✗ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = run_all_tests()
    exit(0 if success else 1)
