import unittest

from engine import LeaseBook


class Existing(unittest.TestCase):
    def test_basic(self):
        q = LeaseBook({"d": ["a"], "a": []})
        self.assertEqual(q.step([0, "take", "d", "u", 3])["code"], "busy")
        s = q.step([1, "take", "a", "u", 4])
        self.assertEqual(s["jobs"]["a"], ["running", 1, "u", 5])
        self.assertEqual(q.step([2, "finish", "a", "u", 1, "file"])["released"], ["d"])
        self.assertEqual(s["commits"], [])

    def test_cancel(self):
        q = LeaseBook({"a": []})
        self.assertEqual(q.step([0, "cancel", "a"])["code"], "cancelled")
        self.assertEqual(q.step([1, "take", "a", "u", 1])["code"], "terminal")
