import ast
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import geopandas as gpd
import networkx as nx
import pandas as pd
import shapely as _shp
from pyproj import Transformer
from shapely.geometry import LineString, Point, box
from shapely.ops import substring as shp_substring, transform as shp_transform
from tqdm import tqdm

from deduplicate_nodes_optimized import remove_duplicate_nodes_spatial


def load_helpers():
    notebook_path = Path(__file__).resolve().parents[1] / "scripts" / "3.Accessibility_method.ipynb"
    with notebook_path.open(encoding="utf-8") as file:
        notebook = json.load(file)
    namespace = dict(globals())
    names = {
        "get_node_geometry", "get_edge_geometry", "project_graph_coords",
        "build_edge_gdf", "build_edge_gdf_multigraph",
        "split_all_edges_through_cells", "export_graph_to_gpkg",
        "load_previous_grid", "compute_differences_from_baseline", "normalize_edge_geometries",
    }
    for cell in notebook["cells"]:
        if cell["cell_type"] != "code":
            continue
        for definition in ast.parse("".join(cell["source"])).body:
            if isinstance(definition, ast.FunctionDef) and definition.name in names:
                module = ast.Module(body=[definition], type_ignores=[])
                exec(compile(module, str(notebook_path), "exec"), namespace)
    return namespace


class AccessibilityGeometryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.helpers = load_helpers()

    def make_graph(self):
        graph = nx.MultiGraph()
        graph.add_node(1, x=4.9, y=52.37)
        graph.add_node(2, x=4.901, y=52.371)
        graph.add_edge(1, 2)
        return graph

    def test_missing_geometry_is_persisted_in_source_crs(self):
        graph = self.make_graph()
        curved = LineString([(4.9, 52.37), (4.901, 52.37), (4.901, 52.371)])
        graph.add_edge(1, 2, geometry=curved)
        self.helpers["project_graph_coords"](graph, "EPSG:4326", "EPSG:28992")
        self.assertEqual(list(graph.edges[1, 2, 0]["geometry"].coords),
                         [(4.9, 52.37), (4.901, 52.371)])
        self.assertTrue(graph.edges[1, 2, 1]["geometry"].equals(curved))
        for name in ("build_edge_gdf", "build_edge_gdf_multigraph"):
            edges = self.helpers[name](graph, "EPSG:28992")
            self.assertTrue(edges.is_valid.all())
            self.assertFalse(edges.geometry.is_empty.any())
            self.assertTrue(all(10000 < x < 300000 for x in edges.total_bounds[::2]))

    def test_metre_edge_geometries_are_converted_back_to_lon_lat(self):
        transformer = Transformer.from_crs(4326, 28992, always_xy=True)
        metre_line = LineString([transformer.transform(4.9, 52.37), transformer.transform(4.901, 52.371)])
        lonlat_line = LineString([(4.9, 52.37), (4.901, 52.371)])
        graph = nx.MultiGraph()
        graph.add_node(1, x=4.9, y=52.37)
        graph.add_node(2, x=4.901, y=52.371)
        graph.add_edge(1, 2, key="metre", geometry=metre_line)
        graph.add_edge(1, 2, key="lonlat", geometry=lonlat_line)
        self.helpers["normalize_edge_geometries"](graph, "EPSG:4326", "EPSG:28992")
        self.assertTrue(graph.edges[1, 2, "metre"]["geometry"].equals_exact(lonlat_line, 1e-6))
        self.assertTrue(graph.edges[1, 2, "lonlat"]["geometry"].equals_exact(lonlat_line, 1e-6))

        graph = self.make_graph()
        self.helpers["project_graph_coords"](graph, "EPSG:4326", "EPSG:28992")
        edges = self.helpers["build_edge_gdf_multigraph"](graph, "EPSG:28992")
        midpoint = edges.geometry.iloc[0].interpolate(0.5, normalized=True)
        grid = gpd.GeoDataFrame(
            {"centroid": [midpoint]},
            geometry=[box(midpoint.x - 10, midpoint.y - 10, midpoint.x + 10, midpoint.y + 10)],
            crs="EPSG:28992",
        )
        nodes = gpd.GeoDataFrame(
            [{"node": node, "geometry": data["geometry"]} for node, data in graph.nodes(data=True)],
            crs="EPSG:4326",
        ).to_crs("EPSG:28992")
        graph, nodes, _ = self.helpers["split_all_edges_through_cells"](
            grid, graph, nodes, "EPSG:28992"
        )
        self.assertEqual(graph.number_of_nodes(), 3)
        self.assertEqual(graph.number_of_edges(), 2)
        self.assertTrue(all(data["geometry"] is not None for _, _, data in graph.edges(data=True)))

    def test_parallel_edges_create_split_nodes_which_deduplicate_before_hazard_filter(self):
        graph = self.make_graph()
        graph.edges[1, 2, 0].update(EV_ma=0.0, EV_fr=1.0)
        graph.add_edge(1, 2, EV_ma=1.0, EV_fr=1.0)
        self.helpers["project_graph_coords"](graph, "EPSG:4326", "EPSG:28992")
        edges = self.helpers["build_edge_gdf_multigraph"](graph, "EPSG:28992")
        midpoint = edges.geometry.iloc[0].interpolate(0.5, normalized=True)
        grid = gpd.GeoDataFrame(
            {"centroid": [midpoint]},
            geometry=[box(midpoint.x - 10, midpoint.y - 10, midpoint.x + 10, midpoint.y + 10)],
            crs="EPSG:28992",
        )
        nodes = gpd.GeoDataFrame(
            [{"node": node, "geometry": data["geometry"]} for node, data in graph.nodes(data=True)],
            crs="EPSG:4326",
        ).to_crs("EPSG:28992")

        graph, nodes, _ = self.helpers["split_all_edges_through_cells"](grid, graph, nodes, "EPSG:28992")
        self.assertEqual(len(graph), 4)
        graph, nodes = remove_duplicate_nodes_spatial(graph, nodes, tolerance=1.0, verbose=False)

        self.assertEqual(len(graph), 3)
        self.assertEqual(graph.number_of_edges(), 4)
        self.assertEqual(set(graph), set(nodes["node"]))
        hazard = graph.copy()
        hazard.remove_edges_from(
            [(u, v, k) for u, v, k, data in hazard.edges(keys=True, data=True) if data["EV_ma"] > 0.1]
        )
        self.assertEqual(hazard.number_of_edges(), 2)
        self.assertTrue(nx.has_path(hazard, 1, 2))

    def test_export_round_trip_contains_projected_line_geometry(self):
        graph = self.make_graph()
        with tempfile.TemporaryDirectory() as directory:
            self.helpers["export_graph_to_gpkg"](graph, Path(directory), "test")
            edges = gpd.read_file(Path(directory) / "test.gpkg", layer="test_edges")
            nodes = gpd.read_file(Path(directory) / "test.gpkg", layer="test_nodes")
            self.assertEqual(len(edges), 1)
            self.assertEqual(len(nodes), 2)
            self.assertEqual(edges.geometry.iloc[0].geom_type, "LineString")
            self.assertTrue(edges.is_valid.all())
            expected = Transformer.from_crs(4326, 28992, always_xy=True).transform(4.9, 52.37)
            self.assertLess(Point(edges.geometry.iloc[0].coords[0]).distance(Point(expected)), 0.001)

    def test_export_skips_degenerate_self_loop_edges(self):
        graph = self.make_graph()
        graph.add_edge(1, 1)
        with tempfile.TemporaryDirectory() as directory:
            self.helpers["export_graph_to_gpkg"](graph, Path(directory), "loops")
            edges = gpd.read_file(Path(directory) / "loops.gpkg", layer="loops_edges")
        self.assertEqual(len(edges), 1)
        self.assertTrue(edges.is_valid.all())

    def test_projected_only_coordinates_are_not_mislabeled(self):
        graph = nx.MultiGraph()
        graph.add_node(1, x_m=120000, y_m=480000)
        with self.assertRaisesRegex(ValueError, "source-CRS"):
            self.helpers["get_node_geometry"](graph, 1)

    def test_previous_grid_preserves_baseline_and_replaces_hazard_results(self):
        saved = gpd.GeoDataFrame(
            {
                "avg_distance_no_flood": [100.0],
                "reachable_cells_no_flood": [2],
                "avg_distance_hazard": [999.0],
                "reachable_cells_hazard": [0],
                "nearest_node_hazard": [10],
                "distance_diff": [899.0],
                "reachable_diff": [2],
                "flooded_reachability": [0.0],
                "custom_column": ["keep"],
            },
            geometry=[box(0, 0, 10, 10)],
            crs="EPSG:28992",
        )
        with patch.object(gpd, "read_parquet", return_value=saved.copy()):
            grid = self.helpers["load_previous_grid"]("previous.parquet", "EPSG:28992")
        self.assertEqual(grid["avg_distance_no_flood"].tolist(), [100.0])
        self.assertEqual(grid["reachable_cells_no_flood"].tolist(), [2])
        self.assertEqual(grid["custom_column"].tolist(), ["keep"])
        self.assertTrue(grid["centroid"].iloc[0].equals(Point(5, 5)))
        for column in ("nearest_node_hazard", "avg_distance_hazard", "reachable_cells_hazard",
                       "distance_diff", "reachable_diff", "flooded_reachability"):
            self.assertNotIn(column, grid)
        grid["avg_distance_hazard"] = [150.0]
        grid["reachable_cells_hazard"] = [1]
        grid = self.helpers["compute_differences_from_baseline"](grid, "hazard")
        self.assertEqual(grid["distance_diff"].tolist(), [50.0])
        self.assertEqual(grid["reachable_diff"].tolist(), [1])
        self.assertEqual(saved["avg_distance_hazard"].tolist(), [999.0])

    def test_previous_grid_rejects_incompatible_input(self):
        saved = gpd.GeoDataFrame(
            {"avg_distance_no_flood": [100.0], "reachable_cells_no_flood": [2]},
            geometry=[box(0, 0, 10, 10)],
            crs="EPSG:28992",
        )
        cases = [
            saved.drop(columns="avg_distance_no_flood"),
            saved.to_crs("EPSG:4326"),
            pd.concat([saved, saved]),
        ]
        for invalid in cases:
            with self.subTest(columns=list(invalid.columns), crs=invalid.crs):
                with patch.object(gpd, "read_parquet", return_value=invalid):
                    with self.assertRaises(ValueError):
                        self.helpers["load_previous_grid"]("previous.parquet", "EPSG:28992")


if __name__ == "__main__":
    unittest.main()
