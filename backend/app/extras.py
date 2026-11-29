"""Per-problem helpers: progressive hints, expected solving time and solution/editorial links.

Hints are built from the problem's topics and difficulty (Codeforces blocks automated reads of problem
statements and editorials, and CSES has no official editorials), so they nudge toward the right technique
rather than spelling out a specific solution.
"""
from __future__ import annotations

import hashlib
from urllib.parse import quote_plus

from .sources.base import Problem

# tag -> (direction question, technique nudge, approach outline)
TAG_HINTS: dict[str, list[tuple[str, str, str]]] = {
    "greedy": [
        ("Is there a choice that is always safe to make first, such as the smallest, largest or earliest item?",
         "Try sorting by the quantity that decides the choice, then make the locally best move each step.",
         "Prove it with an exchange argument: if an optimal answer differs from yours, swapping toward your choice is never worse."),
        ("What happens if you always take the option that leaves the most room for later choices?",
         "Sort, then sweep once, keeping only a small amount of state such as a running sum or the last chosen end.",
         "Many greedy problems are 'sort + one pass' in O(n log n). Check small counterexamples by hand before coding."),
    ],
    "dp": [
        ("Can the answer for a big input be built from answers to smaller versions of the same question?",
         "Define dp[i] (or dp[i][j]) in one sentence: 'the best/number of ways for the first i items when …'.",
         "Write the transition from the last decision made, set base cases, and check the state count times the transition cost fits the limits."),
        ("What is the last step of an optimal solution, and what remains after removing it?",
         "Look for a state that captures everything the future depends on, such as position, remaining capacity or last value used.",
         "Fill the table in an order where every dependency is computed first. Reduce memory with rolling arrays if needed."),
    ],
    "math": [
        ("Try small cases by hand. Do you see a formula or pattern?",
         "Rewrite the condition algebraically. Parity, divisibility or sums often collapse the problem.",
         "Look for an O(1) or O(log n) closed form, and watch for overflow (use 64-bit integers)."),
    ],
    "number theory": [
        ("Does the condition depend on divisors, gcd, primes or remainders?",
         "Factorise, or think in terms of gcd/lcm. A sieve up to the maximum value often helps.",
         "Typical tools: sieve O(n log log n), gcd in O(log n), modular inverse via fast exponentiation for prime moduli."),
    ],
    "combinatorics": [
        ("Can you count the complement, or count by fixing one element first?",
         "Express the count with binomial coefficients, or split into cases that don't overlap.",
         "Precompute factorials and inverse factorials modulo the prime to answer each nCr in O(1)."),
    ],
    "binary search": [
        ("If an answer x works, does every larger (or smaller) x also work?",
         "Binary search on the answer and write a check(x) function that decides feasibility.",
         "Total cost is O(log(range) * cost of check). Be careful with the boundaries and with overflow in mid."),
    ],
    "two pointers": [
        ("If you move the left end forward, can the right end ever need to move backward?",
         "Keep a window [l, r] and maintain its sum or counts as both ends move monotonically.",
         "Each pointer moves at most n times, so the whole scan is O(n), often after an O(n log n) sort."),
    ],
    "sortings": [
        ("Would the problem become easier if the input were in sorted order?",
         "Sort by the right key (sometimes a pair or a custom comparator), then reason about neighbours.",
         "After sorting, a single sweep or binary search usually finishes the job in O(n log n)."),
    ],
    "graphs": [
        ("What are the nodes and what are the edges? Draw the small sample.",
         "Model it as a graph and think about connectivity, reachability or cycles.",
         "BFS/DFS in O(n + m) covers most of these. Build an adjacency list and mark visited nodes."),
    ],
    "dfs and similar": [
        ("Can you explore everything reachable from one start and record what you see?",
         "Use DFS/BFS, possibly storing entry/exit order, depth or the parent of each node.",
         "Recursion depth can overflow on long paths: use an explicit stack for n around 2e5."),
    ],
    "shortest paths": [
        ("Is this really a 'minimum cost to get from A to B' question in disguise?",
         "Unweighted means BFS. Non-negative weights means Dijkstra. Negative edges mean Bellman-Ford.",
         "Dijkstra with a priority queue runs in O((n + m) log n). Sometimes you add a dimension to the state (node, extra info)."),
    ],
    "trees": [
        ("Root the tree. What does each subtree need to tell its parent?",
         "Compute values bottom-up with a DFS (subtree sizes, depths, best path through a node).",
         "Tree DP is usually O(n). For path queries think about LCA with binary lifting in O(log n)."),
    ],
    "dsu": [
        ("Are you repeatedly merging groups and asking whether two items are in the same group?",
         "Use a disjoint set union with path compression and union by size.",
         "Process events in a helpful order (sort edges, or go offline in reverse) so you only ever merge."),
    ],
    "data structures": [
        ("Which operation is slow if done naively: a range sum, minimum, update, or 'next greater'?",
         "Pick a structure that does that operation in log time: prefix sums, Fenwick tree, segment tree, set/map or a monotonic stack.",
         "Aim for O((n + q) log n). Sometimes answering queries offline in a sorted order is the trick."),
    ],
    "strings": [
        ("Do you need to compare substrings, find occurrences, or reason about prefixes?",
         "Prefix function (KMP), Z-function or hashing compare substrings quickly.",
         "Most string problems want O(n) or O(n log n). Watch for off-by-one errors with indices."),
    ],
    "hashing": [
        ("Would checking 'are these two substrings equal' in O(1) solve the problem?",
         "Use polynomial rolling hashes with prefix arrays (two moduli to avoid collisions).",
         "Combine with binary search on length for longest-common-substring style questions."),
    ],
    "bitmasks": [
        ("Is some dimension tiny (n ≤ 20), or does the answer depend on individual bits?",
         "Either iterate over subsets with a mask, or handle each bit independently.",
         "Subset DP is O(2^n · n). Bit-by-bit greedy (from the highest bit) is common for XOR/AND/OR questions."),
    ],
    "constructive algorithms": [
        ("Can you build a valid answer for small n by hand? What pattern appears?",
         "Look for a simple structure (alternating, sorted, pairs) and check when no answer exists.",
         "Write a brute-force checker for small n to validate your construction before submitting."),
    ],
    "implementation": [
        ("What exactly does the statement ask? List the steps in plain words first.",
         "Simulate carefully, handling edge cases (n = 1, all equal, maximum values).",
         "Keep the code simple and test the samples plus a few tricky cases of your own."),
    ],
    "brute force": [
        ("How many candidates are there really? Can you just try them all?",
         "Enumerate the small dimension and compute the rest directly.",
         "Estimate the operation count. About 1e8 simple operations fit in a second."),
    ],
    "geometry": [
        ("Can you reduce it to cross products, distances or orientations?",
         "Use integer cross products to test orientation and avoid floating-point when possible.",
         "Typical tools: convex hull O(n log n), shoelace formula for area, segment intersection via orientation tests."),
    ],
    "games": [
        ("Which positions are losing for the player to move? Start from the end of the game.",
         "Find a pattern in winning/losing positions for small sizes, or use Grundy numbers.",
         "Sprague-Grundy: XOR the Grundy values of independent sub-games."),
    ],
    "divide and conquer": [
        ("Can you solve the left half and right half separately, then combine?",
         "Count or merge contributions that cross the middle efficiently.",
         "Recurrences like T(n) = 2T(n/2) + O(n) give O(n log n)."),
    ],
    "probabilities": [
        ("Can linearity of expectation split the answer into simple indicator events?",
         "Compute the probability of each small event separately and add them up.",
         "Work modulo the prime with modular inverses when the answer is a fraction."),
    ],
    "interactive": [
        ("How many queries are allowed compared with n? That ratio hints at the method (log n means binary search).",
         "Design queries so each one halves (or thirds) the candidates.",
         "Flush output after every query and read the judge's reply before continuing."),
    ],
}

