import unittest

from game import Game
from test_game import ROWS


class ProductionTests(unittest.TestCase):
    def setUp(self):
        self.g = Game(ROWS)
        self.g.humans = 4
        self.g.order(0, "start")
        self.p = self.g.worlds[0]

    def test_idle_yard_capacity(self):
        self.g.tick(50)
        self.assertAlmostEqual(self.p["ships"], 42 + 9)
        self.assertAlmostEqual(self.p["minerals"][0], 30 + 50 * 3.6 - 18)
        self.assertAlmostEqual(self.p["minerals"][1], 20 + 50 * 3 - 9)

    def test_local_shortage_and_recovery(self):
        self.p.update(minerals=[0, 0, 0], mine=0, concentration=[20, 50, 40])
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
        self.assertAlmostEqual(self.p["ships"], 42.1)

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

    def test_population_limits_include_orders(self):
        self.p.update(population=10, mine=1, factory=1)
        for item in ("mine", "factory"):
            self.g.order(0, "build", 0, item)
            with self.assertRaises(ValueError):
                self.g.order(0, "build", 0, item)
        for _ in range(10):
            self.g.order(0, "build", 0, "defense")
        with self.assertRaises(ValueError):
            self.g.order(0, "build", 0, "defense")
        self.assertEqual(self.g.snapshot()["worlds"][0]["defenseCrews"], 1)
        self.p["population"] = 11
        self.assertEqual(self.g.snapshot()["worlds"][0]["defenseCrews"], 2)
        self.p["population"] = 145
        self.assertEqual(self.g.snapshot()["worlds"][0]["defenseCrews"], 10)

    def test_idle_defenses_reactivate(self):
        self.p.update(population=5, defense=3, ships=20)
        self.g.arrive(dict(target=0, owner=1, ships=6))
        self.assertEqual((self.p["defense"], self.p["ships"]), (2, 17))
        self.p["population"] = 20
        self.g.arrive(dict(target=0, owner=1, ships=6))
        self.assertEqual((self.p["defense"], self.p["ships"]), (0, 17))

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
