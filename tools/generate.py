#!/usr/bin/env python3
"""Generate new levels that are proven solvable.

  python3 tools/generate.py --kind dark --with portal glass --count 3
  python3 tools/generate.py --kind mirror --with saw --moves 6 10 --add

Every move in a generated solution is made after everything has stopped, so the
player never needs quick reactions. Run with --help for all options.
Without --add the levels are only written to --out, as one JSON file each.
"""
import argparse
import copy
import json
import math
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import leveltool                                            # also puts the game on sys.path
from world import World, as_balls, circle_hits              # noqa: E402

D = leveltool.PULL
CW, CH, X0, Y0, NX, NY = 130, 116, 10, 10, 6, 5             # the room as a 6 x 5 grid of cells

# feature name -> (level key, words for the hint)
FEATURES = {
    "portal": ("portals", "portal"), "door": ("switches", "a locked goal"),
    "crate": ("crates", "a crate and plate"), "glass": ("glass", "glass"),
    "gate": ("bars", "swing gates"), "seesaw": ("bars", "seesaws"),
    "magnet": ("magnets", "magnets"), "zone": ("zones", "zero gravity"),
    "water": ("water", "water"), "pad": ("pads", "bounce pads"), "fan": ("fans", "fans"),
    "saw": ("saws", "saws"), "mover": ("movers", "a moving platform"),
    "pendulum": ("pendulums", "pendulums"), "heavy": ("weights", "a heavy ball"),
    "light": ("weights", "a light ball"),
}
EMPTY = ("switches", "zones", "fans", "pads", "portals", "gems", "crates", "glass", "movers",
         "saws", "magnets", "water", "bars", "pendulums", "weights")


def cx(i):
    return X0 + i * CW + CW // 2


def cy(j):
    return Y0 + j * CH + CH // 2


def cell(rng, used):
    """A grid cell nothing else has taken."""
    while True:
        c = (rng.randrange(NX), rng.randrange(NY))
        if c not in used:
            used.add(c)
            return c


