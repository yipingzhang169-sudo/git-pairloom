import unittest

from pairloom import demo
from pairloom.git import Change, Commit
from pairloom.model import Model, learn, lower_bound


def edit(*paths, key="edit"):
    return Commit(key, tuple(Change("M", name) for name in paths))


def trained():
    return learn(
        [edit("a", "b", key=f"pair{i}") for i in range(4)] + [edit("other")] * 10
    )[0]


class ModelTests(unittest.TestCase):
    def test_lower_bound(self):
        self.assertEqual(lower_bound(0, 0), 0)
        self.assertAlmostEqual(lower_bound(3, 3), 0.64622, places=4)
        self.assertEqual(lower_bound(2, 4, z=0), 0.5)
        self.assertLess(lower_bound(3, 4), lower_bound(30, 40))

    def test_minimum_support_and_single_file_edits(self):
        records = [edit("x", "y")] * 2 + [edit("z")] * 5
        self.assertFalse(learn(records)[0].rank({"x"}, 3))
        model = trained()
        self.assertEqual(model.rank({"a"}, 1)[0].path, "b")
        for _ in range(30):
            model.observe(edit("a"))
        self.assertFalse(model.rank({"a"}, 1))
        self.assertEqual(model.rank({"b"}, 1), [])

    def test_frequent_files_are_not_universal_recommendations(self):
        rows = [edit("a", "b", "lock")] * 5 + [edit("other", "lock")] * 14
        model, _ = learn(rows)
        self.assertEqual([e.path for e in model.rank({"a"}, 5)], ["b"])

    def test_strongest_anchor_and_already_edited(self):
        model, _ = learn([edit("a", "b", "c")] * 4 + [edit("c")] * 3 + [edit("n")] * 10)
        edges = model.rank({"a", "c"}, 10)
        self.assertEqual([(e.anchor, e.path) for e in edges], [("a", "b")])
        self.assertFalse(model.rank({"a", "b", "c"}, 10))
        self.assertFalse(model.rank({"no-such-path"}, 10))

    def test_evidence_includes_counterexamples(self):
        model = trained()
        model.observe(edit("a", key="solo"))
        edge = model.rank({"a"}, 1)[0]
        evidence = model.evidence(edge)
        self.assertEqual(evidence["together"], ["pair3", "pair2", "pair1"])
        self.assertEqual(evidence["apart"], ["solo"])
        self.assertEqual(evidence["strip"][-1], {"oid": "solo", "mask": 1})

    def test_ignored_bulk_edit_still_updates_renames(self):
        model = trained()
        model.observe(
            Commit(
                "bulk",
                (Change("R", "new", "b"),)
                + tuple(Change("M", str(i)) for i in range(20)),
            )
        )
        self.assertEqual(model.skipped["bulk"], 1)
        self.assertEqual(model.rank({"a"}, 1)[0].path, "new")
        self.assertNotIn("b", model.by_path)
        self.assertEqual(len(model.events), 14)

    def test_no_resurrection_after_delete_or_copy(self):
        model = trained()
        model.observe(Commit("remove", (Change("D", "b"),)))
        self.assertFalse(model.rank({"a"}, 2))
        model.observe(Commit("new", (Change("A", "b"), Change("C", "copy", "a"))))
        self.assertFalse(model.rank({"a"}, 2))
        self.assertFalse(model.rank({"copy"}, 2))

    def test_swaps_preserve_generation(self):
        model = trained()
        a, b = model.by_path["a"], model.by_path["b"]
        model.observe(Commit("swap", (Change("R", "b", "a"), Change("R", "a", "b"))))
        self.assertEqual((model.by_path["a"], model.by_path["b"]), (b, a))

    def test_root_and_empty_are_never_training_data(self):
        model, _ = learn([Commit("x", (Change("A", "a"),), True), Commit("e", ())])
        self.assertEqual(model.skipped, {"root": 1, "empty": 1})
        self.assertEqual(model.events, [])
        self.assertIn("a", model.by_path)

    def test_replay_uses_only_the_past(self):
        rows = [edit("independent")] * 10 + [edit("a", "b")] * 4
        _, check = learn(rows, k=1, holdout=4)
        self.assertEqual((check.trials, check.hits, check.offered), (8, 2, 2))
        self.assertEqual(check.frequent_hits, 0)

    def test_replay_excludes_mixed_changes_and_outside_tail(self):
        mixed = Commit("birth", (Change("A", "f"), Change("M", "b")))
        _, result = learn([edit("a", "b"), mixed, edit("a")], holdout=2)
        self.assertEqual(result.trials, 0)

    def test_fictional_demo(self):
        model, check = learn(demo.sample(), holdout=36, k=5)
        self.assertEqual(check.trials, 54)
        self.assertEqual(check.hits, 50)
        self.assertEqual(check.frequent_hits, 35)
        self.assertEqual(model.rank(set(demo.SEEDS), 1)[0].path, "tests/test_fares.py")

    def test_invalid_settings(self):
        for args in [(0, 10), (3, 1)]:
            with self.assertRaises(ValueError):
                Model(*args)
