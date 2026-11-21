from __future__ import annotations
from collections import Counter
import networkx as nx

_FALSY = {"no", "false", "0", ""}


def _as_list(v):
    if v is None:
        return []
    if isinstance(v, (list, tuple, set)):
        return list(v)
    return [v]


def _present(v) -> bool:
    vals = [str(x).strip().lower() for x in _as_list(v)]
    return bool(vals) and not all(x in _FALSY for x in vals)


def largest_scc(G):
    """En büyük güçlü bağlı bileşeni kopyalayarak döndürür."""
    if G.number_of_nodes() == 0:
        raise ValueError("Boş yol ağının güçlü bağlı bileşeni hesaplanamaz.")
    nodes = max(nx.strongly_connected_components(G), key=len)
    return G.subgraph(nodes).copy()


def graph_quality_report(G, G_scc=None) -> dict:
    n = G.number_of_nodes()
    m = G.number_of_edges()
    hw = Counter()
    missing_speed = oneway = tunnel = bridge = 0
    length_m = 0.0
    for _, _, d in G.edges(data=True):
        lst = _as_list(d.get("highway"))
        hw[str(lst[0]) if lst else "unknown"] += 1
        if not _as_list(d.get("maxspeed")):
            missing_speed += 1
        if _present(d.get("oneway")):
            oneway += 1
        if _present(d.get("tunnel")):
            tunnel += 1
        if _present(d.get("bridge")):
            bridge += 1
        length_m += float(d.get("length", 0.0) or 0.0)
    rep = {
        "n_nodes": n,
        "n_edges": m,
        "total_length_km": length_m / 1000.0,
        "share_missing_maxspeed": (missing_speed / m) if m else None,
        "share_oneway": (oneway / m) if m else None,
        "n_tunnel_edges": tunnel,
        "n_bridge_edges": bridge,
        "highway_counts": dict(hw),
    }
    if G_scc is not None:
        rep["n_scc_nodes"] = G_scc.number_of_nodes()
        rep["scc_node_share"] = (G_scc.number_of_nodes() / n) if n else None
    return rep