GENERIC = (
    "Start from the constraints: n tells you the target complexity.",
    "Solve the samples by hand and write down what you computed. That is usually the algorithm.",
    "Think about the simplest correct brute force, then remove the repeated work.",
)


def _complexity_hint(rating: int | None) -> str:
    if rating is None or rating < 1200:
        return "At this level a direct simulation or one loop is usually enough. Focus on getting every case right."
    if rating < 1700:
        return "Expect an O(n) or O(n log n) idea. Check whether sorting or prefix sums remove an inner loop."
    if rating < 2200:
        return "Expect one key observation plus a standard tool (DP, binary search, a data structure) in O(n log n)."
    return "Expect a combination of techniques. Find the invariant first, then pick the data structure."


def hints_for(problem: Problem) -> list[str]:
    """Three hints from general to specific, chosen deterministically per problem."""
    tags = [t for t in problem.tags if not t.startswith("*")]
    known = [t for t in tags if t in TAG_HINTS]
    if not known:
        return [GENERIC[0], GENERIC[1], _complexity_hint(problem.rating)]
    seed = int(hashlib.md5(problem.key.encode()).hexdigest(), 16)
    primary = known[seed % len(known)]
    options = TAG_HINTS[primary]
    q, technique, outline = options[seed % len(options)]
    second = [t for t in known if t != primary]
    if second:
        technique += f" It may also involve {second[0]}."
    return [q, technique, f"{outline} {_complexity_hint(problem.rating)}"]


def expected_minutes(problem_rating: int | None, user_rating: int) -> int | None:
    """Rough time to solve: ~20 min at your rating, doubling every +250 rating. Rounded to 5, clipped to 5..150."""
    if problem_rating is None:
        return None
    raw = 20 * 2 ** ((problem_rating - user_rating) / 250)
    return int(max(5, min(150, 5 * round(raw / 5))))


def solution_url(problem: Problem) -> str:
    """Where to read a solution. Codeforces: its editorial; CSES: community solutions (USACO Guide)."""
    if problem.source == "codeforces":
        q = f"codeforces {problem.id} {problem.title} editorial"
    else:
        q = f"CSES {problem.title} solution usaco.guide"
    return "https://www.google.com/search?q=" + quote_plus(q)
