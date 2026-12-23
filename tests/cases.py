"""Finite product plus deterministic histories from local synthetic inputs."""
from itertools import product
from random import Random


def generate(seed):
    root = {"A": [], "B": ["A"]}
    take = [0, "take", "A", "w", 5]
    finish = [4, "finish", "A", "w", 1, "a"]
    retry = [6, "take", "A", "w", 6]
    late = [7, "finish", "A", "w", 1, "retired"]
    ok = [8, "finish", "A", "w", 2, "ok"]
    cases = {}

    def add(name, group, rows, graph=None):
        assert name not in cases
        assert all(a[0] <= b[0] for a, b in zip(rows, rows[1:]))
        cases[name] = dict(group=group, parents=graph or root, events=rows)

    add("L01", "core", [take, retry, late, ok, [8, "reopen"], ok])
    add("L02", "core", [take, [5, "finish", "A", "w", 1, "bad"], retry, ok])
    add("L03", "core", [take, retry, [7, "renew", "A", "w", 1, 17], [12, "tick"]])
    add("L04", "core", [take, [4, "renew", "A", "w", 1, 5],
                         [5, "renew", "A", "w", 1, 1], [8, "finish", "A", "w", 1, "x"]])
    add("L05", "core", [take, finish, [4, "reopen"], finish, [4, "reopen"], finish])
    add("L06", "core", [take, retry, [6, "reopen"], [7, "cancel", "A"], late, ok])
    add("L07", "core", [take, [1, "finish", "A", "q", 1, "unsafe"],
                         [2, "renew", "A", "q", 2, 5], finish])
    add("L08", "core", [[0, "cancel", "B"], take, finish, [4, "take", "B", "w", 5]])
    fan = {"join": ["a", "b"], "b": [], "p": ["a"], "a": [], "c": ["a"], "u": ["join"]}
    add("J01", "core", [[0, "take", "a", "x", 2], [0, "take", "b", "x", 4],
                         [1, "finish", "a", "x", 1, "a"], [1, "reopen"],
                         [1, "take", "join", "x", 3], [3, "finish", "b", "x", 1, "b"],
                         [3, "take", "join", "z", 6], [3, "reopen"],
                         [5, "finish", "join", "z", 1, "j"]], fan)
    add("J02", "core", [[0, "take", "a", "x", 2], [0, "take", "b", "x", 4],
                         [1, "cancel", "join"], [1, "finish", "a", "x", 1, "a"],
                         [3, "finish", "b", "x", 1, "b"]], fan)
    add("Z01", "boundary", [])
    add("Z02", "boundary", [take, [10**12, "reopen"], [10**12, "take", "A", "w", 1]])
    add("Z03", "boundary", [take, [5, "take", "A", "w", 4], [5, "renew", "A", "w", 1, 50],
                              [5, "cancel", "A"], [5, "take", "A", "v", 2]])
    for index, (delta, verb, owner, seq) in enumerate(product(
            [-1, 0, 1], ["renew", "finish"], ["w", "v"], [1, 2]), 1):
        t = 5 + delta
        event = [t, verb, "A", owner, seq, 4 if verb == "renew" else "z"]
        add(f"E{index:02}", "boundary", [take, [t, "reopen"], event, retry, late, ok])
    rng = Random(seed)
    for i in range(14):
        graph = {"x": [], "y": [], "z": ["x", "y"], "out": ["z"], "side": ["x"]}
        events = []
        t = 0
        for _ in range(46):
            t += rng.choice([0, 0, 1, 2])
            k = rng.choice(["x", "y", "z", "side", "out"])
            op = rng.choices(["take", "renew", "finish", "cancel", "reopen", "tick"],
                             weights=[12, 5, 9, 1, 4, 1])[0]
            event = [t, op]
            if op not in ("tick", "reopen"):
                event.append(k)
            if op in ("take", "renew", "finish"):
                event.append(rng.choice(["alpha", "beta"]))
                if op != "take":
                    event.append(rng.randint(1, 3))
                event.append("item" if op == "finish" else rng.randint(1, 6))
            events.append(event)
        add(f"R{i:02}", "boundary", events, graph)
    return cases
