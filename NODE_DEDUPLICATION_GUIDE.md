# Node Deduplication Integration Guide

## Problem
Your road network has **duplicate nodes at the exact same location** (e.g., nodes 4878519 and 4878672). When a hex cell's centroid tries to find the nearest node, it only connects to ONE of them, missing potential alternative paths.

## Solution
Add a deduplication step in your notebook to merge duplicate nodes before assigning nearest nodes to grid cells.

## Integration Steps

### Step 1: Import the deduplication module
Add this to your imports cell:

```python
from deduplicate_nodes import remove_duplicate_nodes, update_node_mapping
```

### Step 2: Deduplicate filtered graph nodes
After building `node_gdf_filtered`, add:

```python
# ============================
# DEDUPLICATE NODES
# ============================
print("Deduplicating nodes in base graph...")
G_filtered, node_gdf_filtered, node_mapping_filtered = remove_duplicate_nodes(
    G_filtered,
    node_gdf_filtered,
    tolerance=1.0,  # 1 meter (adjust based on your data)
    keep_strategy="lowest",  # Keep node with lowest ID
    verbose=True
)

# Update grid if it's already been assigned
if "nearest_node" in grid.columns:
    grid = update_node_mapping(grid, "nearest_node", node_mapping_filtered)
    print(f"Updated {(grid['nearest_node'].isin(node_mapping_filtered)).sum()} grid assignments")
```

### Step 3: Deduplicate hazard graph nodes
After building `node_gdf_hazard`, add:

```python
# ============================
# DEDUPLICATE HAZARD NODES
# ============================
print("Deduplicating nodes in hazard graph...")
G_hazard, node_gdf_hazard, node_mapping_hazard = remove_duplicate_nodes(
    G_hazard,
    node_gdf_hazard,
    tolerance=1.0,  # Same tolerance as base graph
    keep_strategy="lowest",
    verbose=True
)

# Note: nearest_node_hazard hasn't been assigned yet, so no need to update grid
```

## Detailed Integration in Your Notebook

### Location 1: Base Graph (around line 1480)

**Find this code:**
```python
print("Building base graph node GDF...")
node_gdf_filtered = build_node_gdf(G_filtered, to_crs)
print(f"Base graph has {len(node_gdf_filtered)} nodes")
```

**Replace with:**
```python
print("Building base graph node GDF...")
node_gdf_filtered = build_node_gdf(G_filtered, to_crs)
print(f"Base graph has {len(node_gdf_filtered)} nodes")

# ============================
# DEDUPLICATE NODES (BASE)
# ============================
print("\nDeduplicating nodes in base graph...")
G_filtered, node_gdf_filtered, node_mapping_filtered = remove_duplicate_nodes(
    G_filtered,
    node_gdf_filtered,
    tolerance=1.0,  # Adjust if needed
    keep_strategy="lowest",
    verbose=True
)

# Update grid if nearest_node was already assigned
if "nearest_node" in grid.columns:
    n_updated = (grid["nearest_node"].isin(node_mapping_filtered)).sum()
    if n_updated > 0:
        grid = update_node_mapping(grid, "nearest_node", node_mapping_filtered)
        print(f"Updated {n_updated} grid assignments to representative nodes")
```

### Location 2: Hazard Graph (around line 1670)

**Find this code:**
```python
# Build node GDF — excludes nodes made isolated by edge removal (degree = 0)
node_gdf_hazard = build_node_gdf(G_hazard, to_crs)
```

**Replace with:**
```python
# Build node GDF — excludes nodes made isolated by edge removal (degree = 0)
node_gdf_hazard = build_node_gdf(G_hazard, to_crs)

# ============================
# DEDUPLICATE NODES (HAZARD)
# ============================
print("\nDeduplicating nodes in hazard graph...")
G_hazard, node_gdf_hazard, node_mapping_hazard = remove_duplicate_nodes(
    G_hazard,
    node_gdf_hazard,
    tolerance=1.0,  # Same tolerance as base graph
    keep_strategy="lowest",
    verbose=True
)
```

## Expected Output

When you run the cells with deduplication, you should see:

```
============================================================
NODE DEDUPLICATION
============================================================
Input: 450000 nodes, 1200000 edges
Searching for duplicates within 1.0 units...
Found 150 duplicate groups containing 350 duplicate nodes:
  [4878519, 4878672]
  [4878520, 4878673]
  [4878521, 4878674]
  ... and 147 more groups

Result: 449650 nodes, 1200000 edges
Removed 350 nodes
Graph still connected: True
============================================================
```

## Configuration Options

### Tolerance
```python
tolerance=1.0  # Merge nodes within 1 meter (default)
tolerance=0.1  # Stricter: merge only almost-identical nodes
tolerance=5.0  # Lenient: merge nodes up to 5 meters apart
```

### Keep Strategy
When merging duplicates, which node becomes the representative?

```python
keep_strategy="lowest"    # Keep node with lowest ID (default, deterministic)
keep_strategy="highest"   # Keep node with highest ID
keep_strategy="first"     # Keep first node found (non-deterministic)
keep_strategy="degree"    # Keep node with most connections
```

**Recommendation:** Use `"lowest"` for reproducibility.

## Impact on Analysis

✓ **Improved results:**
- Each hex cell centroid now connects to the nearest network location unambiguously
- No more "competing" duplicate nodes
- Cleaner nearest-node assignments
- More accurate distance calculations

✓ **Computational benefits:**
- Fewer nodes to process
- Faster distance computations
- Smaller graph structures in memory

✓ **Why it matters:**
- In your image, nodes 4878519 and 4878672 are at the same location
- Before: centroid picks one arbitrarily
- After: single representative node, consistent results

## Testing

Run the demo to verify the module works:

```python
from deduplicate_nodes import demo_remove_duplicates
demo_remove_duplicates()
```

Expected output shows before/after graph statistics and node mapping.

## Troubleshooting

### "No duplicate nodes found"
- Tolerance is too strict; increase it
- Your graph might already be clean

### "Graph is disconnected"
- Very rare; means duplicates were connecting separate components
- Try `keep_strategy="degree"` to keep more-connected nodes

### Grid assignment updates fail
- Ensure nearest_node column exists before deduplication
- Check node IDs match between grid and graph

## Next Steps

1. Add the import statement to your notebook
2. Apply deduplication after building node GDFs
3. Monitor the output for duplicate counts
4. Compare results before/after deduplication
5. Adjust tolerance if needed based on your network characteristics
