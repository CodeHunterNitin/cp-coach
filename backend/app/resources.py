"""Static tag -> learning resource map (CP-Algorithms / USACO Guide)."""
from __future__ import annotations

TAG_RESOURCES: dict[str, tuple[str, str]] = {
    "implementation": ("USACO Guide: Simulation", "https://usaco.guide/bronze/simulation"),
    "brute force": ("USACO Guide: Complete Search", "https://usaco.guide/bronze/intro-complete"),
    "constructive algorithms": ("USACO Guide: Ad Hoc", "https://usaco.guide/bronze/ad-hoc"),
    "math": ("CP-Algorithms: Algebra", "https://cp-algorithms.com/algebra/binary-exp.html"),
    "greedy": ("USACO Guide: Greedy with Sorting", "https://usaco.guide/silver/greedy-sorting"),
    "sortings": ("USACO Guide: Custom Comparators", "https://usaco.guide/silver/sorting-custom"),
    "binary search": ("USACO Guide: Binary Search", "https://usaco.guide/silver/binary-search"),
    "two pointers": ("USACO Guide: Two Pointers", "https://usaco.guide/silver/two-pointers"),
    "dp": ("USACO Guide: Intro to DP", "https://usaco.guide/gold/intro-dp"),
    "graphs": ("USACO Guide: Graph Traversal", "https://usaco.guide/silver/graph-traversal"),
    "dfs and similar": ("CP-Algorithms: Depth First Search", "https://cp-algorithms.com/graph/depth-first-search.html"),
    "shortest paths": ("CP-Algorithms: Dijkstra", "https://cp-algorithms.com/graph/dijkstra.html"),
    "dsu": ("CP-Algorithms: Disjoint Set Union", "https://cp-algorithms.com/data_structures/disjoint_set_union.html"),
    "data structures": ("CP-Algorithms: Segment Tree", "https://cp-algorithms.com/data_structures/segment_tree.html"),
    "trees": ("USACO Guide: Intro to Tree Algorithms", "https://usaco.guide/silver/intro-tree"),
    "number theory": ("CP-Algorithms: Sieve of Eratosthenes", "https://cp-algorithms.com/algebra/sieve-of-eratosthenes.html"),
    "combinatorics": ("CP-Algorithms: Binomial Coefficients", "https://cp-algorithms.com/combinatorics/binomial-coefficients.html"),
    "strings": ("CP-Algorithms: Prefix Function", "https://cp-algorithms.com/string/prefix-function.html"),
    "hashing": ("CP-Algorithms: String Hashing", "https://cp-algorithms.com/string/string-hashing.html"),
    "geometry": ("CP-Algorithms: Basic Geometry", "https://cp-algorithms.com/geometry/basic-geometry.html"),
    "divide and conquer": ("CP-Algorithms: Divide and Conquer DP", "https://cp-algorithms.com/dynamic_programming/divide-and-conquer-dp.html"),
    "bitmasks": ("USACO Guide: Bitmask DP", "https://usaco.guide/gold/dp-bitmasks"),
    "probabilities": ("USACO Guide: Expected Value", "https://usaco.guide/adv/prob"),
    "games": ("CP-Algorithms: Sprague-Grundy", "https://cp-algorithms.com/game_theory/sprague-grundy-nim.html"),
    "interactive": ("Codeforces: Interactive problems guide", "https://codeforces.com/blog/entry/45307"),
    "flows": ("CP-Algorithms: Maximum Flow", "https://cp-algorithms.com/graph/edmonds_karp.html"),
    "graph matchings": ("CP-Algorithms: Kuhn's Matching", "https://cp-algorithms.com/graph/kuhn_maximum_bipartite_matching.html"),
    "fft": ("CP-Algorithms: FFT", "https://cp-algorithms.com/algebra/fft.html"),
    "matrices": ("CP-Algorithms: Matrix Exponentiation", "https://cp-algorithms.com/algebra/binary-exp.html#applications"),
    "string suffix structures": ("CP-Algorithms: Suffix Array", "https://cp-algorithms.com/string/suffix-array.html"),
    "ternary search": ("CP-Algorithms: Ternary Search", "https://cp-algorithms.com/num_methods/ternary_search.html"),
    "meet-in-the-middle": ("USACO Guide: Meet in the Middle", "https://usaco.guide/gold/meet-in-the-middle"),
    "2-sat": ("CP-Algorithms: 2-SAT", "https://cp-algorithms.com/graph/2SAT.html"),
}


def resource_for(tag: str) -> tuple[str | None, str | None]:
    name_url = TAG_RESOURCES.get(tag)
    return (name_url[0], name_url[1]) if name_url else (None, None)
