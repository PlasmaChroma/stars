import json
import unittest

from game import Game
from server import Room

ROWS = [(0, 100, "A"), (100, 0, "B"), (100, 100, "C"), (0, 0, "D"), (0, 75, "E")]


class MatchTests(unittest.TestCase):
    def setUp(self):
        self.game = Game(ROWS)
        self.game.humans = 4
        self.game.order(0, "start")

    def test_capture_and_supply(self):
        g = self.game
        g.order(0, "send", 0, 4, 100)
        self.assertEqual(g.worlds[0]["ships"], 1)
        g.tick(2)
        self.assertEqual(g.worlds[4]["owner"], 0)
        g.order(0, "rally", 0)
        g.tick(10)
        self.assertEqual([(f["source"], f["target"]) for f in g.fleets], [(4, 0)])
        before = g.worlds[0]["ships"]
        g.tick(2)
        self.assertGreater(g.worlds[0]["ships"], before + 2)

    def test_forge_and_pause(self):
        g = self.game
        with self.assertRaises(ValueError):
            g.order(0, "forge", 0)
        g.tick(25)
        g.order(0, "forge", 0)
        self.assertEqual(g.stock[0], 0)
        g.order(0, "pause")
        g.tick(10)
        self.assertEqual(g.time, 25)
        g.order(0, "pause")
        g.order(0, "send", 0, 4, 50)
        self.assertAlmostEqual(g.fleets[0]["end"], 25 + 25/30)

    def test_victory_and_rally_loss(self):
        g = self.game
        g.order(1, "rally", 1)
        for i in (2, 3):
            g.worlds[i]["owner"] = 0
        g.worlds[1]["ships"] = 5
        g.order(0, "send", 0, 1, 100)
        g.tick(6)
        self.assertIsNone(g.rally[1])
        self.assertEqual(g.winner, 0)
        with self.assertRaises(ValueError):
            g.order(0, "send", 1, 4, 50)

    def test_private_seats_and_invalid_commands(self):
        room = Room(ROWS)
        guest = json.loads(room.request(room.invite, dict(action="join")))
        self.assertIsNone(guest["invite"])
        self.assertEqual(guest["seat"], 1)
        with self.assertRaises(ValueError):
            room.request(guest["key"], dict(action="start"))
        room.request(room.keys[0], dict(action="start"))
        with self.assertRaises(ValueError):
            room.request(room.invite, dict(action="join"))
        for args in [(0, 1, 50), (1, -1, 50), (1, 2, -5), (1, 2, 101), (1, 1, 50)]:
            with self.assertRaises(ValueError):
                room.game.order(1, "send", *args)
        self.assertFalse(room.game.fleets)

    def test_ai_and_rematch(self):
        room = Room(ROWS)
        room.request(room.keys[0], dict(action="start"))
        room.game.tick(5)
        self.assertTrue(room.game.fleets)
        room.game.phase = "over"
        room.request(room.keys[0], dict(action="reset"))
        self.assertEqual(room.game.phase, "lobby")
        self.assertFalse(room.game.fleets)
