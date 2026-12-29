"""Expedition rules. All decisions, including sensor visibility, belong to the host."""

from math import ceil

from game import Game, HOUSES, distance, output

TRAITS = ("engineers", "scholars", "navigators")
CARGO = ("ironium", "boranium", "germanium", "people")
DESIGN = {"hull": ("frigate", "cruiser"), "weapon": ("laser", "torpedo"),
          "screen": ("shield", "armor"), "stance": ("rush", "kite")}
SCAN = 95
BEACON = 120


def fit(p, race):
    # Map reports lack environmental data. Use three stable 0..100 scales.
    return max(10, 100 - sum(abs(x - y) for x, y in zip(p["env"], race["ideal"])) // 2)


def fuel_cost(a, b, ships):
    return ceil(distance(a, b) / 10) + ceil(ships / 100)


def salvo(design, opponent, far):
    # One shot per surviving hull. Armor resists torpedoes, shields resist lasers.
    laser = design["weapon"] == "laser"
    counter = laser == (opponent["screen"] == "armor")
    damage = 1.25 if counter else .8
    if laser == far:
        damage *= .55
    if design["hull"] == "cruiser":
        damage *= 1.25
    return damage


def engagement(ships, guard, attack, defense):
    # Simultaneous fire at range, then a decisive exchange. Each kiting
    # formation buys an extra long-range volley before the lines meet.
    volleys = (attack["stance"] == "kite") + (defense["stance"] == "kite")
    rounds = []
    for _ in range(volleys):
        if ships <= 0 or guard <= 0:
            break
        hit = ships * salvo(attack, defense, True) * .18
        returned = guard * salvo(defense, attack, True) * .18
        guard = max(0, guard - hit)
        ships = max(0, ships - returned)
        rounds.append([round(ships, 1), round(guard, 1)])
    ratio = salvo(attack, defense, False) / salvo(defense, attack, False)
    balance = guard - ships * ratio
    guard, ships = max(0, balance), max(0, -balance / ratio)
    rounds.append([round(ships, 1), round(guard, 1)])
    return ships, guard, rounds


class Expedition(Game):
    def __init__(self, rows):
        super().__init__(rows)
        self.races = [dict(ideal=[50, 50, 50], trait=TRAITS[i % 3]) for i in range(4)]
        self.designs = [dict(hull="frigate", weapon="laser", screen="shield", stance="rush")
                        for _ in HOUSES]
        self.beacons = [[] for _ in HOUSES]
        self.reports = [[] for _ in HOUSES]
        self.next_route = 12
        self.battles = [[] for _ in HOUSES]
        for p in self.worlds:
            x, y = p["x"], p["y"]
            p.update(env=[(x*u+y*v) % 101 for u, v in ((11, 3), (5, 17), (7, 19))],
                     fuel=100., route=None)
            if p["capital"]:
                self.configure(p["owner"], self.races[p["owner"]])
            else:
                p.update(population=0., ships=0., mine=0, minerals=[0., 0., 0.])

    def configure(self, seat, race):
        if (not isinstance(race, dict) or race.get("trait") not in TRAITS or
                not isinstance(race.get("ideal"), list) or len(race["ideal"]) != 3 or
                any(type(x) is not int or not 0 <= x <= 100 for x in race["ideal"])):
            raise ValueError("Choose a trait and three environmental preferences")
        self.races[seat] = dict(trait=race["trait"], ideal=race["ideal"][:])
        home = self.worlds[self.homes[seat]]
        home.update(env=race["ideal"][:], trait=race["trait"])

    def sensors(self, seat):
        centers = [(p, SCAN) for p in self.worlds if p["owner"] == seat]
        centers.extend((self.worlds[i], BEACON) for i in self.beacons[seat])
        return centers

    def visible(self, seat):
        centers = self.sensors(seat)
        return {p["id"] for p in self.worlds if any(distance(a, p) <= r for a, r in centers)}

    def contacts(self, seat):
        # A sensor return is a position, not the other commander's orders.
        centers = self.sensors(seat)
        for f in self.fleets:
            if f["owner"] == seat:
                continue
            a, b = self.worlds[f["source"]], self.worlds[f["target"]]
            t = (self.time - f["start"]) / max(.001, f["end"] - f["start"])
            point = {k: a[k] + t * (b[k] - a[k]) for k in ("x", "y")}
            if any(distance(point, c) <= r for c, r in centers):
                yield dict(point, owner=f["owner"], ships=f["ships"])

    def snapshot(self, seat):
        data = super().snapshot(seat)
        seen = self.visible(seat)
        for i, p in enumerate(data["worlds"]):
            if i not in seen:
                data["worlds"][i] = dict(id=i, x=p["x"], y=p["y"], name=p["name"], unknown=True)
            elif p["owner"] != seat:
                survey = {k: p[k] for k in ("id", "x", "y", "name", "owner", "ships", "ore",
                                           "defense", "capital", "env", "concentration", "population")}
                survey["habitat"] = fit(p, self.races[seat])
                data["worlds"][i] = survey
        for key in ("homes", "rally", "stock", "tech", "science"):
            data[key] = [v if i == seat else None for i, v in enumerate(data[key])]
        data["events"] = [e for e in self.events if e[2] in seen]
        data["fleets"] = [f for f in self.fleets if f["owner"] == seat]
        data["contacts"] = list(self.contacts(seat))
        data["battles"] = self.battles[seat]
        data.update(race=self.races[seat], design=self.designs[seat], reports=self.reports[seat],
                    beacons=self.beacons[seat], scan=SCAN, beaconRadius=BEACON)
        return data

    def log(self, seat, text):
        self.reports[seat].insert(0, [self.time, text])
        del self.reports[seat][16:]

    def order(self, seat, action, source=None, target=None, share=None):
        if action == "race" and self.phase == "lobby":
            self.configure(seat, target)
            return
        if action == "design" and self.phase in ("lobby", "live"):
            if not isinstance(target, dict) or target.keys() != DESIGN.keys() or any(
                    target[k] not in options for k, options in DESIGN.items()):
                raise ValueError("Invalid refit")
            self.designs[seat] = target.copy()
            return
        if action not in ("send", "survey", "settle", "haul", "route", "stop"):
            return super().order(seat, action, source, target, share)
        a = self.world(source)
        if self.phase != "live" or a["owner"] != seat:
            raise ValueError("Select an active colony you control")
        if action == "stop":
            a["route"] = None
            return
        b = self.world(target)
        if a is b or (action != "survey" and target not in self.visible(seat)):
            raise ValueError("Survey the destination first")
        if action in ("haul", "route"):
            if b["owner"] != seat or share not in CARGO:
                raise ValueError("Choose a friendly destination and cargo")
            if action == "route":
                a["route"] = [target, share]
                return
        self.launch(a, b, action, share)

    def launch(self, a, b, action, share):
        seat = a["owner"]
        design = self.designs[seat]
        speed = output(a, self.tech[seat])["speed"]
        cost = [0, 0, 0]
        people = 0
        ships = 1
        if action == "survey":
            speed *= 1.5
        elif action == "settle":
            if b["owner"] != -1:
                raise ValueError("World already inhabited")
            people, cost = 5, [4, 0, 4]
        elif action == "haul":
            if share == "people":
                people = 5
            else:
                cost[CARGO.index(share)] = 10
        elif action == "send":
            if b["owner"] < 0:
                raise ValueError("Use a colony ship on an empty world")
            if type(share) is not int or not 1 <= share <= 100:
                raise ValueError("Choose a fleet share")
            ships = min(int(a["ships"])-1, int(a["ships"]*share/100))
            # Reserve the route cost before dividing hulls into fuel groups.
            capacity = (int(a["fuel"]) - ceil(distance(a, b) / 10)) * 100
            if capacity < 1:
                raise ValueError("Refuel before launching this fleet")
            ships = min(ships, capacity)
            if design["hull"] == "cruiser":
                speed *= .8
                cost[0] = ceil(ships / 5)
        fuel = fuel_cost(a, b, ships)
        if ships < 1 or a["ships"] < ships + 1:
            raise ValueError("Leave one hull on guard")
        if a["fuel"] < fuel:
            raise ValueError(f"Need {fuel} fuel at the launch site")
        if a["population"] < people + 1 or any(x < y for x, y in zip(a["minerals"], cost)):
            raise ValueError("Insufficient cargo, colonists or refit minerals")
        a["fuel"] -= fuel
        a["ships"] -= ships
        a["population"] -= people
        for i in range(3):
            a["minerals"][i] -= cost[i]
        self.fleets.append(dict(owner=seat, source=a["id"], target=b["id"], ships=ships,
                                mission=action, cargo=cost if action == "haul" else [0, 0, 0],
                                people=people, design=design.copy(), start=self.time,
                                end=self.time + distance(a, b) / speed))

    def arrive(self, f):
        seat, mission = f["owner"], f["mission"]
        b = self.worlds[f["target"]]
        name = b["name"]
        if mission == "survey":
            if b["id"] not in self.beacons[seat]:
                self.beacons[seat].append(b["id"])
            self.log(seat, f"{name} surveyed · {fit(b, self.races[seat])}% fit")
            return
        if b["owner"] == seat:
            b["ships"] += f["ships"]
            for i in range(3):
                b["minerals"][i] += f["cargo"][i]
            limit = b["habitat"] + 15*self.tech[seat]["biology"]
            b["population"] = min(limit, b["population"] + f["people"])
            if mission != "send":
                self.log(seat, f"Transport delivered to {name}")
            return
        if mission == "settle" and b["owner"] == -1:
            b.update(owner=seat, population=f["people"], ships=0., mine=2, minerals=[6., 4., 4.],
                     habitat=fit(b, self.races[seat]), trait=self.races[seat]["trait"])
            self.log(seat, f"Founded {name} · {f['people']}M settlers")
        elif mission != "send":
            self.log(seat, f"{name} no longer available · expedition lost")
            return
        else:
            defender = b["owner"]
            attack, guard = f["design"], self.designs[defender]
            intercepted = min(f["ships"], b["defense"] * 3)
            b["defense"] -= (intercepted + 2) // 3
            survivors, garrison, rounds = engagement(f["ships"] - intercepted, b["ships"], attack, guard)
            result = "fell" if survivors > 0 else "held"
            for player in (seat, defender):
                self.log(player, f"{name} {result} · {f['ships']} {attack['weapon']} vs "
                         f"{int(b['ships'])} {guard['screen']} · SDI {intercepted}")
                self.battles[player].insert(0, dict(time=self.time, site=b["id"], attacker=seat,
                    defender=defender, attack=attack, guard=guard, rounds=rounds,
                    initial=[f["ships"], round(b["ships"], 1)], intercepted=intercepted))
                del self.battles[player][8:]
            if survivors <= 0:
                b["ships"] = garrison
                return
            if self.rally[defender] == b["id"]:
                self.rally[defender] = None
            habitat = fit(b, self.races[seat])
            b.update(owner=seat, ships=survivors, policy="balanced", route=None, queue=[],
                     revision=b["revision"]+1, work=0., habitat=habitat, trait=self.races[seat]["trait"],
                     population=min(b["population"], habitat + 15*self.tech[seat]["biology"]))
        self.events.insert(0, [self.time, seat, b["id"]])
        del self.events[8:]

    def reinforce(self, seat, p, target):
        try:
            self.launch(p, self.worlds[target], "send", 50)
        except ValueError:
            pass  # Retry after refueling or mining the next batch of ironium.

    def tick(self, dt):
        before = self.time
        super().tick(dt)
        if self.time == before or self.phase != "live":
            return
        dispatch = self.time >= self.next_route
        if dispatch:
            self.next_route += 12
        for p in self.worlds:
            if p["owner"] < 0:
                continue
            p["fuel"] = min(200., p["fuel"] + dt * (4 if p["trait"] == "navigators" else 2))
            if dispatch and p["route"]:
                target, cargo = p["route"]
                if self.worlds[target]["owner"] != p["owner"]:
                    p["route"] = None
                    continue
                try:
                    self.launch(p, self.worlds[target], "haul", cargo)
                except ValueError:
                    continue  # A standing order can wait for the next load.

    def attack(self, seat, owned):
        # Distinct ship doctrines keep counter-design useful in solo play.
        self.designs[seat] = dict(hull="frigate", weapon="laser" if seat % 2 else "torpedo",
                                  screen="armor" if seat in (1, 2) else "shield",
                                  stance="rush" if seat % 2 else "kite")
        seen = self.visible(seat)
        inbound = {f["target"] for f in self.fleets if f["owner"] == seat}
        rivals = [p for p in self.worlds if p["id"] in seen and p["owner"] not in (-1, seat)]
        if rivals:
            goal = min(rivals, key=lambda p: (not p["capital"], min(distance(p,a) for a in owned)))
            self.rally[seat] = min(owned, key=lambda a: distance(goal, a))["id"]
        for a in sorted(owned, key=lambda p: -p["ships"])[:4]:
            if a["ships"] < 3:
                continue
            candidates = [p for p in self.worlds if p["id"] in seen and p["owner"] == -1
                          and p["id"] not in inbound and distance(a, p) < 260]
            if rivals and a["id"] == self.rally[seat] and a["ships"] > 25:
                action, b = "send", goal
            elif candidates and a["population"] >= 10:
                action = "settle"
                b = min(candidates, key=lambda p: distance(a, p) - fit(p,self.races[seat]))
            else:
                unknown = [p for p in self.worlds if p["id"] not in seen and p["id"] not in inbound]
                if not unknown:
                    continue
                action, b = "survey", min(unknown, key=lambda p: distance(a,p))
            try:
                self.launch(a, b, action, 85)
                inbound.add(b["id"])
            except ValueError:
                continue
