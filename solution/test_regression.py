import json
import unittest

from engine import LeaseBook


def restart(book):
    return LeaseBook.load(json.loads(json.dumps(book.dump())))


class Regression(unittest.TestCase):
    def test_same_worker_after_reissue(self):
        b = LeaseBook({"A": [], "B": ["A"]})
        b.step([0, "take", "A", "w", 5])
        b.step([6, "take", "A", "w", 5])
        for cmd in ("finish", "renew"):
            arg = "old" if cmd == "finish" else 100
            snap = b.step([7, cmd, "A", "w", 1, arg])
            self.assertEqual(snap["code"], "stale")
            self.assertEqual(snap["jobs"]["B"][0], "blocked")
            self.assertEqual(snap["commits"], [])
            self.assertEqual(snap["jobs"]["A"][3], 11)
        self.assertEqual(b.step([8, "finish", "A", "w", 2, "ok"])["released"], ["B"])
        b = restart(restart(b))
        last = b.step([9, "finish", "A", "w", 2, "other"])
        self.assertEqual(last["commits"], [["A", 2, "ok"]])
        self.assertEqual(last["released"], ["B"])
        self.assertEqual(last["code"], "terminal")

    def test_expiry_and_snapshot_branches(self):
        b = LeaseBook({"a": []})
        b.step([0, "take", "a", "x", 6])
        b.step([1, "renew", "a", "x", 1, 1])
        left, right = restart(b), restart(b)
        left.step([5, "cancel", "a"])
        self.assertEqual(right.step([5, "finish", "a", "x", 1, "ok"])["code"], "committed")
        self.assertEqual(b.step([6, "renew", "a", "x", 1, 3])["code"], "inactive")

    def test_join_does_not_resurrect_cancelled_child(self):
        q = LeaseBook({"z": ["p", "q"], "b": ["p"], "q": [], "p": [], "a": ["p"]})
        q.step([0, "cancel", "z"])
        for k in ("q", "p"):
            q.step([1, "take", k, "w", 8])
            out = q.step([1, "finish", k, "w", 1, k])
        self.assertEqual(out["jobs"]["z"][0], "cancelled")
        self.assertEqual(out["released"], ["a", "b"])
