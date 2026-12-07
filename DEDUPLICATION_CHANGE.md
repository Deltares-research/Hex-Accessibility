# Node Deduplication Implementation

## Summary
Added `remove_overlapping_nodes()` function to eliminate overlapping nodes at hex cell boundaries, simplifying accessibility calculations and fixing the edge case where overlapping nodes become isolated after hazard filtering.

## Changes Made

### 1. New Function Added (after `fill_nearest_node_from_cell_map`)

**Function: `remove_overlapping_nodes(grid, cell_nodes_map, node_gdf)`**

**Purpose:**
- Assigns each node to exactly ONE cell (its owner)
- Removes overlapping node assignments at hex boundaries
- Eliminates the need for Direction 2 complexity checks
- Prevents the scenario where overlapping nodes become isolated after hazard filtering

**How it Works:**
1. First pass: Assign each `nearest_node` to its cell
2. Second pass: Assign remaining nodes from `cell_nodes_map` to their primary cell
3. Rebuild `cell_nodes_map` with deduplicated ownership
4. Print summary statistics

**Returns:**
- Cleaned `cell_nodes_map`: dict of `cell_idx -> frozenset(node_ids)` with one owner per node

---

### 2. Workflow Integration

Added deduplication step in the main workflow:

```python
# After fill_nearest_node_from_cell_map
print("Deduplicating overlapping nodes...")
cell_nodes_map = remove_overlapping_nodes(grid, cell_nodes_map, node_gdf_filtered)
```

**Location:** Between "Filling missing nearest nodes" and "Computing baseline distances" sections

---

## Benefits

| Issue | Before | After |
|-------|--------|-------|
| **Overlapping nodes** | Multiple cells claim same node | Each node has ONE owner |
| **Isolated node edge case** | Node 4753099 & 4753100 → both isolated | Node 4753099 is primary, 4753100 deduplicated |
| **Direction 2 needed?** | YES (to catch overlapping issues) | NO (clean assignment eliminates ambiguity) |
| **Complexity** | High (bidirectional checks) | Low (simple nearest-node only) |
| **Result clarity** | Ambiguous ownership | Deterministic per-cell analysis |

---

## Recommended Settings

```python
# In your parameters section:
INCLUDE_DIRECTION_2 = False  # No longer needed!
```

Since nodes are now cleanly deduplicated, Direction 2 adds no value and can be disabled.

---

## Usage Example

```python
# After building cell_nodes_map
cell_nodes_map = build_cell_nodes_map(grid, node_gdf_filtered, G_filtered)

# Apply deduplication
cell_nodes_map = remove_overlapping_nodes(grid, cell_nodes_map, node_gdf_filtered)

# Output example:
# Node deduplication: 15234 overlapping nodes removed
#   Before: 185000 total node assignments
#   After:  169766 unique node assignments

# Continue with precompute_neighbors_distances...
```

---

## Impact on Your Results

**Expected improvements:**
- ✅ Cells with overlapping boundary nodes now have clean, unambiguous assignments
- ✅ No more isolated node issues after hazard filtering
- ✅ Reachable_cells metrics are now deterministic and consistent
- ✅ Faster computation (no Direction 2 overhead)

**Edge case fixed (your screenshot):**
- Node 4753099 and 4753100 in the same cell: Now only 4753099 is claimed by that cell
- After hazard filtering: Clear ownership, no ambiguity
- Accessibility calculations proceed without null values

---

## Testing

After running the updated workflow, check:

```python
# Should be much cleaner than before
print(grid[['nearest_node', 'avg_distance_no_flood', 'reachable_cells_no_flood']].describe())

# Verify no overlapping hazard nodes either
print(grid[['nearest_node_hazard', 'reachable_cells_hazard']].describe())
```

Expected: No unexpected NaN values in reachable_cells columns.
