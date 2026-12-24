import ast
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import geopandas as gpd
import networkx as nx
from shapely.geometry import Point

import deduplicate_nodes_optimized
from deduplicate_nodes_optimized import remove_duplicate_nodes_spatial


class SpatialDeduplicationTests(unittest.TestCase):
    def test_progress_bar_respects_verbose(self):
        graph = nx.MultiGraph()
        graph.add_node(1)
        nodes = gpd.GeoDataFrame({"node": [1]}, geometry=[Point(0, 0)], crs="EPSG:28992")
        for verbose in (False, True):
            with self.subTest(verbose=verbose), patch.object(
                deduplicate_nodes_optimized, "tqdm", side_effect=lambda values, **kwargs: values
            ) as progress:
                remove_duplicate_nodes_spatial(graph, nodes, 1, verbose)
                self.assertEqual(progress.call_args.kwargs["disable"], not verbose)
                self.assertEqual(progress.call_args.kwargs["desc"], "Finding duplicate nodes")

    def test_notebook_deduplicates_after_splitting_and_not_after_filtering(self):
        path = Path(__file__).resolve().parents[1] / "scripts" / "3.Accessibility_method.ipynb"
        notebook = json.loads(path.read_text(encoding="utf-8"))
        sources = ["".join(cell["source"]) for cell in notebook["cells"] if cell["cell_type"] == "code"]
        base = next(source for source in sources if "G_filtered = remove_small_components" in source)
        hazard = next(source for source in sources if "G_hazard = filter_hazard_graph(" in source)
        ast.parse(base)
        ast.parse(hazard)
        self.assertLess(base.index("split_all_edges_through_cells("), base.index("remove_duplicate_nodes_spatial("))
        self.assertNotIn("remove_duplicate_nodes_", hazard)

    def test_node_column_and_parallel_edges_are_preserved(self):
        graph = nx.MultiGraph()
        graph.add_node(100, geometry=Point(0, 0), label="representative")
        graph.add_node(200, geometry=Point(0.5, 0), label="duplicate")
        graph.add_node(300, geometry=Point(5, 0))
        graph.add_edge(100, 300, key=0, hazard=1)
        graph.add_edge(200, 300, key=0, hazard=2)
        graph.add_edge(100, 200, key=0, hazard=3)
        nodes = gpd.GeoDataFrame(
            {"node": [100, 200, 300]},
            geometry=[Point(0, 0), Point(0.5, 0), Point(5, 0)],
            crs="EPSG:28992",
        )

        result, result_nodes = remove_duplicate_nodes_spatial(graph, nodes, 1, False)

        self.assertEqual(set(result), {100, 300})
        self.assertEqual(result_nodes["node"].tolist(), [100, 300])
        self.assertEqual(result.nodes[100]["label"], "representative")
        self.assertEqual(sorted(data["hazard"] for _, _, data in result.edges(data=True)), [1, 2, 3])
        self.assertEqual(len(graph), 3)

    def test_overlapping_neighborhoods_do_not_remove_representatives(self):
        graph = nx.MultiGraph()
        graph.add_nodes_from([30, 20, 10])
        nodes = gpd.GeoDataFrame(
            geometry=[Point(0, 0), Point(0.75, 0), Point(1.5, 0)],
            index=[30, 20, 10],
            crs="EPSG:28992",
        )

        result, result_nodes = remove_duplicate_nodes_spatial(graph, nodes, 1, False)

        self.assertEqual(set(result), {20, 10})
        self.assertEqual(set(result_nodes.index), {20, 10})

    def test_zero_tolerance_and_invalid_node_ids(self):
        graph = nx.MultiGraph()
        graph.add_nodes_from([7, 9])
        nodes = gpd.GeoDataFrame(
            {"node": [7, 9]}, geometry=[Point(1, 1), Point(1, 1)], crs="EPSG:28992"
        )
        result, _ = remove_duplicate_nodes_spatial(graph, nodes, 0, False)
        self.assertEqual(set(result), {7})
        nodes.loc[1, "node"] = 99
        with self.assertRaisesRegex(ValueError, "absent from the graph"):
            remove_duplicate_nodes_spatial(graph, nodes, 1, False)


if __name__ == "__main__":
    unittest.main()
