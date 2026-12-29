import unittest

from game import Game
from test_game import ROWS


class ProductionTests(unittest.TestCase):
    def setUp(self):
        self.g = Game(ROWS)
        self.g.humans = 4
        self.g.order(0, "start")
        self.p = self.g.worlds[0]

    def test_local_shortage_and_recovery(self):
        self.p.update(minerals=[0, 0, 0], mine=0)
        self.g.order(0, "build", 0, "factory")
        self.g.tick(5)
        self.assertEqual(self.p["work"], 0)
        self.assertEqual(self.p["ships"], 42)
        self.assertEqual(self.p["minerals"], [0, 0, 0])
        self.g.order(0, "cancel", 0, 0, 0)
        self.g.order(0, "build", 0, "mine")
        self.g.tick(2)
        self.assertEqual(self.p["mine"], 1)
        self.g.tick(1)
        self.assertAlmostEqual(self.p["ships"], 42.3)

    def test_build_cost_and_queue_changes(self):
        self.g.order(0, "build", 0, "factory")
        self.g.order(0, "build", 0, "defense")
        self.g.tick(3)
        self.assertEqual(self.p["factory"], 1)
        self.assertAlmostEqual(self.p["minerals"][2], 16 + 3*2.4 - 4)
        self.assertAlmostEqual(self.p["work"], 3.5)
        with self.assertRaises(ValueError):
            self.g.order(0, "cancel", 0, 0, 0)
        self.g.order(0, "cancel", 0, 0, 1)
        self.assertEqual(self.p["work"], 0)
        self.assertEqual(self.p["queue"], [])

    def test_ownership_and_staff(self):
        for seat, job in [(1, "mine"), (0, "unknown")]:
            with self.assertRaises(ValueError):
                self.g.order(seat, "build", 0, job)
        self.p["mine"] = 20
        with self.assertRaises(ValueError):
            self.g.order(0, "build", 0, "mine")

    def test_sdi_and_capture(self):
        self.p.update(ships=3, defense=2)
        self.g.order(0, "build", 0, "factory")
        for ships in (4, 10):
            self.g.fleets.append(dict(ships=ships, target=0, end=.1, owner=1))
        self.g.tick(.1)
        self.assertEqual(self.p["owner"], 1)
        self.assertEqual(self.p["ships"], 7)
        self.assertEqual(self.p["queue"], [])
        self.assertEqual(self.p["defense"], 0)
