# Node Deduplication - Implementation Checklist

## 📋 Pre-Implementation

- [ ] Read `QUICK_FIX_DUPLICATE_NODES.md` (5 min)
- [ ] Understand the problem from `VISUAL_EXPLANATION.md` (5 min)
- [ ] Review `IMPLEMENTATION_SUMMARY.md` (3 min)
- [ ] Backup your notebook (save current version)
- [ ] Have Python/Jupyter open with notebook

## 🛠️ Implementation Phase 1: Add Function

- [ ] Create a NEW CELL after all imports in your notebook
- [ ] Copy the function from `COPY_PASTE_CODE_BLOCKS.py` CODE_BLOCK_1
- [ ] Paste entire function definition into the cell
- [ ] Run the cell (Ctrl+Enter)
  - [ ] No errors should appear
  - [ ] Cell completes successfully

## 🛠️ Implementation Phase 2: Base Graph Deduplication

- [ ] Find line with: `node_gdf_filtered = build_node_gdf(G_filtered, to_crs)`
  - [ ] This is around line 1480
  - [ ] Check your line numbers in your notebook
- [ ] Locate the cell containing this line
- [ ] Copy CODE_BLOCK_2 from `COPY_PASTE_CODE_BLOCKS.py`
- [ ] Replace the existing code with the new block
  - [ ] Check for the print statements at start
  - [ ] Verify the deduplication call is there
- [ ] Run the cell (Ctrl+Enter)
  - [ ] Should see output about duplicates found (or not found)
  - [ ] Look for lines like: "Found X duplicate groups with Y duplicates:"
  - [ ] Should end with: "Result: XXXXX nodes (removed YYY)"

## 🛠️ Implementation Phase 3: Hazard Graph Deduplication

- [ ] Find line with: `node_gdf_hazard = build_node_gdf(G_hazard, to_crs)`
  - [ ] This is around line 1670
  - [ ] Check your line numbers in your notebook
- [ ] Locate the cell containing this line
- [ ] Copy CODE_BLOCK_3 from `COPY_PASTE_CODE_BLOCKS.py`
- [ ] Replace the existing code with the new block
  - [ ] Verify the print statements are there
  - [ ] Check the deduplication call uses same tolerance (1.0)
- [ ] Run the cell (Ctrl+Enter)
  - [ ] Should see output about hazard graph deduplication
  - [ ] Similar output format as base graph
  - [ ] Should end cleanly

## 🧪 Testing Phase

### Quick Verification
- [ ] Both cells ran without errors
- [ ] No red error messages in output
- [ ] Node counts decreased or stayed same (never increased)
- [ ] Edge counts stayed same or decreased slightly

### Sample Output Check
Look for output like:
```
Searching for duplicate nodes within 1.0m...
Found X duplicate groups with Y duplicates:
  [nodeid1, nodeid2]
  [nodeid3, nodeid4]
  ... 
Result: XXXXX nodes (removed YYY)
```

- [ ] "Found X duplicate groups" - check the number is reasonable
- [ ] "Result: ... nodes (removed YYY)" - check removal count is positive
- [ ] No "Error", "Warning", or "Exception" text

### Full Run Test
- [ ] Run remaining cells of notebook unchanged
  - [ ] No new errors should appear
  - [ ] Processing time might be slightly faster
  - [ ] All existing code should work as before
- [ ] Check for any new errors:
  - [ ] No "node not found" errors
  - [ ] No "index out of bounds" errors
  - [ ] No "graph disconnected" warnings

## 📊 Results Verification

After full analysis completes:

- [ ] Grid cells have been assigned nearest nodes
- [ ] No new errors about node IDs
- [ ] Distance calculations completed successfully
- [ ] Reachability calculations completed successfully
- [ ] Output files were saved as expected

### Optional: Compare Results
If you have a baseline to compare against:

- [ ] Results are more consistent than before
  - [ ] Same grid cell location → same distance value ✓
  - [ ] No more variation from duplicate node ambiguity ✓
- [ ] Grid cell nearest_node assignments are stable
  - [ ] Run analysis twice → identical results ✓
- [ ] Accessibility values are deterministic
  - [ ] Multiple runs → same values ✓

## 🎯 Success Indicators

✅ **Analysis completed with deduplication:**
- Function was added successfully
- Base graph deduplication ran
- Hazard graph deduplication ran
- No errors during full analysis
- Output produced (grids, distances, accessibility)

✅ **Quality improvements:**
- Duplicate nodes reduced or eliminated
- Consistent nearest-node assignments
- Deterministic results (same run twice = same output)
- No unexpected node assignment errors

## 🔄 Troubleshooting Checklist

**If cells fail to run:**
- [ ] Check for Python syntax errors (look for red squiggly lines)
- [ ] Verify function definition was copied completely
- [ ] Check indentation is correct (Python is indent-sensitive)
- [ ] Ensure required modules (networkx, geopandas) are imported

**If output seems wrong:**
- [ ] "No duplicates found" - your graph might be clean (OK!)
- [ ] Very high removal count - tolerance might be too loose
- [ ] Node IDs don't match - check graph vs GeoDataFrame alignment

**If analysis fails later:**
- [ ] Check error messages for "node not in graph"
- [ ] Verify node_gdf indices match graph node IDs
- [ ] Ensure tolerance value is reasonable (0.1 to 5.0)

**If results are still inconsistent:**
- [ ] Make sure BOTH deduplication calls ran (base + hazard)
- [ ] Check that function was called with same tolerance both times
- [ ] Verify duplicates were actually found and removed

## 📝 Notes

**Things to remember:**
- This modifies G_filtered and G_hazard
- Node GeoDataFrames are updated to match
- Tolerance is in CRS units (usually meters)
- Keeps node with lowest ID as representative
- Safe to run multiple times (idempotent if no duplicates)

**After implementation:**
- Keep this checklist in your project
- Refer to it if you need to re-run analysis
- Document the tolerance value used in your methods
- Save the deduplication functions for reproducibility

## ✅ Final Sign-Off

- [ ] All items checked
- [ ] Analysis completed successfully
- [ ] Results are consistent
- [ ] No errors in output
- [ ] Ready for production use

---

**Completion Status:** 🔴 Not Started → 🟡 In Progress → 🟢 Complete

**Estimated Time:** 10-15 minutes total

**Next Step:** Follow Phase 1 above ⬆️
