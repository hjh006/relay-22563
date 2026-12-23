"""One regression per control. Always derive from the candidate-independent reference."""
CHANGES = {
    "no_fence": ('if value != number:', 'if False:'),
    "inclusive": ('t >= job[3]', 't > job[3]'),
    "lost_wakes": ('deepcopy(blob["released"])', '[]'),
    "resurrect": ('if self.jobs[child][0] != "blocked":', 'if False:'),
    "twice": ('self.released.append(child)', 'self.released.extend([child, child])'),
    "shrink": ('max(expiry, t + arg)', 't + arg'),
    "shallow_dump": ('return deepcopy({"parents":', 'return dict({"parents":'),
}


def faulty(source, variant):
    old, new = CHANGES[variant]
    assert source.count(old) == 1
    return source.replace(old, new)
