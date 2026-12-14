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
from dataclasses import dataclass

import networkx as nx
from osmnx.simplification import simplify_graph
from shapely.geometry import LineString, Point

from ra2ce.network.networks_utils import add_x_y_to_nodes

NxGraph = nx.Graph | nx.MultiGraph | nx.MultiDiGraph


@dataclass(kw_only=True)
class NetworkSimplificationWithoutAttributeExclusion:
    """
    Simplifies a network with the `osmnx.simplification` functionality.
    """

    nx_graph: NxGraph

    def simplify_graph(
        self,
    ) -> nx.Graph:
        """
        Simplify the graph after adding missing x and y attributes to nodes

        Returns:
            nx.Graph: Simplified graph
        """
        _complex_graph = add_x_y_to_nodes(self.nx_graph)
        _simple_graph = simplify_graph(
            _complex_graph, remove_rings=True, track_merged=True
        )

        for _, _, _, data in _simple_graph.edges(keys=True, data=True):
            merged_edges = data.pop("merged_edges", None)
            if not merged_edges:
                continue

            coordinates = []
            for u, v in merged_edges:
                edge_data = next(iter(_complex_graph.get_edge_data(u, v).values()))
                start = Point(
                    _complex_graph.nodes[u]["x"], _complex_graph.nodes[u]["y"]
                )
                end = Point(
                    _complex_graph.nodes[v]["x"], _complex_graph.nodes[v]["y"]
                )
                geometry = edge_data.get("geometry")
                if geometry is None:
                    segment = [start.coords[0], end.coords[0]]
                else:
                    if not isinstance(geometry, LineString) or geometry.is_empty:
                        raise ValueError(f"Invalid geometry for edge {u!r} to {v!r}")
                    segment = list(geometry.coords)
                    forward = start.distance(Point(segment[0])) + end.distance(
                        Point(segment[-1])
                    )
                    reverse = start.distance(Point(segment[-1])) + end.distance(
                        Point(segment[0])
                    )
                    if reverse < forward:
                        segment.reverse()

                if coordinates and coordinates[-1] == segment[0]:
                    coordinates.extend(segment[1:])
                else:
                    coordinates.extend(segment)

            data["geometry"] = LineString(coordinates)

        logging.info(
            "Graph simplified from %s to %s nodes and %s to %s edges.",
            _complex_graph.number_of_nodes(),
            _simple_graph.number_of_nodes(),
            _complex_graph.number_of_edges(),
            _simple_graph.number_of_edges(),
        )

        return _simple_graph
