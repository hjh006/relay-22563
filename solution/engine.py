"""Single-writer, logical-time lease book for a small DAG."""
from copy import deepcopy


class LeaseBook:
    def __init__(self, parents):
        self.parents = deepcopy(parents)
        self.jobs = {key: ["blocked" if deps else "ready", 0, None, None]
                     for key, deps in parents.items()}
        self.commits = []
        self.released = []

    def dump(self):
        return deepcopy({"parents": self.parents, "jobs": self.jobs,
                         "commits": self.commits, "released": self.released})

    @classmethod
    def load(cls, blob):
        state = cls(blob["parents"])
        state.jobs = deepcopy(blob["jobs"])
        state.commits = deepcopy(blob["commits"])
        state.released = deepcopy(blob["released"])
        return state

    def step(self, row):
        t, action, *fields = row
        for job in self.jobs.values():
            if job[0] == "running" and t >= job[3]:
                job[:] = ["ready", job[1], None, None]
        if action in ("tick", "reopen"):
            code = "tick" if action == "tick" else "reopened"
        else:
            code = self._apply(t, action, *fields)
        return deepcopy({"at": t, "code": code, "jobs": self.jobs,
                         "commits": self.commits, "released": self.released})

    def _apply(self, t, action, key, worker=None, value=None, arg=None):
        job = self.jobs[key]
        status, number, owner, expiry = job
        if status in {"done", "cancelled"}:
            return "terminal"
        if action == "cancel":
            job[:] = ["cancelled", number, None, None]
            return "cancelled"
        if action == "take":
            if status != "ready":
                return "busy"
            job[:] = ["running", number + 1, worker, t + value]
            return "taken"
        # A worker name can be reused. Fence by generation before checking ownership.
        if value != number:
            return "stale"
        if status != "running":
            return "inactive"
        if worker != owner:
            return "wrong_worker"
        if action == "renew":
            job[3] = max(expiry, t + arg)
            return "renewed"
        job[:] = ["done", number, None, None]
        self.commits.append([key, number, arg])
        for child, deps in sorted(self.parents.items()):
            if self.jobs[child][0] != "blocked":
                continue
            if key in deps and all(self.jobs[p][0] == "done" for p in deps):
                self.jobs[child][0] = "ready"
                self.released.append(child)
        return "committed"
