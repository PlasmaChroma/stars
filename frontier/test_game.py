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

    def test_host_pace(self):
        g = self.game
        self.assertEqual(g.pace, .5)
        for seat, pace in [(1, 1), (0, True), (0, 0), (0, 10)]:
            with self.assertRaises(ValueError):
                g.order(seat, "pace", target=pace)
        g.order(0, "pace", target=.25)
        self.assertEqual(g.snapshot()["pace"], .25)

    def test_capture_and_supply(self):
        g = self.game
        g.order(0, "send", 0, 4, 100)
        self.assertEqual(g.worlds[0]["ships"], 1)
        g.tick(5)
        self.assertEqual(g.worlds[4]["owner"], 0)
        g.order(0, "rally", 0)
        g.tick(7)
        self.assertEqual([(f["source"], f["target"]) for f in g.fleets], [(4, 0)])
        before = g.worlds[0]["ships"]
        g.tick(5)
        self.assertGreater(g.worlds[0]["ships"], before + 10)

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
        self.assertAlmostEqual(g.fleets[0]["end"], 25 + 25/6)

    def test_victory_and_rally_loss(self):
        g = self.game
        g.order(1, "rally", 1)
        for i in (2, 3):
            g.worlds[i]["owner"] = 0
        g.worlds[1]["ships"] = 5
        g.order(0, "send", 0, 1, 100)
        g.tick(24)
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


class CampaignTests(unittest.TestCase):
    def test_resume_with_fleet_and_guest(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.frontier"
            room = Room(ROWS, path)
            guest = json.loads(room.request(room.invite, dict(action="join")))
            room.request(room.keys[0], dict(action="start"))
            room.request(guest["key"], dict(action="send", source=1, target=4, share=65))
            room.game.tick(1)
            room.checkpoint()
            restored = Room.restore(path)
            restored.game.tick(10)
            self.assertEqual(restored.game.time, 1)
            self.assertEqual(restored.game.phase, "paused")
            self.assertEqual(restored.invite, room.invite)
            reply = json.loads(restored.request(guest["key"], dict(action="state")))
            self.assertEqual(reply["seat"], 1)
            self.assertNotIn(room.keys[0], json.dumps(reply))
            restored.request(room.keys[0], dict(action="pause"))
            for _ in range(100):
                room.game.tick(.1)
                restored.game.tick(.1)
            self.assertEqual(vars(restored.game), vars(room.game))

    def test_failed_write_keeps_previous_checkpoint(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch

        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.frontier"
            room = Room(ROWS, path)
            room.checkpoint()
            with patch.object(Path, "replace", side_effect=OSError("disk full")):
                response = json.loads(room.request(room.keys[0], dict(action="start")))
            self.assertTrue(response["saveError"])
            self.assertEqual(Room.restore(path).game.phase, "lobby")
            self.assertEqual(list(path.parent.iterdir()), [path])
