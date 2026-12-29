from collections import defaultdict
from itertools import combinations
from typing import Any

import networkx as nx
from networkx.algorithms import community

from app.models.models import Paper


def build_bibliometric_network(papers: list[Paper], network_type: str = "citation") -> dict[str, Any]:
    G = nx.Graph()

    if network_type == "citation":
        # Map external IDs -> paper node IDs
        id_map: dict[str, str] = {}
        for p in papers:
            nid = f"p_{p.id}"
            G.add_node(
                nid,
                label=p.title[:48] + ("..." if len(p.title) > 48 else ""),
                full_title=p.title,
                year=p.year,
                citations=p.citation_count,
                node_type="paper",
            )
            if p.openalex_id:
                id_map[p.openalex_id] = nid
            if p.semantic_scholar_id:
                id_map[p.semantic_scholar_id] = nid
            if p.normalized_doi:
                id_map[p.normalized_doi] = nid

        for p in papers:
            src = f"p_{p.id}"
            for ref in (p.references or [])[:20]:
                if ref in id_map and id_map[ref] != src:
                    G.add_edge(src, id_map[ref], weight=1)

        # Fallback: connect papers sharing venue/year or keywords if no direct citations exist in small sets
        if G.number_of_edges() == 0 and len(papers) > 1:
            for p1, p2 in combinations(papers, 2):
                shared = set(p1.keywords or []) & set(p2.keywords or [])
                if shared:
                    G.add_edge(f"p_{p1.id}", f"p_{p2.id}", weight=len(shared))

    elif network_type == "coauthorship":
        edge_weights: dict[tuple[str, str], int] = defaultdict(int)
        author_papers: dict[str, int] = defaultdict(int)
        for p in papers:
            authors = [a if isinstance(a, str) else str(a) for a in (p.authors or [])][:10]
            for a in authors:
                author_papers[a] += 1
            for a1, a2 in combinations(sorted(set(authors)), 2):
                edge_weights[(a1, a2)] += 1

        for author, count in author_papers.items():
            G.add_node(
                author,
                label=author,
                full_title=author,
                citations=count,
                node_type="author",
            )
        for (a1, a2), w in edge_weights.items():
            G.add_edge(a1, a2, weight=w)

    elif network_type == "cocitation":
        ref_to_papers: dict[str, list[str]] = defaultdict(list)
        for p in papers:
            nid = f"p_{p.id}"
            G.add_node(
                nid,
                label=p.title[:48] + ("..." if len(p.title) > 48 else ""),
                full_title=p.title,
                year=p.year,
                citations=p.citation_count,
                node_type="paper",
            )
            for ref in p.references or []:
                ref_to_papers[ref].append(nid)

        edge_weights: dict[tuple[str, str], int] = defaultdict(int)
        for pids in ref_to_papers.values():
            for p1, p2 in combinations(sorted(set(pids)), 2):
                edge_weights[(p1, p2)] += 1
        for (p1, p2), w in edge_weights.items():
            G.add_edge(p1, p2, weight=w)

    elif network_type == "keyword":
        kw_count: dict[str, int] = defaultdict(int)
        edge_weights: dict[tuple[str, str], int] = defaultdict(int)
        for p in papers:
            kws = [k.strip() for k in (p.keywords or []) if k and k.strip()]
            for k in kws:
                kw_count[k] += 1
            for k1, k2 in combinations(sorted(set(kws)), 2):
                edge_weights[(k1, k2)] += 1

        for kw, cnt in kw_count.items():
            G.add_node(kw, label=kw, full_title=kw, citations=cnt, node_type="keyword")
        for (k1, k2), w in edge_weights.items():
            G.add_edge(k1, k2, weight=w)

    # Community detection for cluster coloring
    cluster_map: dict[str, int] = {}
    if G.number_of_nodes() > 0 and G.number_of_edges() > 0:
        try:
            comms = list(community.greedy_modularity_communities(G))
            for idx, c in enumerate(comms):
                for node in c:
                    cluster_map[node] = idx
        except Exception:
            pass

    degrees = dict(G.degree())
    nodes = []
    for nid, attrs in G.nodes(data=True):
        deg = degrees.get(nid, 0)
        nodes.append(
            {
                "data": {
                    "id": nid,
                    "label": attrs.get("label", nid),
                    "full_title": attrs.get("full_title", nid),
                    "year": attrs.get("year"),
                    "citations": attrs.get("citations", 0),
                    "degree": deg,
                    "cluster": cluster_map.get(nid, 0),
                    "size": max(24, min(64, 24 + deg * 6)),
                }
            }
        )

    edges = []
    for idx, (u, v, attrs) in enumerate(G.edges(data=True)):
        edges.append(
            {
                "data": {
                    "id": f"e_{idx}",
                    "source": u,
                    "target": v,
                    "weight": attrs.get("weight", 1),
                }
            }
        )

    return {
        "network_type": network_type,
        "node_count": len(nodes),
        "edge_count": len(edges),
        "nodes": nodes,
        "edges": edges,
    }
