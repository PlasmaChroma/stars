"""Real-time adaptation of Stars! mineral extraction and planet production."""

from math import ceil

# Ironium, boranium, germanium, work. Installation costs follow produce.c
# with default race settings and data/parts/planetary.yaml for SDI.
COSTS = {
    "mine": (0, 0, 0, 5),
    "factory": (0, 0, 4, 10),
    "defense": (5, 5, 5, 15),
    "ship": (2, 1, 0, 25),
}


def initialize(p):
    x, y = p["x"], p["y"]
    deposits = [20 + (x * a + y * b) % 71 for a, b in [(3, 7), (11, 2), (5, 13)]]
    p.update(concentration=[60, 50, 40] if p["capital"] else deposits,
             minerals=[30., 20., 16.] if p["capital"] else [10., 8., 4.],
             mine=6 if p["capital"] else 2, factory=0, defense=0, queue=[], revision=0, work=0.)


def operators(p):
    return max(2, int(p["population"] / 5))


def defense_limit(p):
    # Like CMaxOperableDefenses, round partial crews up. Frontier uses
    # millions of people and a ten-battery ceiling.
    return min(10, ceil(p["population"] / 10))


def intercept(p, ships):
    active = min(p["defense"], defense_limit(p))
    intercepted = min(ships, active * 3)
    p["defense"] -= (intercepted + 2) // 3
    return intercepted


def extraction(p):
    # Continuous counterpart of EstMineralsMined. A mining cycle takes 1s.
    mines = min(p["mine"], operators(p))
    if p["policy"] == "mining":
        mines *= 2
    elif p["policy"] == "shipyard":
        mines *= .5
    return [mines * c / 100 for c in p["concentration"]]


def available(p, item):
    return all(stock >= cost for stock, cost in zip(p["minerals"], COSTS[item]))


def enqueue(p, item):
    if not isinstance(item, str) or item not in COSTS or item == "ship":
        raise ValueError("Unknown installation")
    if len(p["queue"]) >= 20:
        raise ValueError("Production queue full")
    limit = defense_limit(p) if item == "defense" else operators(p)
    if p[item] + p["queue"].count(item) >= limit:
        raise ValueError("Installation limit reached")
    p["queue"].append(item)


def produce(p, dt, work_rate):
    for i, rate in enumerate(extraction(p)):
        p["minerals"][i] += dt * rate
    work = dt * work_rate
    while p["queue"]:
        item = p["queue"][0]
        cost = COSTS[item]
        if not available(p, item):
            return
        used = min(work, cost[3] - p["work"])
        p["work"] += used
        work -= used
        if p["work"] < cost[3]:
            return
        for i in range(3):
            p["minerals"][i] -= cost[i]
        p[item] += 1
        p["queue"].pop(0)
        p["revision"] += 1
        p["work"] = 0.
    # Idle yards use surplus work to build the standing fleet. Fractional
    # ship progress follows Frontier's existing garrison accounting.
    ships = min(work / COSTS["ship"][3], p["minerals"][0] / 2, p["minerals"][1])
    p["minerals"][0] -= 2 * ships
    p["minerals"][1] -= ships
    p["ships"] += ships
