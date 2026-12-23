import geopandas as gpd
import pandas as pd
import numpy as np

combined_edges = r"P:\gis-data\waterdiepte_scenarios\90mm_1hr\accessibility_run\data\combined_base_graph_hazard_edges.gpkg"
local_edges = r"P:\gis-data\waterdiepte_scenarios\90mm_1hr\ra2ce_run\local\static\output_graph\base_graph_hazard_edges.gpkg"
gementee_edges = r"P:\gis-data\waterdiepte_scenarios\90mm_1hr\ra2ce_run\gementee\static\output_graph\base_graph_hazard_edges.gpkg"
national_edges = r"P:\gis-data\waterdiepte_scenarios\90mm_1hr\ra2ce_run\national\static\output_graph\processed_base_graph_hazard_edges.gpkg"

KEY = "rfid"
EV_PREFIXES = ("EV1_me", "EV1_fr")

local = gpd.read_file(local_edges).set_index(KEY)
gementee = gpd.read_file(gementee_edges).set_index(KEY)
national = gpd.read_file(national_edges).set_index(KEY)


def ev_to_internal(col):
    # National uses EV_me/EV_fr; rename to EV1_me/EV1_fr so all sources share names
    if col == "EV_me":
        return "EV1_me"
    elif col == "EV_fr":
        return "EV1_fr"
    return col


def ev_to_final(col):
    return "EV_" + col[4:] if col.startswith(EV_PREFIXES) else col


national = national.rename(columns=ev_to_internal)

for name, gdf in [("local", local), ("gementee", gementee), ("national", national)]:
    if gdf.index.has_duplicates:
        raise ValueError(f"'{KEY}' must be unique in the {name} file")

idx = national.index.union(gementee.index).union(local.index)


def attrs(gdf):
    return gdf.drop(columns=gdf.geometry.name).reindex(idx)


loc_a, gem_a, nat_a = attrs(local), attrs(gementee), attrs(national)


def column(df, col):
    """Extract a column and ensure it's a proper 1D Series."""
    if col not in df.columns:
        return pd.Series(index=idx, dtype="float64")
    
    result = df[col]
    
    # If it's a DataFrame, flatten to a Series
    if isinstance(result, pd.DataFrame):
        if len(result.columns) == 1:
            # Single column DataFrame - extract it
            result = result.iloc[:, 0]
        else:
            # Multiple columns - concatenate or take first
            print(f"  Note: {col} contains {len(result.columns)} columns, taking first")
            result = result.iloc[:, 0]
    
    # Ensure it's a Series with the right index
    if isinstance(result, pd.Series):
        result = result.reindex(idx)
    
    return result


def ensure_series(obj, col_name):
    """Convert DataFrame to Series, extract first column if multi-column."""
    if isinstance(obj, pd.DataFrame):
        if len(obj.columns) == 1:
            return obj.iloc[:, 0]
        else:
            print(f"  Note: {col_name} is a DataFrame with {len(obj.columns)} columns, taking first")
            return obj.iloc[:, 0]
    return obj


out = {}
for col in dict.fromkeys([*nat_a.columns, *gem_a.columns, *loc_a.columns]):
    nat_v, gem_v, loc_v = column(nat_a, col), column(gem_a, col), column(loc_a, col)
    
    # Ensure all three are Series, not DataFrames
    nat_v = ensure_series(nat_v, f"{col} (national)")
    gem_v = ensure_series(gem_v, f"{col} (gementee)")
    loc_v = ensure_series(loc_v, f"{col} (local)")
    
    if col.startswith(EV_PREFIXES):
        # Start with national, then let gementee override where > 0, then local where > 0
        result = nat_v.copy()
        for src in (gem_v, loc_v):
            # Reindex to match result index
            src_aligned = src.reindex(result.index)
            # Create mask for values > 0 (NaN becomes False)
            mask = (src_aligned > 0).fillna(False)
            # Element-wise iteration to handle any data type
            for idx_val in result.index:
                if mask.loc[idx_val]:
                    result.loc[idx_val] = src_aligned.loc[idx_val]
        out[ev_to_final(col)] = result
    else:
        # Other columns: national, filled from gementee, then local, where missing
        combined_col = nat_v.combine_first(gem_v).combine_first(loc_v)
        # Ensure it's a Series, not a DataFrame
        combined_col = ensure_series(combined_col, col)
        out[col] = combined_col

# Geometry: national, then gementee, then local
geom_col = national.geometry.name
out[geom_col] = [
    n if n is not None else g if g is not None else l
    for n, g, l in zip(
        national.geometry.reindex(idx),
        gementee.geometry.reindex(idx),
        local.geometry.reindex(idx),
    )
]

# Build DataFrame one column at a time using Series with explicit object dtype
combined = pd.DataFrame(index=range(len(idx)))
combined[KEY] = idx.tolist()

for col, series in out.items():
    if col == geom_col:
        # Handle geometry last
        continue
    
    # Handle both Series and DataFrame
    if isinstance(series, pd.DataFrame):
        # If it's a DataFrame with one column, extract that column
        if len(series.columns) == 1:
            series = series.iloc[:, 0]
        else:
            # Multiple columns - this shouldn't happen, skip
            print(f"Warning: {col} has multiple columns, skipping")
            continue
    
    if isinstance(series, pd.Series):
        vals = series.reset_index(drop=True).values
        
        # Convert 2D arrays to object array explicitly using np.empty + assignment
        if isinstance(vals, np.ndarray) and vals.ndim == 2:
            # Create object array and populate with tuples
            obj_arr = np.empty(len(vals), dtype=object)
            for i, row in enumerate(vals):
                obj_arr[i] = tuple(row)
            combined[col] = obj_arr
        else:
            # For 1D data, convert to object dtype explicitly
            combined[col] = pd.array(vals, dtype='object')
    else:
        # Fallback for other types
        combined[col] = pd.array(list(series), dtype='object')

# Add geometry
combined[geom_col] = out[geom_col]

# Convert to GeoDataFrame
combined = gpd.GeoDataFrame(combined, geometry=geom_col, crs=national.crs)

from pathlib import Path

out_path = Path(combined_edges)
out_path.parent.mkdir(parents=True, exist_ok=True)

if out_path.exists():
    try:
        out_path.unlink()  # raises PermissionError if another program has it open
    except PermissionError:
        raise PermissionError(f"Close any program using {out_path} and run again")

# Confirm the folder is writable
with open(out_path.parent / "_write_test.tmp", "w") as f:
    f.write("ok")
(out_path.parent / "_write_test.tmp").unlink()

combined["length_flooded"] = combined["EV_fr"] * combined["length"]

combined.to_file(combined_edges, driver="GPKG")

print(f"Saved {len(combined)} edges to {combined_edges}")
