"""
Debug script to identify why cells differ between loaded and newly-created grids.
Run this after creating a new grid to compare it with the saved baseline.
"""
import geopandas as gpd
import pandas as pd
from pathlib import Path

def compare_grids(current_grid, saved_grid_path, output_file=None):
    """
    Compare current grid with a saved baseline grid.
    Identifies which cells are different and why.
    """
    print(f"\n{'='*80}")
    print("GRID COMPARISON ANALYSIS")
    print(f"{'='*80}\n")
    
    # Load the saved grid
    saved_grid = gpd.read_parquet(saved_grid_path)
    
    print(f"Current grid: {len(current_grid)} cells")
    print(f"Saved grid:   {len(saved_grid)} cells")
    print(f"Grid index types: current={current_grid.index.dtype}, saved={saved_grid.index.dtype}\n")
    
    # 1. Check if grid sizes differ
    if len(current_grid) != len(saved_grid):
        print(f"❌ GRID SIZE MISMATCH: Current has {len(current_grid)} cells, saved has {len(saved_grid)}")
        print(f"   Difference: {len(current_grid) - len(saved_grid)} cells\n")
    else:
        print(f"✓ Grid sizes match\n")
    
    # 2. Check geometry bounds
    print("Grid bounds:")
    print(f"  Current: {current_grid.geometry.total_bounds}")
    print(f"  Saved:   {saved_grid.geometry.total_bounds}\n")
    
    # 3. Check CRS
    print(f"CRS check: current={current_grid.crs}, saved={saved_grid.crs}")
    if current_grid.crs != saved_grid.crs:
        print(f"  ❌ CRS MISMATCH!\n")
    else:
        print(f"  ✓ CRS match\n")
    
    # 4. Try to find common cells by spatial join
    if len(current_grid) == len(saved_grid):
        print("Checking if cells are in the same spatial locations...")
        
        # Use spatial index to find exact matches
        from shapely.geometry import box
        
        matches = 0
        mismatches = []
        
        for idx, (current_idx, current_row) in enumerate(current_grid.iterrows()):
            current_geom = current_row.geometry
            
            # Find spatially equal geometries in saved grid
            saved_intersects = saved_grid[saved_grid.geometry.intersects(current_geom)]
            
            # Look for exact geometry match
            found_match = False
            for saved_idx, saved_row in saved_intersects.iterrows():
                if current_geom.equals(saved_row.geometry):
                    matches += 1
                    found_match = True
                    break
            
            if not found_match and len(mismatches) < 10:  # Store first 10 mismatches
                mismatches.append({
                    'current_idx': current_idx,
                    'bounds': current_geom.bounds,
                    'area': current_geom.area
                })
        
        print(f"  Exact geometry matches: {matches}/{len(current_grid)}")
        if mismatches:
            print(f"  ❌ Found {len(mismatches)} cells with different geometries")
            for mm in mismatches:
                print(f"     Cell {mm['current_idx']}: bounds={mm['bounds']}, area={mm['area']:.6f}")
        else:
            print(f"  ✓ All cell geometries match!")
    
    # 5. Check baseline columns
    print(f"\nBaseline columns check:")
    baseline_cols = {"avg_distance_no_flood", "reachable_cells_no_flood"}
    current_missing = baseline_cols - set(current_grid.columns)
    saved_missing = baseline_cols - set(saved_grid.columns)
    
    if current_missing:
        print(f"  ❌ Current grid missing: {current_missing}")
    if saved_missing:
        print(f"  ❌ Saved grid missing: {saved_missing}")
    
    if not current_missing and not saved_missing:
        print(f"  ✓ Both grids have baseline columns")
        
        # Compare baseline values
        if len(current_grid) == len(saved_grid):
            dist_match = (current_grid["avg_distance_no_flood"] == saved_grid["avg_distance_no_flood"]).sum()
            reach_match = (current_grid["reachable_cells_no_flood"] == saved_grid["reachable_cells_no_flood"]).sum()
            
            print(f"    - avg_distance_no_flood matches: {dist_match}/{len(current_grid)}")
            print(f"    - reachable_cells_no_flood matches: {reach_match}/{len(current_grid)}")
            
            if dist_match < len(current_grid):
                print(f"      ❌ Distance baseline values differ in {len(current_grid) - dist_match} cells")
            if reach_match < len(current_grid):
                print(f"      ❌ Reachability baseline values differ in {len(current_grid) - reach_match} cells")
    
    print(f"\n{'='*80}\n")
    
    return {
        'size_match': len(current_grid) == len(saved_grid),
        'crs_match': current_grid.crs == saved_grid.crs,
        'baseline_present': not current_missing and not saved_missing
    }


# Example usage (modify paths as needed):
if __name__ == "__main__":
    # Set these to your actual paths
    CURRENT_GRID_PATH = None  # Will be set from your notebook
    SAVED_GRID_PATH = r"P:\11212759-001-brs\002-Kaartverhal_KEA\90mm_fmaps\Run_ver01\June5th_2026\postprocessed_grid_20260520_161320.parquet"
    
    print(f"""
    
    HOW TO USE THIS SCRIPT:
    
    1. In your notebook, after creating the current grid (line ~1469):
       
       grid_current = grid.copy()  # Save your current grid
    
    2. Run this script from Python with:
    
       exec(open('debug_grid_difference.py').read())
       compare_grids(grid_current, r'P:\\path\\to\\saved\\grid.parquet')
    
    OR modify the SAVED_GRID_PATH above and run this script directly.
    """)
