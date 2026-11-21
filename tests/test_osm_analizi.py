import networkx as nx
from evroute.osm_analizi import graph_quality_report, largest_scc


def _toy():
    G = nx.MultiDiGraph()
    for u, v in [(1, 2), (2, 3), (3, 1)]:
        G.add_edge(u, v, length=100.0, highway="residential", oneway=True)
    G.add_edge(3, 4, length=50.0, highway=["primary", "secondary"],
               maxspeed="50", tunnel="yes", oneway=True)
    return G


def test_largest_scc_drops_dead_end():
    assert set(largest_scc(_toy()).nodes) == {1, 2, 3}


def test_quality_report_counts():
    G = _toy()
    r = graph_quality_report(G, largest_scc(G))
    assert r["n_nodes"] == 4 and r["n_edges"] == 4
    assert r["n_scc_nodes"] == 3
    assert r["share_missing_maxspeed"] == 0.75
    assert r["n_tunnel_edges"] == 1
    assert abs(r["total_length_km"] - 0.35) < 1e-9
    assert r["highway_counts"]["residential"] == 3
    assert r["highway_counts"]["primary"] == 1
