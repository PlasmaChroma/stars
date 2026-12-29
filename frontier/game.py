"""Authoritative simulation. Coordinates are light years, time is in seconds."""

from math import hypot, isfinite

HOUSES = ("Meridian", "Ember", "Iris", "Sol")
PRICE = 30


def distance(a, b):
    return hypot(a["x"] - b["x"], a["y"] - b["y"])


class Game:
    def __init__(self, rows):
        self.worlds = [
            dict(id=i, name=name, x=x, y=y, owner=-1, ships=3 + i % 8,
                 level=0, capital=False, ore=1 + (x + y) % 3)
            for i, (x, y, name) in enumerate(rows)
        ]
        self.homes = []
        for fx, fy in ((0, 1), (1, 0), (1, 1), (0, 0)):
            corner = {k: (max if f else min)(p[k] for p in self.worlds)
                      for k, f in (("x", fx), ("y", fy))}
            home = min((p for p in self.worlds if not p["capital"]),
                       key=lambda p: distance(p, corner))
            home.update(owner=len(self.homes), ships=42, capital=True, ore=3)
            self.homes.append(home["id"])
        self.humans = 1
        self.stock = [15.0] * len(HOUSES)
        self.fleets = []
        self.events = []
        self.time = 0
        self.next_ai = 5
        self.rally = [None] * len(HOUSES)
        self.next_supply = 12
        self.phase = "lobby"
        self.winner = None

    def snapshot(self):
        return dict(worlds=self.worlds, homes=self.homes, houses=HOUSES,
                    humans=self.humans, stock=self.stock, fleets=self.fleets,
                    events=self.events, time=self.time, phase=self.phase,
                    winner=self.winner, price=PRICE, rally=self.rally, supply=self.next_supply)

    def world(self, index):
        if type(index) is not int or not 0 <= index < len(self.worlds):
            raise ValueError("Unknown system")
        return self.worlds[index]

    def order(self, seat, action, source=None, target=None, share=None):
        if action == "start" and seat == 0 and self.phase == "lobby":
            self.phase = "live"
            return
        if action == "pause" and seat == 0 and self.phase in ("live", "paused"):
            self.phase = "paused" if self.phase == "live" else "live"
            return
        if self.phase != "live":
            raise ValueError("Match is not running")
        a = self.world(source)
        if a["owner"] != seat:
            raise ValueError("Select one of your worlds")
        if action == "rally":
            self.rally[seat] = None if self.rally[seat] == source else source
            return
        if action == "forge":
            if a["level"] >= 2 or self.stock[seat] < PRICE:
                raise ValueError("Requires 30 ore and an open forge slot")
            self.stock[seat] -= PRICE
            a["level"] += 1
            return
        b = self.world(target)
        if action != "send" or a is b or type(share) is not int or not 1 <= share <= 100:
            raise ValueError("Invalid course")
        ships = min(int(a["ships"]) - 1, int(a["ships"] * share / 100))
        if ships < 1:
            raise ValueError("Leave at least one ship on guard")
        a["ships"] -= ships
        speed = 24 + 6 * a["level"]
        self.fleets.append(dict(owner=seat, source=source, target=target, ships=ships,
                                start=self.time, end=self.time + distance(a, b) / speed))

    def automate(self, seat):
        owned = [p for p in self.worlds if p["owner"] == seat]
        if not owned:
            return
        if self.stock[seat] >= PRICE:
            sites = [p for p in owned if p["level"] < 2]
            if sites:
                self.order(seat, "forge", max(sites, key=lambda p: p["ships"])["id"])
        # Concentrate reserves for assaults on fortified capitals.
        enemies = [self.worlds[i] for i in self.homes if self.worlds[i]["owner"] != seat]
        if len(owned) >= 6 and enemies:
            front = min(owned, key=lambda a: min(distance(a, b) for b in enemies))
            self.rally[seat] = front["id"]
        inbound = {f["target"] for f in self.fleets if f["owner"] == seat}
        for a in sorted(owned, key=lambda p: -p["ships"])[:3]:
            if a["id"] == self.rally[seat] and enemies:
                capital = min(enemies, key=lambda b: distance(a, b))
                if a["ships"] > 1.3 * (capital["ships"] + distance(a, capital) / 12):
                    self.order(seat, "send", a["id"], capital["id"], 90)
                    continue
            targets = [b for b in self.worlds if b["owner"] != seat and
                       b["id"] not in inbound and b["ships"] + 1 < a["ships"] * .65]
            if targets:
                def cost(b):
                    return distance(a, b) + b["ships"] * 3 - 80 * b["capital"] - 10 * b["ore"]
                b = min(targets, key=cost)
                self.order(seat, "send", a["id"], b["id"], 70)
                inbound.add(b["id"])

    def tick(self, dt):
        if self.phase != "live" or not isfinite(dt) or dt <= 0:
            return
        self.time += dt
        for p in self.worlds:
            if p["owner"] >= 0:
                self.stock[p["owner"]] += dt * p["ore"] / 5
                rate = .35 + .55 * p["capital"] + .45 * p["level"]
                p["ships"] += dt * rate
        pending = []
        for f in sorted(self.fleets, key=lambda f: f["end"]):
            if self.time < f["end"]:
                pending.append(f)
                continue
            b = self.worlds[f["target"]]
            seat = f["owner"]
            if b["owner"] == seat:
                b["ships"] += f["ships"]
            else:
                b["ships"] -= f["ships"]
                if b["ships"] < 0:
                    if b["owner"] >= 0 and self.rally[b["owner"]] == b["id"]:
                        self.rally[b["owner"]] = None
                    b.update(owner=seat, ships=-b["ships"])
                    self.events.insert(0, [self.time, seat, b["id"]])
                    del self.events[8:]
        self.fleets = pending
        if self.time >= self.next_supply:
            self.next_supply += 12
            for p in self.worlds:
                seat = p["owner"]
                if seat < 0 or p["capital"] or p["ships"] < 12:
                    continue
                target = self.rally[seat]
                if target is not None and target != p["id"]:
                    self.order(seat, "send", p["id"], target, 50)
        capitals = {self.worlds[i]["owner"] for i in self.homes}
        if len(capitals) == 1:
            self.winner = capitals.pop()
            self.phase = "over"
        elif self.time >= self.next_ai:
            for seat in range(self.humans, len(HOUSES)):
                self.automate(seat)
            self.next_ai += 6
