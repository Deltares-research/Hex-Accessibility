# Grid Loading Issue Analysis

## Problem Statement
When loading a previous grid using `load_previous_grid()`, some cells are showing different values than expected, even though the baseline columns (`avg_distance_no_flood`, `reachable_cells_no_flood`) should be preserved.

## Root Causes

### 1. **Grid Geometry Mismatch** (Most Likely)
The `load_previous_grid()` function recalculates centroids from the loaded geometry:
```python
previous_grid["centroid"] = previous_grid.geometry.centroid
```

**Potential issues:**
- If the hex grid was recreated with different parameters (cell size, bounds, clipping), the geometries will be different
- Even if grid size is the same, different spatial locations mean different nearest nodes
- The centroid recalculation assumes the loaded geometry is correct, but if it differs from what was used for baseline calculations, results will be wrong

### 2. **Index Mismatch**
The function assumes cell indices and order are preserved, but:
- If grids don't have matching indices, cells could be aligned incorrectly
- `reset_index()` calls in grid creation could cause index misalignment

### 3. **CRS Transformation Issues**
If the coordinate reference system differs between:
- When baseline was calculated
- When grid was saved
- When grid is being loaded
Then spatial operations (nearest node assignment, distance calculations) will produce different results.

### 4. **Missing Data Validation**
The function validates that columns exist and CRS matches, but doesn't check:
- Whether geometries are actually equal
- Whether the grid size/layout is the same as expected
- Whether baseline values make sense (e.g., no NaN when there should be valid values)

## Current Implementation Review

### What `load_previous_grid()` Does:
✓ Loads the parquet file
✓ Validates required baseline columns exist
✓ Checks CRS matches expected
✓ Checks index uniqueness
✓ Recalculates centroid
✓ Removes stale columns (hazard-specific results)

### What It DOESN'T Do:
✗ Verify that loaded geometry matches current grid geometry
✗ Validate that the number of cells is what we expect
✗ Check if baseline values are consistent with new hazard data
✗ Warn if geometries don't match current study area boundaries

## Solutions

### Immediate Fix: Validate Grid Geometry
Add geometry validation to ensure the loaded grid matches spatial expectations:

```python
def load_previous_grid(path, expected_crs, expected_num_cells=None):
    """Reuse saved baseline columns and grid layout, discarding old hazard results."""
    previous_grid = gpd.read_parquet(path)
    
    # Existing validations
    required = {"avg_distance_no_flood", "reachable_cells_no_flood"}
    missing = required.difference(previous_grid.columns)
    if missing:
        raise ValueError(f"Previous grid {path} is missing baseline columns: {sorted(missing)}")
    
    if previous_grid.crs != expected_crs:
        raise ValueError(f"Previous grid {path} must use {expected_crs}, got {previous_grid.crs}")
    
    if not previous_grid.index.is_unique:
        raise ValueError(f"Previous grid {path} must have unique cell indices")
    
    # NEW: Validate grid size
    if expected_num_cells is not None and len(previous_grid) != expected_num_cells:
        raise ValueError(
            f"Previous grid {path} has {len(previous_grid)} cells, "
            f"but expected {expected_num_cells} cells. "
            f"Grid may have been created with different parameters."
        )
    
    # NEW: Check for NaN values in baseline
    if previous_grid["avg_distance_no_flood"].isna().any():
        raise ValueError(f"Previous grid has NaN values in avg_distance_no_flood")
    if previous_grid["reachable_cells_no_flood"].isna().any():
        raise ValueError(f"Previous grid has NaN values in reachable_cells_no_flood")
    
    previous_grid["centroid"] = previous_grid.geometry.centroid
    stale_columns = [
        "nearest_node_hazard", "avg_distance_hazard", "reachable_cells_hazard",
        "distance_diff", "reachable_diff", "flooded_reachability",
    ]
    return previous_grid.drop(columns=[col for col in stale_columns if col in previous_grid.columns])
```

### Better Approach: Ensure Grid Consistency
Instead of assuming geometries match, verify they do:

