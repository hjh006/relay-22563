"""Observable contract checks for single-writer leases and JSON recovery."""
import json
import unittest

from drive import exercise
from engine import LeaseBook


class Regressions(unittest.TestCase):
    def test_retake_same_worker_and_replay(self):
        trace = exercise({
            "parents": {"B": ["A"], "A": []},
            "events": [
                [0, "take", "A", "w", 5],
                [6, "take", "A", "w", 5],
                [7, "finish", "A", "w", 1, "old"],
                [8, "finish", "A", "w", 2, "new"],
                [8, "reopen"],
                [8, "finish", "A", "w", 2, "new"],
                [8, "reopen"],
                [8, "renew", "A", "x", 1, 100],
            ],
        })
        self.assertEqual([s["code"] for s in trace], [
            "taken", "taken", "stale", "committed", "reopened",
            "terminal", "reopened", "terminal",
        ])
        self.assertEqual(trace[2]["jobs"], {
            "A": ["running", 2, "w", 11], "B": ["blocked", 0, None, None],
        })
        for result in trace[:3]:
            self.assertEqual(result["commits"], [])
            self.assertEqual(result["released"], [])
        for result in trace[3:]:
            self.assertEqual(result["commits"], [["A", 2, "new"]])
            self.assertEqual(result["released"], ["B"])
            self.assertEqual(result["jobs"]["A"], ["done", 2, None, None])

    def test_global_half_open_expiry_and_same_tick_retake(self):
        q = LeaseBook({"a": [], "b": []})
        q.step([1, "take", "a", "w", 5])
        q.step([2, "take", "b", "w", 4])
        late = q.step([6, "renew", "a", "other", 1, 3])
        self.assertEqual(late["code"], "inactive")
        self.assertEqual(late["jobs"], {
            key: ["ready", 1, None, None] for key in ("a", "b")
        })
        self.assertEqual(q.step([6, "finish", "b", "w", 1, "late"])["code"], "inactive")
        self.assertEqual(q.step([6, "take", "a", "w", 1])["code"], "taken")
        self.assertEqual(q.step([6, "take", "a", "z", 2])["code"], "busy")
        self.assertEqual(q.step([10**12, "tick"])["jobs"]["a"], ["ready", 2, None, None])

    def test_rejection_priority_and_no_side_effects(self):
        for action, payload in (("finish", "bad"), ("renew", 100)):
            for task, worker, n, code in (
                ("b", "x", 1, "stale"),
                ("a", "x", 1, "stale"),
                ("a", "w", 3, "stale"),
                ("a", "W", 2, "wrong_worker"),
            ):
                with self.subTest(action=action, task=task, n=n):
                    q = LeaseBook({"a": [], "b": ["a"]})
                    q.step([1, "take", "a", "w", 1])
                    q.step([2, "take", "a", "w", 9])
                    snapshot = q.dump()
                    result = q.step([2, action, task, worker, n, payload])
                    self.assertEqual(result["code"], code)
                    self.assertEqual(q.dump(), snapshot)

    def test_short_renewal_cannot_shorten_existing_lease(self):
        q = LeaseBook({"a": []})
        q.step([0, "take", "a", "w", 7])
        short = q.step([1, "renew", "a", "w", 1, 1])
        self.assertEqual(short["code"], "renewed")
        self.assertEqual(short["jobs"]["a"], ["running", 1, "w", 7])
        longer = q.step([6, "renew", "a", "w", 1, 8])
        self.assertEqual(longer["jobs"]["a"], ["running", 1, "w", 14])
        self.assertEqual(q.step([14, "reopen"])["jobs"]["a"], ["ready", 1, None, None])

    def test_fan_in_sorted_release_and_cancelled_sibling(self):
        q = LeaseBook({"z": ["b", "a"], "x": ["a", "b"], "c": ["b"],
                       "a": [], "b": [], "d": ["c"]})
        q.step([0, "cancel", "c"])
        for name in ("a", "b"):
            q.step([1, "take", name, "w", 3])
        first = q.step([2, "finish", "a", "w", 1, "A"])
        self.assertEqual(first["released"], [])
        second = q.step([2, "finish", "b", "w", 1, "B"])
        self.assertEqual(second["released"], ["x", "z"])
        self.assertEqual(second["jobs"]["c"], ["cancelled", 0, None, None])
        self.assertEqual(second["jobs"]["d"], ["blocked", 0, None, None])
        self.assertEqual(second["commits"], [["a", 1, "A"], ["b", 1, "B"]])

    def test_cancel_running_parent(self):
        q = LeaseBook({"a": [], "b": ["a"]})
        q.step([1, "take", "a", "w", 5])
        result = q.step([2, "cancel", "a"])
        self.assertEqual(result["jobs"]["a"], ["cancelled", 1, None, None])
        self.assertEqual(q.step([7, "finish", "a", "w", 2, "bad"])["code"], "terminal")
        self.assertEqual(q.step([7, "take", "b", "w", 5])["code"], "busy")
        self.assertEqual(q.step([7, "tick"])["released"], [])

    def test_independent_json_clones_keep_release_history(self):
        graph = {"a": [], "b": ["a"], "c": ["b"]}
        q = LeaseBook(graph)
        graph["b"].clear()
        q.step([0, "take", "a", "w", 2])
        receipt = q.step([1, "finish", "a", "w", 1, "A"])
        receipt["commits"][0][2] = "tamper"
        receipt["released"].clear()
        q.step([1, "take", "b", "v", 6])
        blob = json.loads(json.dumps(q.dump()))
        left, right = LeaseBook.load(blob), LeaseBook.load(blob)
        for value in blob.values():
            if isinstance(value, (list, dict)):
                value.clear()
        self.assertEqual(left.dump(), q.dump())
        left.step([2, "cancel", "b"])
        self.assertEqual(right.dump(), q.dump())
        success = right.step([3, "finish", "b", "v", 1, "B"])
        self.assertEqual(success["released"], ["b", "c"])
        self.assertEqual(success["commits"], [["a", 1, "A"], ["b", 1, "B"]])
        self.assertEqual(success, q.step([3, "finish", "b", "v", 1, "B"]))
        self.assertEqual(left.step([3, "tick"])["released"], ["b"])