def wall(rng):
    i, j = rng.randrange(NX), rng.randrange(NY)
    if rng.random() < 0.5:
        return [min(780, X0 + i * CW), min(574, Y0 + (j + 1) * CH - 8),
                CW if rng.random() < 0.75 else CW // 2, 16]
    return [min(774, X0 + (i + 1) * CW - 8), Y0 + j * CH, 16, CH]


def spike(rng):
    i, j, side = rng.randrange(NX), rng.randrange(NY), rng.choice("udlr")
    x, y = X0 + i * CW, Y0 + j * CH
    return {"u": [x + 35, y, 60, 14], "d": [x + 35, y + CH - 14, 60, 14],
            "l": [x, y + 28, 14, 60], "r": [x + CW - 14, y + 28, 14, 60]}[side]


def add_feature(level, name, rng, used):
    if name == "portal":
        a, b = cell(rng, used), cell(rng, used)
        level["portals"].append({"a": [cx(a[0]), cy(a[1])], "b": [cx(b[0]), cy(b[1])]})
    elif name in ("door", "crate"):             # box the first goal in, one side is a door
        gx, gy = level["goal_rect"][0] + 32, level["goal_rect"][1] + 32
        box = [[gx - 52, gy - 52, 104, 12], [gx - 52, gy + 40, 104, 12],
               [gx - 52, gy - 52, 12, 104], [gx + 40, gy - 52, 12, 104]]
        door = box.pop(rng.randrange(4))
        level["walls"] += box
        p = cell(rng, used)
        level["switches"].append({"plate": [cx(p[0]) - 40, Y0 + (p[1] + 1) * CH - 22, 80, 18],
                                  "door": door, "hold": name == "crate"})
        if name == "crate":
            c = cell(rng, used)
            level["crates"].append([cx(c[0]), cy(c[1]), 44])
    elif name == "glass":
        level["glass"] += [wall(rng) for _ in range(3)]
    elif name == "gate":
        for _ in range(2):
            i, j = rng.randrange(1, NX), rng.randrange(NY - 1)
            level["bars"].append({"kind": "gate", "pivot": [X0 + i * CW, Y0 + j * CH + 4],
                                  "length": CH - 10, "angle": 90, "swing": 90})
    elif name == "seesaw":
        for _ in range(2):
            c = cell(rng, used)
            level["bars"].append({"kind": "seesaw", "pivot": [cx(c[0]), cy(c[1])],
                                  "length": 120, "angle": 0, "swing": 35})
    elif name == "magnet":
        for _ in range(2):
            c = cell(rng, used)
            level["magnets"].append({"pos": [cx(c[0]), cy(c[1])], "radius": 120,
                                     "push": rng.choice([1, -1])})
    elif name in ("zone", "water"):
        for _ in range(1 if name == "zone" else 2):
            c = cell(rng, used)
            level["zones" if name == "zone" else "water"].append(
                [X0 + c[0] * CW, Y0 + c[1] * CH, CW, CH])
    elif name == "pad":
        for _ in range(3):
            x, y = X0 + rng.randrange(NX) * CW, Y0 + rng.randrange(NY) * CH
            rect, way = rng.choice([([x + 35, y, 60, 16], [0, 1]),
                                    ([x + 35, y + CH - 16, 60, 16], [0, -1]),
                                    ([x, y + 28, 16, 60], [1, 0]),
                                    ([x + CW - 16, y + 28, 16, 60], [-1, 0])])
            level["pads"].append({"rect": rect, "dir": way})
    elif name == "fan":
        for _ in range(2):
            c = cell(rng, used)
            level["fans"].append({"rect": [X0 + c[0] * CW, Y0 + c[1] * CH, CW, CH],
                                  "dir": rng.choice([[0, -1], [0, 1], [1, 0], [-1, 0]])})
    elif name == "saw":
        for _ in range(2):
            c = cell(rng, used)
            x, y = cx(c[0]), cy(c[1])
            dx, dy = rng.choice([(45, 0), (0, 40), (0, 0)])
            level["saws"].append({"a": [x - dx, y - dy], "b": [x + dx, y + dy],
                                  "period": rng.choice([2.5, 3, 4])})
    elif name == "mover":
        c = cell(rng, used)
        x, y = X0 + c[0] * CW + 10, Y0 + c[1] * CH + 50
        if rng.random() < 0.5:
            level["movers"].append({"rect": [x, y, 80, 16], "to": [min(700, x + CW), y],
                                    "period": rng.choice([4, 5])})
        else:
            level["movers"].append({"rect": [x + 30, y - 40, 16, 80],
                                    "to": [x + 30, min(500, y + 60)], "period": rng.choice([4, 5])})
    elif name == "pendulum":
        for _ in range(2):
            c = cell(rng, used)
            level["pendulums"].append({"pivot": [cx(c[0]), Y0 + c[1] * CH + 6],
                                       "length": 80, "angle": 90})


def layout(rng, args):
    used, n = set(), args.balls
    level = {"walls": [wall(rng) for _ in range(rng.randrange(9, 15))],
             "hazards": [spike(rng) for _ in range(rng.randrange(3, 8))]}
    level.update({k: [] for k in EMPTY})
    level["gravity_start"] = [0, 0]
    level["damping_start"] = 0.05 if args.kind == "dark" else rng.choice([0.06, 0.1])
    balls, goals = [], []
    for _ in range(n):
        c = cell(rng, used)
        balls.append([cx(c[0]), cy(c[1])])
    for _ in range(n):
        c = cell(rng, used)
        goals.append([cx(c[0]) - 32, cy(c[1]) - 32, 64, 64])
    level["start_pos"] = balls if n > 1 else balls[0]
    level["goal_rect"] = goals[0]
    if n > 1:
        level["goals"] = goals
    if args.kind == "mirror":
        level["mirrored"] = [False, True, False][:n]
    for name in args.features:
        if name in ("heavy", "light"):
            level["weights"] = [name] + ["normal"] * (n - 1)
        else:
            add_feature(level, name, rng, used)
    if args.together:
        level["together"] = True
    return level


def mutate(level, rng):
    """Change one wall or hazard, to climb towards a longer puzzle."""
    new, k = copy.deepcopy(level), rng.random()
    if k < 0.35 and new["walls"]:
        new["walls"][rng.randrange(len(new["walls"]))] = wall(rng)
    elif k < 0.55 and len(new["walls"]) < 22:
        new["walls"].append(wall(rng))
    elif k < 0.8 and new["hazards"]:
        new["hazards"][rng.randrange(len(new["hazards"]))] = spike(rng)
    elif len(new["hazards"]) < 9:
        new["hazards"].append(spike(rng))
    else:
        new["walls"].append(wall(rng))
    return new


def valid(level):
    solid = level["walls"] + level["glass"] + [s["door"] for s in level["switches"]]
    keep_clear = solid + level["hazards"] + [m["rect"] for m in level["movers"]] + \
        [p["rect"] for p in level["pads"]]
    for p in as_balls(level["start_pos"]):
        if any(circle_hits(p, r, 20) for r in keep_clear):
            return False
        if any(math.dist(p, s[e]) < 70 for s in level["saws"] for e in "ab"):
            return False
        if any(math.dist(p, s["pivot"]) < 130 for s in level["pendulums"]):
            return False
    for g in level.get("goals") or [level["goal_rect"]]:
        centre = (g[0] + 32, g[1] + 32)
        if any(circle_hits(centre, r, 16) for r in level["walls"] + level["hazards"] + level["glass"]):
            return False
    return True


def push(world, gravity, limit=600):
    """Push one way until everything stops. Returns (outcome, steps)."""
    world.space.gravity, quiet = gravity, 0
    for f in range(1, limit + 1):
        events = world.step()
        if "dead" in events or "won" in events:
            return ("dead" if "dead" in events else "won"), f
        still = (all(abs(world.balls[i].velocity) < 6 for i in world.active())
                 and all(abs(b.velocity) < 6 and abs(b.angular_velocity) < 0.15 for b in world.loose))
        quiet = quiet + 1 if f > 8 and still else 0
        if quiet >= 8:
            return "rest", f
    return "busy", limit


def state_key(world, gravity):
    return ((gravity, tuple(world.docked), tuple(world.open), tuple(world.broken))
            + tuple((int(b.position.x // 12), int(b.position.y // 12))
                    for i, b in enumerate(world.balls) if not world.docked[i])
            + tuple((int(c[0].position.x // 12), int(c[0].position.y // 12)) for c in world.crates)
            + tuple(int(b[0].angle * 6) for b in world.bars))


def shortest(level, max_states=800, max_depth=20):
    """Breadth-first search over pushes: the fewest moves that win, or None."""
    world = World(level)
    frontier, seen = [(world.snapshot(), [])], set()
    for _ in range(max_depth):
        following = []
        for snap, plan in frontier:
            for name, gravity in D.items():
                if plan and snap[3] == gravity:
                    continue
                world.restore(snap)
                outcome, f = push(world, gravity)
                if outcome == "won":
                    return plan + [[name, f]]
                if outcome != "rest":
                    continue
                key = state_key(world, gravity)
                if key not in seen:
                    seen.add(key)
                    following.append((world.snapshot(), plan + [[name, f + 20]]))
        frontier = following
        if not frontier or len(seen) > max_states:
            break
    return None


def wins(level, plan, rng=None, late=0):
    """Replay a plan, optionally pressing each next key up to `late` steps late."""
    world = World(level)
    for name, steps in plan:
        world.space.gravity = D[name]
        for _ in range(steps + (rng.randrange(late) if rng and late else 0)):
            events = world.step()
            if "won" in events:
                return True
            if "dead" in events:
                return False
    return False


def forgiving(level, plan):
    rng = random.Random(5)
    return all(wins(level, plan, rng, 150) for _ in range(8))


def matters(level, args, plan):
    """The features whose removal makes the same moves fail."""
    used = [n for n in args.features
            if n != "door" and not wins(dict(level, **{FEATURES[n][0]: []}), plan)]
    return used + (["door"] if "door" in args.features else [])


def path_of(level, plan):
    world, points = World(level), []
    for name, steps in plan:
        world.space.gravity = D[name]
        for _ in range(steps + 30):
            events = world.step()
            points.append((world.balls[0].position.x, world.balls[0].position.y))
            if "won" in events or "dead" in events:
                return points, world
    return points, world


def add_gems(level, plan):
    """Put three gems on the paths the balls take, so one run can collect them all.

    Returns True on success. Spacing rules are relaxed step by step for short paths.
    """
    world, trail = World(dict(level, gems=[])), []
    for n, (name, steps) in enumerate(plan):
        if name:
            world.space.gravity = D[name]
        done = False
        for _ in range(steps + (60 if n == len(plan) - 1 else 0)):
            events = world.step()
            trail += [tuple(world.balls[i].position) for i in world.active()]
            if "won" in events or "dead" in events:
                done = True
                break
        if done:
            break
    starts = as_balls(level["start_pos"])
    goals = level.get("goals") or [level["goal_rect"]]
    solid = (level["walls"] + level.get("hazards", []) + level.get("glass", [])
             + [s["door"] for s in level.get("switches", [])])
    ends = [q[e] for q in level.get("portals", []) for e in "ab"]
    for from_start, off_goal, off_wall, apart in ((90, 30, 20, 80), (60, 18, 16, 55),
                                                  (40, 0, 15, 34), (32, -99, 10, 30)):
        spots = [p for p in trail
                 if all(math.dist(p, q) > from_start for q in starts)
                 and (off_goal < 0 or not any(circle_hits(p, g, off_goal) for g in goals))
                 and not any(circle_hits(p, r, off_wall) for r in solid)
                 and all(math.dist(p, q) > 45 for q in ends)]
        gems = []
        for share in (0.15, 0.5, 0.85, 0.32, 0.68, 0.0, 1.0):
            if len(gems) == 3 or not spots:
                break
            middle = int(share * (len(spots) - 1))
            for k in sorted(range(len(spots)), key=lambda k: abs(k - middle))[:max(1, len(spots) // 6)]:
                gem = [int(round(spots[k][0])), int(round(spots[k][1]))]
                if all(math.dist(gem, other) >= apart for other in gems):
                    gems.append(gem)
                    break
        if len(gems) == 3:
            result, end = leveltool.replay(dict(level, gems=gems), plan)
            if result == "won" and all(end.collected):
                level["gems"] = gems
                return True
    return False


def add_darkness(level, plan, points, rng, args):
    goals = level.get("goals") or [level["goal_rect"]]
    lamps = []
    for k in range(1, args.lamps + 1):
        for shift in range(0, 60, 3):
            p = points[(len(points) * k // (args.lamps + 1) + shift) % len(points)]
            p = [round(p[0]), round(p[1])]
            if (all(math.dist(p, q) > 110 for q in lamps)
                    and not any(circle_hits(p, r, 22) for r in level["walls"] + level["hazards"])
                    and all(math.dist(p, (g[0] + 32, g[1] + 32)) > 80 for g in goals)):
                lamps.append(p)
                break
    level.update(lamps=lamps, dark=True, preview=args.preview)


def generate(args, seed):
    """Search for --time seconds (longer if nothing is found) and return (level, plan)."""
    rng, start = random.Random(seed), time.time()
    best, best_score, current, current_length, stale = None, (-1, -1), None, 0, 0
    low, target = args.moves
    while True:
        spent = time.time() - start
        if best and (spent > args.time or (len(best[1]) >= target and spent > 20)):
            return best
        if spent > args.time * 4:
            return best
        if current is not None and stale < 60:
            level = mutate(current, rng)
        else:
            level, current, stale = layout(rng, args), None, 0
        if not valid(level):
            stale += 1
            continue
        plan = shortest(level, max_depth=target + 4)
        if not plan:
            stale += 1
            continue
        length = len(plan)
        if current is None or length >= current_length:
            stale = 0 if current is None or length > current_length else stale + 1
            current, current_length = level, length
        else:
            stale += 1
        if length < low:
            continue
        used = matters(level, args, plan)
        score = (min(len(used), 3), length)
        if (args.features and not used) or score <= best_score:
            continue
        if args.kind == "mirror" and wins({k: v for k, v in level.items() if k != "mirrored"}, plan):
            continue                    # the mirroring must change the outcome
        if not forgiving(level, plan):
            continue
        level = copy.deepcopy(level)
        points = path_of(level, plan)[0]
        if args.kind == "dark":
            add_darkness(level, plan, points, rng, args)
        best, best_score = (level, plan), score


def finished_level(level, plan, args, number):
    """Tidy up, and pad the plan if the exact replay needs a few more steps."""
    extra = {k: v for k, v in level.items() if v != [] or k in ("walls", "hazards")}
    words = ", ".join(FEATURES[n][1] for n in args.features)
    out = dict(level_id=0, name=f"{args.name} {number}", difficulty=args.kind_label, lives=5,
               **extra, par=len(plan) + 2)
    if words:
        out["hint"] = f"In this room: {words}."
    for pad in (0, 10, 20, 40):
        padded = [[d, s + pad] for d, s in plan]
        if leveltool.replay(out, padded)[0] == "won":
            add_gems(out, padded)
            return out, padded
    return out, None


def append(level, plan):
    levels = leveltool.read(leveltool.LEVELS)
    solutions = leveltool.read(leveltool.SOLUTIONS, {})
    level["level_id"] = max(x["level_id"] for x in levels) + 1
    levels.append(level)
    solutions[str(level["level_id"])] = plan
    if level.get("gems"):
        solutions["g" + str(level["level_id"])] = plan
    leveltool.write_levels(levels)
    with open(leveltool.SOLUTIONS, "w") as f:
        json.dump(solutions, f, separators=(",", ":"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--kind", choices=["plain", "mirror", "dark"], default="plain")
    ap.add_argument("--with", dest="features", nargs="*", default=[], choices=sorted(FEATURES))
    ap.add_argument("--count", type=int, default=1)
    ap.add_argument("--moves", type=int, nargs=2, default=[4, 8], metavar=("MIN", "TARGET"))
    ap.add_argument("--balls", type=int, choices=[1, 2, 3], help="default 2 for mirror, else 1")
    ap.add_argument("--together", action="store_true", help="balls must arrive at the same moment")
    ap.add_argument("--lamps", type=int, default=2, help="dark levels only")
    ap.add_argument("--preview", type=int, default=4, help="dark levels only, seconds")
    ap.add_argument("--time", type=int, default=90, help="seconds to search per level")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--name", default="New room")
    ap.add_argument("--difficulty", help="card colour; default follows --kind, or physics")
    ap.add_argument("--out", default="generated")
    ap.add_argument("--add", action="store_true", help="also append to levels.json")
    args = ap.parse_args(argv)
    args.balls = args.balls or (2 if args.kind == "mirror" else 1)
    if args.kind == "mirror" and args.balls < 2:
        ap.error("a mirror level needs two or three balls")
    args.kind_label = args.difficulty or ("physics" if args.kind == "plain" else args.kind)
    os.makedirs(args.out, exist_ok=True)
    for number in range(1, args.count + 1):
        found = generate(args, args.seed * 1000 + number)
        if not found:
            print(f"{number}: nothing found; try another --seed, more --time or fewer --moves")
            continue
        level, plan = finished_level(*found, args, number)
        if plan is None:
            print(f"{number}: the solution did not replay; try another --seed")
            continue
        path = os.path.join(args.out, f"{args.kind}_{args.seed}_{number}.json")
        with open(path, "w") as f:
            json.dump(level, f)
        print(f"{number}: {len(plan)} moves, {len(level.get('gems', []))} gems -> {path}")
        print("   solution:", " ".join(d for d, _ in plan))
        if args.add:
            append(level, plan)
            print(f"   added as level_id {level['level_id']}. Now fix PAGES, then run "
                  "leveltool.py help and check.")


if __name__ == "__main__":
    main()
