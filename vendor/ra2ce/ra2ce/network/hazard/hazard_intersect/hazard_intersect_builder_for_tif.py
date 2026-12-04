"""
                GNU GENERAL PUBLIC LICENSE
                  Version 3, 29 June 2007

Risk Assessment and Adaptation for Critical Infrastructure (RA2CE).
Copyright (C) 2023-2026 Stichting Deltares

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <http://www.gnu.org/licenses/>.
"""

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np
import rasterio
from affine import Affine
from geopandas import GeoDataFrame
from networkx import Graph, set_edge_attributes
from numpy import nan
from rasterio.features import geometry_window, shapes
from rasterstats import zonal_stats
from shapely.geometry import box, shape
from shapely.strtree import STRtree
from tqdm import tqdm

from ra2ce.network.hazard.hazard_common_functions import (
    get_edges_geoms,
    validate_extent_graph,
)
from ra2ce.network.hazard.hazard_intersect.hazard_intersect_builder_base import (
    HazardIntersectBuilderBase,
)
from ra2ce.network.networks_utils import get_graph_edges_extent, get_valid_mean


@dataclass
class HazardIntersectBuilderForTif(HazardIntersectBuilderBase):
    hazard_aggregate_wl: str = ""
    hazard_names: list[str] = field(default_factory=list)
    ra2ce_names: list[str] = field(default_factory=list)
    hazard_tif_files: list[Path] = field(default_factory=list)

    @property
    def _combined_names(self) -> list[tuple[str, str]]:
        """
        Combines into tuples `hazard_names` and `ra2ce_names`.

        Returns:
            list[tuple[str, str]]: List of `str` tuples (hazard_name, ra2ce_name).
        """
        return list(zip(self.hazard_names, self.ra2ce_names))

    def _prepare_flooded_area(
        self, network: GeoDataFrame, src: rasterio.io.DatasetReader
    ) -> tuple[np.ndarray, list, STRtree | None]:
        """Read only the network's raster window and index its flooded pixels."""
        bounds = network.total_bounds
        if not np.isfinite(bounds).all():
            return np.array([], dtype=int), [], None

        window = geometry_window(src, [box(*bounds).__geo_interface__])
        raster_array = src.read(1, window=window)
        valid_pixels = src.read_masks(1, window=window) > 0
        flooded_mask = valid_pixels & np.isfinite(raster_array) & (raster_array > 0)

        active_rows = np.flatnonzero(flooded_mask.any(axis=1))
        active_cols = np.flatnonzero(flooded_mask.any(axis=0))
        if not len(active_rows):
            return np.array([], dtype=int), [], None

        row_start, row_stop = active_rows[0], active_rows[-1] + 1
        col_start, col_stop = active_cols[0], active_cols[-1] + 1
        flooded_window = flooded_mask[row_start:row_stop, col_start:col_stop]
        flooded_transform = src.window_transform(window) * Affine.translation(
            col_start, row_start
        )
        flooded_geometries = [
            shape(geometry)
            for geometry, _ in shapes(
                flooded_window.astype(np.uint8),
                mask=flooded_window,
                transform=flooded_transform,
            )
        ]
        if not flooded_geometries:
            return np.array([], dtype=int), [], None

        pairs = network.sindex.query(flooded_geometries, predicate="intersects")
        candidate_indices = (
            np.unique(pairs[1]) if pairs.size else np.array([], dtype=int)
        )
        return candidate_indices, flooded_geometries, STRtree(flooded_geometries)

    def _overlay_candidate_values(
        self,
        network: GeoDataFrame,
        candidate_indices: np.ndarray,
        flooded_geometries: list,
        flooded_tree: STRtree,
        hazard_tif_file: Path,
        hazard_name: str,
        include_all_stats: bool = False,
    ) -> tuple[list[dict], list[float]]:
        geometries = [network.geometry.iloc[index] for index in candidate_indices]
        if include_all_stats:
            flood_stats = zonal_stats(
                geometries,
                str(hazard_tif_file),
                all_touched=True,
                stats="min max",
                add_stats={"mean": get_valid_mean},
            )
            stat_keys = ("min", "max", "mean")
        elif self.hazard_aggregate_wl == "mean":
            flood_stats = zonal_stats(
                geometries,
                str(hazard_tif_file),
                all_touched=True,
                add_stats={"mean": get_valid_mean},
            )
            stat_keys = (self.hazard_aggregate_wl,)
        else:
            flood_stats = zonal_stats(
                geometries,
                str(hazard_tif_file),
                all_touched=True,
                stats=f"{self.hazard_aggregate_wl}",
            )
            stat_keys = (self.hazard_aggregate_wl,)

        hazard_values = [
            {key: stats[key] if stats[key] else 0 for key in stat_keys}
            for stats in flood_stats
        ]
        fractions = []
        for line in tqdm(
            geometries,
            total=len(geometries),
            desc="Fraction with hazard overlay with " + hazard_name,
        ):
            if line.length == 0:
                fractions.append(0)
                continue
            intersections = (
                line.intersection(flooded_geometries[index]).length
                for index in flooded_tree.query(line)
            )
            fractions.append(sum(intersections) / line.length)
        return hazard_values, fractions

    def _from_networkx(self, hazard_overlay: Graph) -> Graph:
        """Overlays the hazard raster over the road segments graph.

        Args:
            *hf* (list of Pathlib paths) : #not sure if this is needed as argument if we also read if from the config
            *graph* (NetworkX Graph) : NetworkX graph with geometries that will be intersected with the hazard map raster.

        Returns:
            *graph* (NetworkX Graph) : NetworkX graph with hazard values
        """
        # TODO apply multiprocessing?
        # from tqdm import (
        #     tqdm,  # somehow this only works when importing here and not at the top of the file
        # )

        # Verify the graph type (networkx)
        assert isinstance(hazard_overlay, Graph)
        extent_graph = get_graph_edges_extent(hazard_overlay)

        # Get all edge geometries
        edges_geoms = get_edges_geoms(hazard_overlay)

        def overlay_network_x(hazard_tif_file: Path, hazard_name: str, ra2ce_name: str):
            # Check if the hazard and graph extents overlap
            validate_extent_graph(extent_graph, hazard_tif_file)
            # Add a no-data value for the edges that do not have a geometry
            set_edge_attributes(
                hazard_overlay,
                {
                    (u, v, k): {ra2ce_name + "_" + self.hazard_aggregate_wl[:2]: nan}
                    for u, v, k, edata in hazard_overlay.edges.data(keys=True)
                    if "geometry" not in edata
                },
            )

            # Add the hazard values to the edges that do have a geometry
            gdf = GeoDataFrame(
                {"geometry": [edata["geometry"] for u, v, k, edata in edges_geoms]}
            )

            value_key = ra2ce_name + "_" + self.hazard_aggregate_wl[:2]
            fraction_key = ra2ce_name + "_fr"
            set_edge_attributes(
                hazard_overlay,
                {
                    (u, v, k): {value_key: 0.0, fraction_key: 0.0}
                    for u, v, k, _ in edges_geoms
                },
            )

            with rasterio.open(hazard_tif_file) as src:
                candidate_indices, flooded_geometries, flooded_tree = (
                    self._prepare_flooded_area(gdf, src)
                )
                logging.info(
                    "Hazard %s intersects %d of %d network edges",
                    hazard_name,
                    len(candidate_indices),
                    len(gdf),
                )
                if not len(candidate_indices):
                    return

                hazard_values, fractions = self._overlay_candidate_values(
                    gdf,
                    candidate_indices,
                    flooded_geometries,
                    flooded_tree,
                    hazard_tif_file,
                    hazard_name,
                )
                set_edge_attributes(
                    hazard_overlay,
                    {
                        (
                            edges_geoms[index][0],
                            edges_geoms[index][1],
                            edges_geoms[index][2],
                        ): {
                            value_key: value[self.hazard_aggregate_wl],
                            fraction_key: fraction,
                        }
                        for index, value, fraction in zip(
                            candidate_indices, hazard_values, fractions
                        )
                    },
                )

        self._overlay_hazard_files(overlay_network_x)
        return hazard_overlay

    def _from_geodataframe(self, hazard_overlay: GeoDataFrame):
        """Overlays the hazard raster over the road segments GeoDataFrame.

        Args:
            *graph* (GeoDataFrame) : GeoDataFrame that will be intersected with the hazard map raster.

        Returns:

        """
        assert isinstance(hazard_overlay, GeoDataFrame), "Network is not a GeoDataFrame"

        # Make sure none of the geometries is a nonetype object (this will raise an error in zonal_stats)
        empty_entries = hazard_overlay.loc[hazard_overlay.geometry.isnull()]
        if any(empty_entries):
            logging.warning(
                (
                    "Some geometries have NoneType objects (no coordinate information), namely: {}.".format(
                        empty_entries
                    )
                    + "This could be due to segmentation, and might cause an exception in hazard overlay"
                )
            )

        def overlay_geodataframe(
            hazard_tif_file: Path, hazard_name: str, ra2ce_name: str
        ):
            # Validate input
            # Check if network and raster overlap
            extent_graph = (
                hazard_overlay.total_bounds[0],
                hazard_overlay.total_bounds[2],
                hazard_overlay.total_bounds[1],
                hazard_overlay.total_bounds[3],
            )
            validate_extent_graph(extent_graph, hazard_tif_file)

            value_keys = {
                "min": ra2ce_name + "_mi",
                "max": ra2ce_name + "_ma",
                "mean": ra2ce_name + "_me",
            }
            fraction_key = ra2ce_name + "_fr"
            for value_key in value_keys.values():
                hazard_overlay[value_key] = 0.0
            hazard_overlay[fraction_key] = 0.0

            with rasterio.open(hazard_tif_file) as src:
                candidate_indices, flooded_geometries, flooded_tree = (
                    self._prepare_flooded_area(hazard_overlay, src)
                )
                logging.info(
                    "Hazard %s intersects %d of %d network geometries",
                    hazard_name,
                    len(candidate_indices),
                    len(hazard_overlay),
                )
                if not len(candidate_indices):
                    return

                hazard_values, fractions = self._overlay_candidate_values(
                    hazard_overlay,
                    candidate_indices,
                    flooded_geometries,
                    flooded_tree,
                    hazard_tif_file,
                    hazard_name,
                    include_all_stats=True,
                )
                for key, value_key in value_keys.items():
                    hazard_overlay.iloc[
                        candidate_indices, hazard_overlay.columns.get_loc(value_key)
                    ] = [values[key] for values in hazard_values]
                hazard_overlay.iloc[
                    candidate_indices, hazard_overlay.columns.get_loc(fraction_key)
                ] = fractions

        self._overlay_hazard_files(overlay_geodataframe)
        return hazard_overlay

    def _overlay_hazard_files(self, overlay_func: Callable[[str, str, str], None]):
        for i, (hn, rn) in enumerate(self._combined_names):
            overlay_func(self.hazard_tif_files[i], hn, rn)
