"""Authoritative simulation. Coordinates are light years, time is in seconds."""

from math import hypot, isfinite

import production

HOUSES = ("Meridian", "Ember", "Iris", "Sol")
PRICE = 30
YEAR = 6  # simulation seconds per travel year
TECH_COST = (24, 80, 200)
BRANCHES = ("drives", "industry", "biology")
POLICIES = ("balanced", "mining", "shipyard", "science")


def settle(p):
    # Map reports supply geography only. Derive stable environments without
    # consuming the classic game's random stream.
    habitat = 100 if p["capital"] else 40 + (p["x"] * 17 + p["y"] * 7) % 61
    production.initialize(p)
    p.update(habitat=habitat, population=100 if p["capital"] else 10, policy="balanced")


def output(p, levels):
    workforce = .5 + p["population"] / 200
    policy = p["policy"]
    ore = p["ore"] / 5 * workforce
    work = (1.75 + 2.75 * p["capital"] + 2.25 * p["level"]) * workforce
    work += .4 * min(p["factory"], production.operators(p))
    science = p["population"] / 200
    if policy == "mining":
        ore *= 2
        work *= .5
    elif policy == "shipyard":
        work *= 1.5
        ore *= .5
    elif policy == "science":
        science *= 3
        work *= .5
    if p.get("trait") == "engineers":
        work *= 1.2
    if p.get("trait") == "scholars":
        science *= 1.4
    work *= 1 + .15 * levels["industry"]
    return dict(oreRate=ore, workRate=work, shipRate=work / production.COSTS["ship"][3],
                scienceRate=science, warp=6 + levels["drives"], speed=(6 + levels["drives"]) ** 2 / YEAR)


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
        for p in self.worlds:
            settle(p)
        self.tech = [dict.fromkeys(BRANCHES, 0) for _ in HOUSES]
        self.science = [0.0] * len(HOUSES)
        self.humans = 1
        self.stock = [15.0] * len(HOUSES)
        self.fleets = []
        self.events = []
        self.time = 0
        self.pace = .5
        self.next_ai = 5
        self.rally = [None] * len(HOUSES)
        self.next_supply = 12
        self.phase = "lobby"
        self.winner = None

    def snapshot(self, seat=None):
        worlds = [dict(p, **output(p, self.tech[p["owner"]]),
                       yieldRates=production.extraction(p), operators=production.operators(p),
                       defenseCrews=production.defense_crews(p)) if p["owner"] >= 0 else p
                  for p in self.worlds]
        return dict(worlds=worlds, builds=production.COSTS, tech=self.tech, science=self.science, costs=TECH_COST,
                    homes=self.homes, houses=HOUSES,
                    humans=self.humans, stock=self.stock, fleets=self.fleets,
                    events=self.events, time=self.time, pace=self.pace, phase=self.phase,
                    winner=self.winner, price=PRICE, rally=self.rally, supply=self.next_supply)

    def world(self, index):
        if type(index) is not int or not 0 <= index < len(self.worlds):
            raise ValueError("Unknown system")
        return self.worlds[index]

    def order(self, seat, action, source=None, target=None, share=None):
        if action == "pace":
            if (seat != 0 or type(target) not in (float, int) or target not in (.25, .5, 1)
                    or self.phase == "over"):
                raise ValueError("Only the host can select a valid speed")
            self.pace = target
            return
        if action == "start" and seat == 0 and self.phase == "lobby":
            self.phase = "live"
            return
        if action == "pause" and seat == 0 and self.phase in ("live", "paused"):
            self.phase = "paused" if self.phase == "live" else "live"
            return
        if self.phase != "live":
            raise ValueError("Match is not running")
        if action == "research":
            if target not in BRANCHES:
                raise ValueError("Unknown research field")
            level = self.tech[seat][target]
            if level >= len(TECH_COST) or self.science[seat] < TECH_COST[level]:
                raise ValueError("Research unavailable")
            self.science[seat] -= TECH_COST[level]
            self.tech[seat][target] += 1
            return
        a = self.world(source)
        if a["owner"] != seat:
            raise ValueError("Select one of your worlds")
        if action == "build":
            production.enqueue(a, target)
            return
        if action == "cancel":
            if (type(share) is not int or share != a["revision"] or
                    type(target) is not int or not 0 <= target < len(a["queue"])):
                raise ValueError("Unknown queue entry")
            a["queue"].pop(target)
            a["revision"] += 1
            if target == 0:
                a["work"] = 0.
            return
        if action == "policy":
            if target not in POLICIES:
                raise ValueError("Unknown colony policy")
            a["policy"] = target
            return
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
        speed = output(a, self.tech[seat])["speed"]
        self.fleets.append(dict(owner=seat, source=source, target=target, ships=ships,
                                start=self.time, end=self.time + distance(a, b) / speed))

    def automate(self, seat):
        owned = self.manage(seat)
        if not owned:
            return
        self.attack(seat, owned)

    def manage(self, seat):
        owned = [p for p in self.worlds if p["owner"] == seat]
        if not owned:
            return
        levels = self.tech[seat]
        preferences = BRANCHES[seat % 3:] + BRANCHES[:seat % 3]
        field = min(preferences, key=levels.get)
        if levels[field] < len(TECH_COST) and self.science[seat] >= TECH_COST[levels[field]]:
            self.order(seat, "research", target=field)
        for p in owned:
            if p["capital"] or p["id"] == self.rally[seat]:
                policy = "shipyard"
            elif p["habitat"] >= 75 and min(levels.values()) < len(TECH_COST):
                policy = "science"
            else:
                policy = "mining" if p["ore"] == 3 and self.stock[seat] < PRICE else "balanced"
            self.order(seat, "policy", p["id"], policy)
            if not p["queue"]:
                if p["mine"] < min(9, production.operators(p)) and min(p["minerals"][:2]) < 8:
                    self.order(seat, "build", p["id"], "mine")
                elif p["factory"] < min(4, production.operators(p)) and production.available(p, "factory"):
                    self.order(seat, "build", p["id"], "factory")
                elif p["capital"] and p["defense"] < min(5, production.defense_crews(p)) and production.available(p, "defense"):
                    self.order(seat, "build", p["id"], "defense")
        if self.stock[seat] >= PRICE:
            sites = [p for p in owned if p["level"] < 2]
            if sites:
                self.order(seat, "forge", max(sites, key=lambda p: p["ships"])["id"])
        return owned

    def attack(self, seat, owned):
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

    def reinforce(self, seat, p, target):
        self.order(seat, "send", p["id"], target, 50)

    def arrive(self, f):
        b = self.worlds[f["target"]]
        seat = f["owner"]
        if b["owner"] == seat:
            b["ships"] += f["ships"]
        else:
            # Each SDI battery intercepts up to three attackers once.
            intercepted = production.intercept(b, f["ships"])
            b["ships"] -= f["ships"] - intercepted
            if b["ships"] < 0:
                if b["owner"] >= 0 and self.rally[b["owner"]] == b["id"]:
                    self.rally[b["owner"]] = None
                b.update(owner=seat, ships=-b["ships"], policy="balanced", queue=[], work=0.,
                         revision=b["revision"] + 1,
                         population=min(b["population"], b["habitat"] + 15 * self.tech[seat]["biology"]))
                self.events.insert(0, [self.time, seat, b["id"]])
                del self.events[8:]

    def tick(self, dt):
        if self.phase != "live" or not isfinite(dt) or dt <= 0:
            return
        self.time += dt
        for p in self.worlds:
            if p["owner"] >= 0:
                seat = p["owner"]
                levels = self.tech[seat]
                limit = p["habitat"] + 15 * levels["biology"]
                growth = p["habitat"] / 100 * (1 + .25 * levels["biology"])
                p["population"] = min(limit, p["population"] + dt * growth)
                rates = output(p, levels)
                self.stock[seat] += dt * rates["oreRate"]
                self.science[seat] += dt * rates["scienceRate"]
                production.produce(p, dt, rates["workRate"])
        pending = []
        for f in sorted(self.fleets, key=lambda f: f["end"]):
            if self.time < f["end"]:
                pending.append(f)
                continue
            self.arrive(f)
        self.fleets = pending
        if self.time >= self.next_supply:
            self.next_supply += 12
            for p in self.worlds:
                seat = p["owner"]
                if seat < 0 or p["capital"] or p["ships"] < 12:
                    continue
                target = self.rally[seat]
                if target is not None and target != p["id"]:
                    self.reinforce(seat, p, target)
        capitals = {self.worlds[i]["owner"] for i in self.homes}
        if len(capitals) == 1:
            self.winner = capitals.pop()
            self.phase = "over"
        elif self.time >= self.next_ai:
            for seat in range(self.humans, len(HOUSES)):
                self.automate(seat)
            self.next_ai += 6
