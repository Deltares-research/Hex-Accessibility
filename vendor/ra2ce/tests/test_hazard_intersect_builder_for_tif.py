"""
GNU GENERAL PUBLIC LICENSE
Version 3, 29 June 2007

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.
"""

from pathlib import Path

import networkx as nx
import numpy as np
import pytest
import rasterio
from affine import Affine
from geopandas import GeoDataFrame
from shapely.geometry import LineString

from ra2ce.network.hazard.hazard_intersect import (
    hazard_intersect_builder_for_tif as tif_overlay,
)
from ra2ce.network.hazard.hazard_intersect.hazard_intersect_builder_for_tif import (
    HazardIntersectBuilderForTif,
)


@pytest.fixture
def hazard_raster(tmp_path: Path) -> Path:
    raster_path = tmp_path / "hazard.tif"
    raster = np.zeros((4, 8), dtype=np.float32)
    raster[0, 1] = 2.0
    with rasterio.open(
        raster_path,
        "w",
        driver="GTiff",
        height=raster.shape[0],
        width=raster.shape[1],
        count=1,
        dtype=raster.dtype,
        crs="EPSG:3857",
        transform=Affine.translation(0, 4) * Affine.scale(1, -1),
        nodata=-9999,
    ) as dataset:
        dataset.write(raster, 1)
    return raster_path


def _builder(hazard_raster: Path) -> HazardIntersectBuilderForTif:
    return HazardIntersectBuilderForTif(
        hazard_aggregate_wl="max",
        hazard_names=["flood"],
        ra2ce_names=["H"],
        hazard_tif_files=[hazard_raster],
    )


def _track_zonal_geometry_count(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    processed_counts = []
    zonal_stats = tif_overlay.zonal_stats

    def track(vectors, *args, **kwargs):
        if isinstance(vectors, (list, tuple)):
            processed_counts.append(len(vectors))
        else:
            processed_counts.append(1)
        return zonal_stats(vectors, *args, **kwargs)

    monkeypatch.setattr(tif_overlay, "zonal_stats", track)
    return processed_counts


def test_networkx_overlay_only_processes_edges_in_flooded_area(
    hazard_raster: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lines = [
        LineString([(0, 3.5), (4, 3.5)]),
        LineString([(5, 3.5), (7, 3.5)]),
    ]
    graph = nx.MultiGraph()
    graph.add_edge(0, 1, geometry=lines[0])
    graph.add_edge(1, 2, geometry=lines[1])
    processed_counts = _track_zonal_geometry_count(monkeypatch)

    result = _builder(hazard_raster)._from_networkx(graph)

    assert processed_counts == [1]
    assert result[0][1][0]["H_ma"] == 2.0
    assert result[0][1][0]["H_fr"] == pytest.approx(0.25)
    assert result[1][2][0]["H_ma"] == 0
    assert result[1][2][0]["H_fr"] == 0


def test_geodataframe_overlay_only_processes_flooded_edges_and_keeps_all_stats(
    hazard_raster: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    network = GeoDataFrame(
        {
            "geometry": [
                LineString([(0, 3.5), (4, 3.5)]),
                LineString([(5, 3.5), (7, 3.5)]),
            ]
        },
        crs="EPSG:3857",
    )
    processed_counts = _track_zonal_geometry_count(monkeypatch)

    result = _builder(hazard_raster)._from_geodataframe(network)

    assert processed_counts == [1]
    assert result.loc[0, "H_ma"] == 2.0
    assert result.loc[0, "H_fr"] == pytest.approx(0.25)
    assert result.loc[0, "H_mi"] == 0
    assert result.loc[0, "H_me"] == pytest.approx(0.5)
    assert result.loc[1, "H_ma"] == 0
    assert result.loc[1, "H_fr"] == 0
