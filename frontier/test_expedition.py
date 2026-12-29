import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from expedition import Expedition, engagement
from server import Room

ROWS = [(0, 500, "A"), (500, 0, "B"), (500, 500, "C"), (0, 0, "D"),
        (60, 500, "E"), (210, 500, "F"), (300, 500, "G")]


class ExpeditionTests(unittest.TestCase):
    def setUp(self):
        self.g = Expedition(ROWS)
        self.g.humans = 4
        self.g.order(0, "start")
        self.a, self.b = self.g.worlds[0], self.g.worlds[4]

    def test_sensor_boundary(self):
        g = self.g
        g.order(0, "survey", 0, 5)
        before = g.snapshot(0)
        self.assertEqual(set(before["worlds"][5]), {"id", "x", "y", "name", "unknown"})
        self.assertIsNone(before["stock"][1])
        self.assertIsNone(before["tech"][1])
        self.assertIsNone(before["homes"][1])
        with self.assertRaises(ValueError):
            g.order(0, "settle", 0, 5)
        g.tick(24)
        self.assertNotIn("unknown", g.snapshot(0)["worlds"][6])
        self.assertTrue(g.snapshot(1)["worlds"][6]["unknown"])
        self.assertEqual(g.snapshot(1)["reports"], [])

    def test_contacts_hide_course(self):
        g = self.g
        g.order(0, "survey", 0, 2)
        self.assertEqual(g.snapshot(2)["contacts"], [])
        g.tick(50)
        self.assertEqual(set(g.snapshot(2)["contacts"][0]), {"owner", "ships", "x", "y"})
        self.assertEqual(g.snapshot(2)["fleets"], [])

    def test_colonization_and_supply(self):
        g = self.g
        with self.assertRaises(ValueError):
            g.order(0, "send", 0, 4, 60)
        g.order(0, "settle", 0, 4)
        self.assertEqual(self.a["population"], 95)
        self.assertEqual(self.a["minerals"], [26, 20, 12])
        self.assertEqual(self.a["fuel"], 93)
        g.tick(10)
        self.assertEqual(self.b["owner"], 0)
        self.assertEqual(self.b["population"], 5)
        g.order(0, "route", 0, 4, "germanium")
        g.tick(2)
        self.assertEqual(g.fleets[0]["cargo"], [0, 0, 10])
        g.order(0, "stop", 0)
        g.tick(10)
        self.assertGreaterEqual(self.b["minerals"][2], 14)
        g.order(0, "haul", 0, 4, "people")
        before = self.b["population"]
        g.tick(10)
        self.assertGreaterEqual(self.b["population"], before + 5)

    def test_fuel_caps_dispatch(self):
        self.g.beacons[0].append(2)
        self.a.update(ships=50000, fuel=53)
        self.g.order(0, "send", 0, 2, 85)
        self.assertEqual(self.g.fleets[0]["ships"], 300)
        self.assertEqual(self.a["fuel"], 0)
        self.assertEqual(self.a["ships"], 49700)

    def test_invalid_launch_spends_nothing(self):
        self.a["fuel"] = 0
        state = json.dumps(vars(self.g))
        for task, value in (("survey", None), ("settle", None), ("haul", "people"), ("design", {})):
            with self.assertRaises(ValueError):
                self.g.order(0, task, 0, 4, value)
        self.assertEqual(json.dumps(vars(self.g)), state)

    def test_preference_and_trait(self):
        g = Expedition(ROWS)
        g.order(0, "race", target=dict(ideal=self.b["env"], trait="scholars"))
        self.assertEqual(g.snapshot(0)["worlds"][4]["habitat"], 100)
        self.assertEqual(g.snapshot(0)["worlds"][0]["scienceRate"], .7)
        g.order(0, "start")
        with self.assertRaises(ValueError):
            g.order(0, "race", target=dict(ideal=[0, 0, 0], trait="engineers"))

    def test_design_matching_and_combat(self):
        g = self.g
        laser = g.designs[0].copy()
        torpedo = dict(laser, hull="cruiser", weapon="torpedo", stance="kite")
        self.assertGreater(engagement(20, 20, torpedo, laser)[0], 0)
        self.assertGreater(engagement(20, 20, laser, torpedo)[1], 0)
        g.beacons[0].append(2)
        g.order(0, "design", target=torpedo)
        g.order(0, "send", 0, 2, 80)
        g.order(0, "design", target=laser)
        self.assertEqual(g.fleets[0]["design"], torpedo)
        self.assertAlmostEqual(g.fleets[0]["end"], 500/4.8)
        g.tick(105)
        self.assertEqual(len(g.battles[0]), 1)
        self.assertEqual(g.battles[0], g.battles[2])
        self.assertEqual(g.snapshot(1)["battles"], [])

    def test_restore_and_rematch(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.frontier"
            room = Room(ROWS, path, Expedition)
            room.request(room.keys[0], dict(action="start"))
            room.request(room.keys[0], dict(action="survey", source=0, target=5))
            saved = Room.restore(path)
            self.assertIsInstance(saved.game, Expedition)
            self.assertEqual(saved.game.fleets, room.game.fleets)
            saved.game.phase = "over"
            saved.request(room.keys[0], dict(action="reset"))
            self.assertIsInstance(saved.game, Expedition)
            self.assertFalse(saved.game.fleets)
