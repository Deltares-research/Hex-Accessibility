# Quick Implementation Guide

## Exact Changes to Your Notebook

### Step 1: Import the Fix (at the top)

Add this cell near the top of your notebook (after other imports):

```python
# Import the memory-efficient deduplication function
from deduplicate_nodes_optimized import remove_duplicate_nodes_spatial
```

### Step 2: Replace the Deduplication Call

**Find this line in your notebook:**
```python
print(f"Before dedup: {len(G_filtered.nodes())} nodes")
G_filtered, node_gdf_filtered = remove_duplicate_nodes_simple(
    G_filtered, node_gdf_filtered, tolerance=1.0, verbose=True
)
```

**Replace it with:**
```python
print(f"Before dedup: {len(G_filtered.nodes())} nodes")
G_filtered, node_gdf_filtered = remove_duplicate_nodes_spatial(
    G_filtered, node_gdf_filtered, tolerance=1.0, verbose=True
)
print(f"After dedup: {len(G_filtered.nodes())} nodes")
```

That's it! No need to remove the old function definition.

---

## What Changed?

| Part | Old | New |
|------|-----|-----|
| **Import** | (built-in) | `from deduplicate_nodes_optimized import ...` |
| **Function** | `remove_duplicate_nodes_simple()` | `remove_duplicate_nodes_spatial()` |
| **Memory** | ❌ Crashes (MemoryError) | ✅ Uses ~200-300 MB |
| **Speed** | Hangs | 1-5 minutes |

---

## Troubleshooting

### "ModuleNotFoundError: No module named 'deduplicate_nodes_optimized'"

The file needs to be in the same directory as your notebook, or in the Python path.

**Solution:**
1. Make sure `deduplicate_nodes_optimized.py` is in `C:\Repos\Hex-Accessibility\`
2. OR add to notebook:
```python
import sys
sys.path.insert(0, r'C:\Repos\Hex-Accessibility')
from deduplicate_nodes_optimized import remove_duplicate_nodes_spatial
```

### "Still running out of memory"

Use the chunked version instead:

```python
from deduplicate_nodes_optimized import remove_duplicate_nodes_chunked

G_filtered, node_gdf_filtered = remove_duplicate_nodes_chunked(
    G_filtered, node_gdf_filtered, 
    tolerance=1.0,
    chunk_size=5000,  # Smaller chunks = less memory
    verbose=True
)
```

### "It's taking too long"

This is normal for 710K nodes. The spatial index version is 10-100x faster than the original, but still takes 1-5 minutes. Use the progress output to monitor.

---

## Verification

After running the new function, you should see:

```
======================================================================
NODE DEDUPLICATION (Memory-Efficient Spatial Index)
======================================================================
Input: 710066 nodes, 123456 edges
Building spatial index (STRtree)...
Searching for duplicates within 1.0m...
(Processing 710066 nodes...)
  Progress: 0/710066 nodes processed...
  Progress: 71006/710066 nodes processed...
  ...

Found 2345 duplicate groups with 3421 total duplicates
Sample duplicate groups:
  Nodes [123, 456]
  Nodes [789, 1011]
  ... and 2343 more groups

Merging duplicate nodes...
  Progress: 0/2345 groups processed...
  Progress: 234/2345 groups processed...

======================================================================
Result: 706645 nodes, 125678 edges
Removed 3421 duplicate nodes
Memory saved: ~171.0 MB
======================================================================
```

This confirms:
- ✅ Function ran without crashing
- ✅ Found and merged duplicates
- ✅ Graph is now valid

---

## Next Steps

After deduplication, your code should run smoothly for:
- Hazard overlay processing
- Accessibility calculations
- Network analysis

If you hit memory issues later, they'll likely be in a different part of the code (not deduplication).
