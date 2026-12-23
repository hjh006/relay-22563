"""Snapshot and API contracts not observable via the sequential JSON driver."""
import json
import unittest
from copy import deepcopy

from engine import LeaseBook


class Persistence(unittest.TestCase):
    def test_json_clone(self):
        root = {"u": [], "sink": ["u"]}
        q = LeaseBook(root)
        q.step([1, "take", "u", "job", 5])
        # A JSON round trip alone hides live aliases in the exported object.
        exported = q.dump()
        preserved = deepcopy(exported)
        record = json.loads(json.dumps(exported))
        snapshot = deepcopy(record)
        x = LeaseBook.load(record)
        y = LeaseBook.load(record)
        x.step([2, "cancel", "u"])
        first = y.step([2, "finish", "u", "job", 1, "yes"])
        self.assertEqual(first["released"], ["sink"])
        self.assertEqual(q.step([2, "tick"])["jobs"]["u"][0], "running")
        # Exercise both nested job transitions and append-only histories.
        q.step([3, "finish", "u", "job", 1, "result"])
        self.assertEqual(exported, preserved, "a later step mutated an earlier dump")
        self.assertEqual(record, snapshot)
        self.assertEqual(root, {"u": [], "sink": ["u"]})

    def test_immutable_reply_and_independent_graph(self):
        book = LeaseBook({"k": []})
        row = [2, "take", "k", "w", 1]
        r = book.step(row)
        r["jobs"]["k"][0] = "done"
        self.assertEqual(book.step([2, "tick"])["jobs"]["k"][0], "running")
        self.assertEqual(row, [2, "take", "k", "w", 1])

        # Check the opposite direction without prescribing the dump schema.
        def discard(value):
            if isinstance(value, dict):
                for child in tuple(value.values()):
                    discard(child)
                value.clear()
            elif isinstance(value, (list, tuple)):
                for child in value:
                    discard(child)
                if isinstance(value, list):
                    value.clear()

        before = book.step([2, "tick"])
        expected = deepcopy(before)
        discard(book.dump())
        self.assertEqual(book.step([2, "tick"]), expected)
        self.assertEqual(LeaseBook({"k": []}).step([3, "tick"])["jobs"]["k"][1], 0)
