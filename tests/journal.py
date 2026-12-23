"""Oracle based on facts: no mutable task states, snapshots or scheduler imports."""
from collections import defaultdict


def predict(case):
    parents = case["parents"]
    tickets = defaultdict(list)
    cut = set()
    done = {}
    unlocked = []
    history = []

    def status(key, now):
        if key in done:
            return "done"
        if key in cut:
            return "cancelled"
        if not done.keys() >= set(parents[key]):
            return "blocked"
        if tickets[key] and now < tickets[key][-1][1]:
            return "running"
        return "ready"

    def project(key, now):
        kind = status(key, now)
        attempts = tickets[key]
        pair = attempts[-1] if kind == "running" else (None, None)
        return [kind, len(attempts), *pair]

    def decide(now, op, key, *args):
        if key in cut or key in done:
            return "terminal"
        if op == "cancel":
            cut.add(key)
            return "cancelled"
        attempts = tickets[key]
        if op == "take":
            if status(key, now) != "ready":
                return "busy"
            attempts.append((args[0], now + args[1]))
            return "taken"
        worker, seq, payload = args
        if seq != len(attempts):
            return "stale"
        if not attempts or attempts[-1][1] <= now:
            return "inactive"
        if worker != attempts[-1][0]:
            return "wrong_worker"
        if op == "renew":
            if now + payload > attempts[-1][1]:
                attempts[-1] = (worker, now + payload)
            return "renewed"
        before = {k for k in parents if status(k, now) == "blocked"}
        done[key] = (seq, payload)
        unlocked.extend(sorted(k for k in before if status(k, now) == "ready"))
        return "committed"

    for now, op, *fields in case["events"]:
        if fields:
            code = decide(now, op, *fields)
        else:
            code = {"reopen": "reopened", "tick": "tick"}[op]
        history.append(dict(at=now, code=code,
                            jobs={k: project(k, now) for k in parents},
                            commits=[[k, *x] for k, x in done.items()],
                            released=unlocked.copy()))
    return history
