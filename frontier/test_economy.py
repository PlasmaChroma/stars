import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from game import Game, TECH_COST
from server import Room
from test_game import ROWS


class EconomyTests(unittest.TestCase):
    def setUp(self):
        self.game = Game(ROWS)
        self.game.humans = 4
        self.game.order(0, "start")

    def test_tradeoffs_and_authority(self):
        game = self.game
        for seat, target in ((1, "science"), (0, "unknown")):
            with self.assertRaises(ValueError):
                game.order(seat, "policy", 0, target)
        for policy, ironium, ships, science in (("balanced", 3.6, .18, .5),
                                            ("science", 3.6, .09, 1.5),
                                            ("shipyard", 1.8, .27, .5),
                                            ("mining", 7.2, .09, .5)):
            game.order(0, "policy", 0, policy)
            p = game.snapshot()["worlds"][0]
            self.assertAlmostEqual(p["yieldRates"][0], ironium)
            self.assertAlmostEqual(p["shipRate"], ships)
            self.assertAlmostEqual(p["scienceRate"], science)

    def test_new_drives_only_affect_new_launches(self):
        game = self.game
        game.order(0, "policy", 0, "science")
        game.tick(16)
        game.order(0, "send", 0, 4, 25)
        game.order(0, "research", target="drives")
        game.order(0, "send", 0, 4, 25)
        self.assertEqual(game.science[0], 0)
        self.assertAlmostEqual(game.fleets[0]["end"], 16 + 25/6)
        self.assertAlmostEqual(game.fleets[1]["end"], 16 + 25*6/49)
        with self.assertRaises(ValueError):
            game.order(0, "research", target="biology")

    def test_capacity_and_industry(self):
        game = self.game
        game.science[0] = sum(TECH_COST) + TECH_COST[0]
        game.order(0, "research", target="industry")
        self.assertAlmostEqual(game.snapshot()["worlds"][0]["shipRate"], .18 * 1.15)
        for _ in TECH_COST:
            game.order(0, "research", target="biology")
        game.tick(100)
        self.assertEqual(game.worlds[0]["population"], 145)
        self.assertEqual(game.worlds[1]["population"], 100)
        with self.assertRaises(ValueError):
            game.order(0, "research", target="biology")

    def test_retired_forge_economy(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "old.frontier"
            room = Room(ROWS, path)
            room.game.worlds[0].update(factory=3, queue=["mine"])
            state = vars(room.game)
            path.write_text(json.dumps(dict(format="frontier-4", keys=room.keys, invite=room.invite,
                game=dict(state, stock=[99]*4, worlds=[dict(p, level=2, ore=3) for p in state["worlds"]]))))
            restored = Room.restore(path)
            self.assertEqual(vars(restored.game), state)
            restored.game.order(0, "start")
            with self.assertRaises(ValueError):
                restored.game.order(0, "forge", 0)
            self.assertAlmostEqual(restored.game.snapshot()["worlds"][0]["workRate"], 5.7)

    def test_legacy_campaign_upgrade(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "legacy.frontier"
            room = Room(ROWS, path)
            state = vars(room.game).copy()
            for field in ("science", "tech"):
                del state[field]
            for p in state["worlds"]:
                for field in ("population", "policy", "habitat"):
                    del p[field]
            path.write_text(json.dumps(dict(format="frontier-1", game=state,
                                            keys=room.keys, invite=room.invite)))
            restored = Room.restore(path)
            self.assertEqual(vars(restored.game), vars(Game(ROWS)))
            restored.request(room.keys[0], dict(action="start"))
            restored.request(room.keys[0], dict(action="policy", source=0, target="science"))
            restored.game.tick(16)
            restored.request(room.keys[0], dict(action="research", target="industry"))
            loaded = Room.restore(path)
            self.assertEqual(loaded.game.tech[0]["industry"], 1)
            self.assertEqual(loaded.game.worlds[0]["policy"], "science")