```python
def load_previous_grid_safe(path, expected_crs, current_grid=None):
    """
    Safely load previous grid with optional geometry validation against current grid.
    
    Parameters:
    - path: Path to saved grid parquet file
    - expected_crs: Expected coordinate reference system
    - current_grid: (Optional) Current grid to validate against
    """
    previous_grid = gpd.read_parquet(path)
    
    # Basic validations
    required = {"avg_distance_no_flood", "reachable_cells_no_flood"}
    missing = required.difference(previous_grid.columns)
    if missing:
        raise ValueError(f"Previous grid is missing columns: {sorted(missing)}")
    
    if previous_grid.crs != expected_crs:
        raise ValueError(f"CRS mismatch: saved={previous_grid.crs}, expected={expected_crs}")
    
    if not previous_grid.index.is_unique:
        raise ValueError("Previous grid must have unique cell indices")
    
    # Optional: Validate against current grid
    if current_grid is not None:
        if len(previous_grid) != len(current_grid):
            raise ValueError(
                f"Grid size mismatch: saved={len(previous_grid)}, current={len(current_grid)}. "
                f"Check if cell_size or clipping parameters changed."
            )
        
        # Check if geometries match
        spatial_match = (previous_grid.geometry.equals(current_grid.geometry)).all()
        if not spatial_match:
            print("WARNING: Loaded grid geometries differ from current grid!")
            print(f"  Saved bounds:   {previous_grid.geometry.total_bounds}")
            print(f"  Current bounds: {current_grid.geometry.total_bounds}")
            # You might want to either:
            # 1. Raise an error to prevent silent mismatches
            # 2. Use current_grid geometries and only load baseline values
            # 3. Warn but continue (current behavior)
    
    previous_grid["centroid"] = previous_grid.geometry.centroid
    stale_columns = [
        "nearest_node_hazard", "avg_distance_hazard", "reachable_cells_hazard",
        "distance_diff", "reachable_diff", "flooded_reachability",
    ]
    return previous_grid.drop(columns=[col for col in stale_columns if col in previous_grid.columns])
```

## Debugging Steps

### Step 1: Check Grid Sizes
```python
print(f"Current grid cells: {len(grid)}")
print(f"Saved grid cells: {len(gpd.read_parquet(PREVIOUS_GRID_PATH))}")
```

### Step 2: Check Boundaries
```python
current_bounds = grid.geometry.total_bounds
saved_bounds = gpd.read_parquet(PREVIOUS_GRID_PATH).geometry.total_bounds
print(f"Current bounds: {current_bounds}")
print(f"Saved bounds:   {saved_bounds}")
```

### Step 3: Verify CRS
```python
print(f"Current CRS: {grid.crs}")
print(f"Saved CRS:   {gpd.read_parquet(PREVIOUS_GRID_PATH).crs}")
```

### Step 4: Check Geometry Equality
```python
saved = gpd.read_parquet(PREVIOUS_GRID_PATH)
# If same size, check if geometries match
if len(grid) == len(saved):
    matches = (grid.geometry.equals(saved.geometry)).sum()
    print(f"Matching geometries: {matches}/{len(grid)}")
```

### Step 5: Identify Different Cells
```python
# After loading with load_previous_grid()
grid_before = grid.copy()
grid = load_previous_grid(PREVIOUS_GRID_PATH, to_crs)
grid_after = grid.copy()

# Check what changed
print("Grid shape before:", grid_before.shape)
print("Grid shape after:", grid_after.shape)
print("Columns dropped:", set(grid_before.columns) - set(grid_after.columns))
print("Columns added:", set(grid_after.columns) - set(grid_before.columns))
```

## Recommendation

**Add explicit validation before loading a previous grid:**

```python
# Before loading previous grid
print("Current grid parameters:")
print(f"  Cells: {len(grid)}")
print(f"  Bounds: {grid.geometry.total_bounds}")
print(f"  CRS: {grid.crs}")
print(f"\nLoading previous grid...")

# Save a snapshot for comparison
grid_snapshot = grid.copy()

# Load with validation
try:
    grid = load_previous_grid(PREVIOUS_GRID_PATH, to_crs, expected_num_cells=len(grid))
    print("✓ Grid loaded successfully")
except ValueError as e:
    print(f"✗ Grid load failed: {e}")
    print("  Using current grid instead")
    grid = grid_snapshot
```

## Key Takeaway

The issue is likely that **the hex grid geometry differs** between when the baseline was calculated and when you're loading it. This could be due to:

1. Different `cell_size` parameter
2. Different study area boundaries or clipping
3. Different grid rotation/origin
4. CRS transformations applied differently

**To fix:** Ensure that when you reload the grid, you use **exactly the same grid creation parameters** (cell_size, study area, clipping) as were used when the baseline was initially calculated.
