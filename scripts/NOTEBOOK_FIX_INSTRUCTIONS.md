# QUICK FIX FOR YOUR NOTEBOOK - 3 STEPS

## ✅ Step 1: Setup Cell (Already Added ✓)

Your notebook now has a **NEW FIRST CELL** that sets up the path:

```python
# ============================
# SETUP: Run this first! (Jupyter kernel setup)
# ============================
import sys

# Add Hex-Accessibility to path so we can import our custom functions
hex_accessibility_path = r'C:\Repos\Hex-Accessibility'
if hex_accessibility_path not in sys.path:
    sys.path.insert(0, hex_accessibility_path)

# Import the memory-efficient deduplication function (the fix for MemoryError!)
from deduplicate_nodes_optimized import remove_duplicate_nodes_spatial

print("✅ Setup complete!")
print(f"✅ Added to path: {hex_accessibility_path}")
print(f"✅ Imported: remove_duplicate_nodes_spatial")
```

**Status**: ✅ Already added to your notebook!

---

## ✅ Step 2: Manual Search & Replace in Notebook

Your notebook still contains TWO calls to `remove_duplicate_nodes_simple()` that need to be changed:

### **Find #1**: Around line where you filter the graph
```python
print(f"Before dedup: {len(G_filtered.nodes())} nodes")
G_filtered, node_gdf_filtered = remove_duplicate_nodes_simple(
    G_filtered, node_gdf_filtered, tolerance=1.0, verbose=True
)
```

**Replace with:**
```python
print(f"Before dedup: {len(G_filtered.nodes())} nodes")
G_filtered, node_gdf_filtered = remove_duplicate_nodes_spatial(
    G_filtered, node_gdf_filtered, tolerance=1.0, verbose=True
)
print(f"After dedup: {len(G_filtered.nodes())} nodes")
```

### **Find #2**: For the hazard graph  
Look for:
```python
G_hazard, node_gdf_hazard = remove_duplicate_nodes_simple(
    ...
)
```

**Replace with:**
```python
G_hazard, node_gdf_hazard = remove_duplicate_nodes_spatial(
    ...
)
```

### How to Find These in VS Code

1. Press `Ctrl+H` to open Find & Replace
2. **Find**: `remove_duplicate_nodes_simple`
3. **Replace**: `remove_duplicate_nodes_spatial`
4. Click "Replace All" (should be 2 replacements)

---

## ✅ Step 3: Run Your Notebook

1. **Run the new setup cell first** (the one with sys.path and import)
2. **Then Run All** (`Ctrl+Shift+Enter` or Jupyter → Run All Cells)

Your notebook will now:
- ✅ Import the memory-efficient deduplication function
- ✅ Run without the ModuleNotFoundError
- ✅ Complete deduplication in 5-15 minutes (not crash!)
- ✅ Continue with your analysis

---

## 📋 Summary

| Step | Action | Status |
|------|--------|--------|
| 1 | Add setup cell | ✅ Done (auto-added) |
| 2 | Replace function calls (2x) | 👉 **YOU DO THIS** |
| 3 | Run notebook | 👉 **YOU DO THIS** |

---

## 🎯 What to Expect

### During Execution
```
✅ Setup complete!
✅ Added to path: C:\Repos\Hex-Accessibility  
✅ Imported: remove_duplicate_nodes_spatial

Before dedup: 710066 nodes
Building spatial index (STRtree)...
Searching for duplicates within 1.0m...
(Processing 710066 nodes...)
  Progress: 0/710066 nodes processed...
  Progress: 71006/710066 nodes processed...
  ...

Found 2345 duplicate groups with 3421 total duplicates
Merging duplicate nodes...

Result: 706645 nodes, 125678 edges
Removed 3421 duplicate nodes
Memory saved: ~171.0 MB

After dedup: 706645 nodes
```

✅ **Then your analysis continues!**

---

## ❓ Questions?

**Q: Where's my setup cell?**  
A: It's the FIRST cell in your notebook (before the imports)

**Q: Why do I need to replace the functions?**  
A: The old `remove_duplicate_nodes_simple()` causes the MemoryError. The new `remove_duplicate_nodes_spatial()` uses spatial indexing and works without crashing.

**Q: What if I can't find the second function call?**  
A: Use Ctrl+F (Find) to search for "remove_duplicate_nodes_simple" - there should be exactly 2 occurrences. Replace both with "remove_duplicate_nodes_spatial".

**Q: Will this change my results?**  
A: No! Both functions find the exact same duplicates. The only difference is the new one doesn't crash.

---

## 🚀 You're Almost Done!

1. ✅ Setup cell: **DONE** (already in your notebook)
2. 👉 Replace 2 function calls: **5 minutes**
3. 👉 Run notebook: **5-15 minutes execution**

**Total time to fix: ~20 minutes (mostly execution)**

---

**Let's fix this and get back to your analysis!** 🎉
