from unittest import TestCase

from book_illustrator.recall import recall


class RecallTests(TestCase):
    def setUp(self):
        self.rows = [
            dict(id="P0001", text="Amelia era la reina.", eligible=False),
            dict(id="P0002", text="Amelia llegó.", chapter="La reina"),
            dict(id="P0003", text="Amelia miró. Era la reina."),
            dict(id="P0004", text="Amelia dejó la corona."),
        ]

    def test_disclosure_in_next_sentence_and_wrappers_stay_hidden(self):
        hits = recall(self.rows, "amelia", "P0003:12")
        self.assertEqual(hits, [("P0002", "Amelia llegó."), ("P0003", "Amelia miró.")])
        self.assertEqual(recall(self.rows, "reina", "P0003:12"), [])
        self.assertEqual(recall(self.rows, "corona", "P0003"), [])
        self.assertEqual(recall(self.rows, "Amelia", "P0003:0"), hits[:1])
        self.assertEqual(recall(self.rows, "reina", "P0003"), [("P0003", self.rows[2]["text"])])

    def test_unknown_or_invalid_position_cannot_fall_back_to_whole_book(self):
        for position in ("P0001", "P0999", "P0002:-1", "P0002:", "P0002:500"):
            with self.subTest(position=position), self.assertRaises(ValueError):
                recall(self.rows, "Amelia", position)

    def test_result_budget_keeps_first_and_latest_mentions(self):
        self.assertEqual([pid for pid, _ in recall(self.rows, "Amelia", "P0004", 2)], ["P0002", "P0004"])
        self.assertEqual([pid for pid, _ in recall(self.rows, "Amelia", "P0004", 1)], ["P0004"])
        self.assertEqual(recall(self.rows, "Amel", "P0004"), [])
        self.assertEqual(recall(self.rows, ".*", "P0004"), [])
