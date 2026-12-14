import geopandas as gpd
import networkx as nx
from shapely.geometry import LineString

from ra2ce.network.exporters.multi_graph_network_exporter import (
    MultiGraphNetworkExporter,
)
from ra2ce.network.network_simplification.network_simplification_without_attribute_exclusion import (
    NetworkSimplificationWithoutAttributeExclusion,
)


def _make_graph(second_geometry=True):
    graph = nx.MultiDiGraph(crs="EPSG:4326")
    for node in range(3):
        graph.add_node(node, x=float(node), y=0.0)
    first = LineString([(0, 0), (0.5, 0.4), (1, 0)])
    second = LineString([(2, 0), (1.5, -0.4), (1, 0)])
    for u, v, geometry in (
        (0, 1, first),
        (1, 0, first),
        (1, 2, second if second_geometry else None),
        (2, 1, second if second_geometry else None),
    ):
        graph.add_edge(u, v, length=1.0, geometry=geometry)
    return graph


def test_simplification_preserves_curves_in_both_directions_and_export(tmp_path):
    graph = _make_graph()
    simplified = NetworkSimplificationWithoutAttributeExclusion(
        nx_graph=graph
    ).simplify_graph()
    expected = [(0, 0), (0.5, 0.4), (1, 0), (1.5, -0.4), (2, 0)]

    assert list(simplified[0][2][0]["geometry"].coords) == expected
    assert list(simplified[2][0][0]["geometry"].coords) == expected[::-1]
    assert "merged_edges" not in simplified[0][2][0]
    assert graph.number_of_edges() == 4

    MultiGraphNetworkExporter(basename="base_graph").export_to_gpkg(
        tmp_path, simplified
    )
    edges = gpd.read_file(tmp_path / "base_graph_edges.gpkg")
    assert any(list(geom.coords) == expected for geom in edges.geometry)


def test_simplification_preserves_curves_when_another_edge_lacks_geometry():
    simplified = NetworkSimplificationWithoutAttributeExclusion(
        nx_graph=_make_graph(second_geometry=False)
    ).simplify_graph()

    assert list(simplified[0][2][0]["geometry"].coords) == [
        (0, 0),
        (0.5, 0.4),
        (1, 0),
        (2, 0),
    ]


def test_simplification_leaves_unmerged_edge_geometry_unchanged():
    graph = _make_graph()
    graph.remove_node(2)
    original = graph[0][1][0]["geometry"]

    simplified = NetworkSimplificationWithoutAttributeExclusion(
        nx_graph=graph
    ).simplify_graph()

    assert simplified[0][1][0]["geometry"].equals_exact(original, 0)
