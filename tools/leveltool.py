#!/usr/bin/env python3
"""Check, solve and add levels without opening the game window.

Run from the game folder:

    python3 tools/leveltool.py check                   every built-in level
    python3 tools/leveltool.py check mylevel.json      one level in its own file
    python3 tools/leveltool.py solve mylevel.json      search for a solution
    python3 tools/leveltool.py add mylevel.json        solve, then append to levels.json
    python3 tools/leveltool.py add my_levels.json --slot 2     a level made in the editor
    python3 tools/leveltool.py help                    rebuild Hint, Watch and checkpoints

A "plan" is a solution written as [direction, steps] pairs, for example
[["R", 72], ["U", 40]]: push right for 72 physics steps, then up for 40.
The direction is U, D, L, R, or null to leave gravity as it is.
"""
import argparse
import gzip
import json
import math
import os
import random
import sys
import time
from collections import deque

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from world import BALL_RADIUS, FPS, PORTAL_RADIUS, World, as_balls, circle_hits, inside  # noqa: E402

LEVELS = os.path.join(ROOT, "levels.json")
SOLUTIONS = os.path.join(ROOT, "tools", "solutions.json")
ROUTES = os.path.join(ROOT, "routes.json.gz")
PULL = {"U": (0, -900), "D": (0, 900), "L": (-900, 0), "R": (900, 0)}

REQUIRED = ("level_id", "name", "difficulty", "lives", "start_pos", "gravity_start",
            "damping_start", "goal_rect", "walls")
LISTS = ("walls", "hazards", "zones", "water", "glass", "switches", "fans", "pads", "portals",
         "gems", "crates", "movers", "saws", "magnets", "bars", "pendulums", "weights", "mirrored", "lamps")
DIFFICULTIES = ("easy", "medium", "hard", "insane", "team", "expert", "physics", "master", "mirror", "dark", "custom")
OPTIONAL = ("goals", "together", "par", "hint", "flags", "cleared", "dark", "preview")


def read(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        if default is None:
            raise SystemExit(f"File not found: {path}")
        return default
    except ValueError as error:
        raise SystemExit(f"{path} is not valid JSON: {error}")


def write_levels(levels):
    with open(LEVELS, "w") as f:
        json.dump(levels, f, separators=(",", ":"))


# --- Static checks -------------------------------------------------------------
def is_point(v):
    return (isinstance(v, list) and len(v) == 2
            and all(isinstance(n, (int, float)) for n in v))


def is_rect(v):
    return (isinstance(v, list) and len(v) == 4
            and all(isinstance(n, (int, float)) for n in v) and v[2] > 0 and v[3] > 0)


def problems(level):
    """Format mistakes and layouts that can't be played. Empty list means fine."""
    out = [f"missing key '{k}'" for k in REQUIRED if k not in level]
    if out:
        return out
    out += [f"unknown key '{k}' (the game ignores it; check the spelling)"
            for k in level if k not in REQUIRED + LISTS + OPTIONAL]
    if level["difficulty"] not in DIFFICULTIES:
        out.append(f"difficulty must be one of {', '.join(DIFFICULTIES)}")
    start = level["start_pos"]
    if not start:
        return out + ["start_pos is empty"]
    balls = as_balls(start)
    if not 1 <= len(balls) <= 3 or not all(is_point(p) for p in balls):
        return out + ["start_pos must be [x, y] or a list of 1 to 3 of them"]
    goals = level.get("goals") or [level["goal_rect"]] * len(balls)
    if len(goals) != len(balls):
        return out + ["'goals' needs exactly one rect per ball"]
    rect_lists = [("goal", goals), ("goal_rect", [level["goal_rect"]])]
    rect_lists += [(k, level.get(k, [])) for k in ("walls", "hazards", "zones", "water", "glass")]
    for key in ("fans", "pads", "movers"):
        rect_lists.append((key, [item.get("rect") for item in level.get(key, [])]))
    for key in ("plate", "door"):
        rect_lists.append((key, [s.get(key) for s in level.get("switches", [])]))
    for name, rects in rect_lists:
        out += [f"{name}: {r} is not [x, y, width, height]" for r in rects if not is_rect(r)]
    for kind in level.get("weights", []):
        if kind not in ("normal", "heavy", "light"):
            out.append(f"weight '{kind}' must be normal, heavy or light")
    if out:
        return out
    solid = level["walls"] + [s["door"] for s in level.get("switches", [])]
    solid += level.get("glass", [])
    for i, (pos, goal) in enumerate(zip(balls, goals), 1):
        if not (25 <= pos[0] <= 775 and 25 <= pos[1] <= 575):
            out.append(f"ball {i} is outside the field (x 25-775, y 25-575)")
        if any(circle_hits(pos, r) for r in solid):
            out.append(f"ball {i} starts inside a wall, door or glass")
        if any(circle_hits(pos, r) for r in level.get("hazards", [])):
            out.append(f"ball {i} starts on a hazard")
        if inside(pos, goal):
            out.append(f"ball {i} starts inside its goal")
    for i, a in enumerate(balls):
        if any(math.dist(a, b) < 2 * BALL_RADIUS for b in balls[i + 1:]):
            out.append("two balls overlap")
    if not out:
        try:
            World(level).step()
        except Exception as error:          # a malformed element
            out.append(f"the physics world could not be built: {error!r}")
    return out


# --- Replaying a solution ------------------------------------------------------
def replay(level, plan, extra=60):
    """Play a plan. Returns ("won" | "dead" | "unfinished", World)."""
    world = World(level)
    for n, (direction, steps) in enumerate(plan):
        if direction:
            world.space.gravity = PULL[direction]
        for _ in range(steps + (extra if n == len(plan) - 1 else 0)):
            events = world.step()
            if "dead" in events:
                return "dead", world
            if "won" in events:
                return "won", world
    return "unfinished", world


def changes(level, plan):
    """Gravity changes the game would count for this plan."""
    current, count = tuple(level["gravity_start"]), 0
    for direction, _ in plan:
        if direction and PULL[direction] != current:
            current, count = PULL[direction], count + 1
    return count


def steadiness(level, plan, jitter=4, tries=40):
    """Share of attempts that still win when every key press is a few steps early or late."""
    rng, times, total, wins = random.Random(1), [], 0, 0
    for _, steps in plan:
        times.append(total)
        total += steps
    for _ in range(tries):
        moved = [0] + [t + rng.randint(-jitter, jitter) for t in times[1:]]
        ends = moved[1:] + [moved[-1] + plan[-1][1]]
        shaky = [[d, max(1, end - begin)] for (d, _), begin, end in zip(plan, moved, ends)]
        wins += replay(level, shaky)[0] == "won"
    return wins / tries


# --- Searching for a solution --------------------------------------------------
def distance_field(level, goal, cell=4):
    """Walking distance to the goal from each point, going round walls and hazards."""
    wide, high = 800 // cell, 600 // cell
    edge = BALL_RADIUS + 10
    free = bytearray(wide * high)
    for j in range(high):
        for i in range(wide):
            x, y = i * cell, j * cell
            if (edge <= x <= 800 - edge and edge <= y <= 600 - edge
                    and not any(circle_hits((x, y), r) for r in level["walls"])
                    and not any(circle_hits((x, y), r) for r in level.get("hazards", []))):
                free[j * wide + i] = 1
    far = [4000.0] * (wide * high)
    queue = deque()
    for j in range(high):
        for i in range(wide):
            if free[j * wide + i] and inside((i * cell, j * cell), goal):
                far[j * wide + i] = 0
                queue.append((i, j))
    while queue:
        i, j = queue.popleft()
        near = [(i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)]
        for portal in level.get("portals", []):
            for here, there in (("a", "b"), ("b", "a")):
                if math.dist((i * cell, j * cell), portal[here]) < PORTAL_RADIUS:
                    near.append((int(portal[there][0]) // cell, int(portal[there][1]) // cell))
        for x, y in near:
            if (0 <= x < wide and 0 <= y < high and free[y * wide + x]
                    and far[y * wide + x] > far[j * wide + i] + cell):
                far[y * wide + x] = far[j * wide + i] + cell
                queue.append((x, y))
    return far, wide, high


def closeness(fields, world):
    total = 0
    for i in world.active():
        far, wide, high = fields[i]
        x, y = world.balls[i].position
        best = 4000
        for di in (0, 1, -1, 2, -2):
            for dj in (0, 1, -1, 2, -2):
                p, q = int(x) // 4 + di, int(y) // 4 + dj
                if 0 <= p < wide and 0 <= q < high:
                    best = min(best, far[q * wide + p])
        total += best
    return total


def situation(world, size, speeds):
    """A coarse description of the world, so near-identical ones are explored once."""
    key = [world.space.gravity, tuple(world.docked), tuple(world.open), tuple(world.broken)]
    for i in world.active():
        x, y = world.balls[i].position
        key.append((int(x // size), int(y // size)))
        if speeds:
            vx, vy = world.balls[i].velocity
            key.append((int(vx // 150), int(vy // 150)))
    for body in world.loose:
        key.append((int(body.position.x // 25), int(body.position.y // 25), int(body.angle * 8)))
    if world.movers or world.saws:
        key.append((world.ticks // 24) % 10)
    return tuple(key)


def settled(world):
    if world.movers or world.saws:
        return False                # waiting can still change something
    return (all(abs(world.balls[i].velocity) < 5 for i in world.active())
            and all(abs(b.velocity) < 5 and abs(b.angular_velocity) < 0.2 for b in world.loose))


def solve(level, seconds=60, width=200, max_moves=20, hold=200, seed=0):
    """Beam search over "which way, and for how long". Returns a plan or None.

    None does not prove a level impossible: give it more time or width, or try
    another seed.
    """
    rng = random.Random(seed)
    goals = level.get("goals") or [level["goal_rect"]] * len(as_balls(level["start_pos"]))
    fields = [distance_field(level, goal) for goal in goals]
    world = World(level)
    started = time.time()
    frontier, seen, wins = [(world.snapshot(), [])], set(), []
    while frontier and time.time() - started < seconds:
        children = {}
        for snap, plan in frontier:
            if len(plan) >= max_moves:
                continue
            choices = list(PULL.items())
            if not plan:
                choices = [(None, tuple(level["gravity_start"]))] + choices
            for name, pull in choices:
                if plan and pull == snap[3]:
                    continue
                world.restore(snap)
                world.space.gravity = pull
                quiet = 0
                for step in range(1, hold + 1):
                    events = world.step()
                    if "dead" in events:
                        break
                    if "won" in events:
                        found = plan + [[name, step]]
                        if replay(level, found)[0] == "won":   # confirm from a clean start
                            wins.append(found)
                        break
                    if step % 4 == 0 or "dock" in events or "switch" in events:
                        fine = situation(world, 16, True)
                        if fine not in seen:
                            seen.add(fine)
                            cell = situation(world, 40, False)
                            score = (closeness(fields, world) - 600 * sum(world.docked)
                                     - 300 * sum(world.open) - 300 * sum(world.broken)
                                     + step * 0.2 + rng.random())
                            if cell not in children or score < children[cell][0]:
                                children[cell] = (score, len(seen), world.snapshot(),
                                                  plan + [[name, step]])
                    if settled(world):
                        quiet += 1
                        if quiet > 12:
                            break
            if time.time() - started > seconds:
                break
        if wins:
            sample = rng.sample(wins, min(8, len(wins)))
            return max(sample, key=lambda p: (steadiness(level, p, tries=16), -len(p)))
        ranked = sorted(children.values())
        keep, rest = ranked[:width // 2], ranked[width // 2:]
        keep += rng.sample(rest, min(len(rest), width // 2))
        frontier = [(snap, plan) for _, _, snap, plan in keep]
    return None


# --- Hint, Watch and checkpoints -----------------------------------------------
def record(level, plan):
    """Frame-by-frame recording of a plan, in the format assist.py plays."""
    world, frames, moves, steps_done, code, last = World(level), [], [], 0, 0, None
    mask = lambda flags: sum(1 << n for n, on in enumerate(flags) if on)
    for k, (direction, steps) in enumerate(plan):
        if direction:
            if direction != last:
                last = direction
                moves.append({"at": steps_done, "dir": direction, "balls": [
                    [round(b.position.x), round(b.position.y)] for b in world.balls]})
            world.space.gravity = PULL[direction]
            code = [None, "U", "D", "L", "R"].index(direction)
        for _ in range(steps + (60 if k == len(plan) - 1 else 0)):
            events = world.step()
            steps_done += 1
            if steps_done % 2 == 0 or "won" in events:
                frames.append([
                    code, [round(v) for b in world.balls for v in b.position],
                    mask(world.docked), mask(world.open), mask(world.broken), mask(world.collected),
                    [round(v) for b, _, _ in world.crates
                     for v in (b.position.x, b.position.y, math.degrees(b.angle))],
                    [round(math.degrees(b.angle)) for b, _, _ in world.bars],
                    [round(v) for b, _, _ in world.pendulums for v in b.position]])
            if "dead" in events:
                raise ValueError("the plan dies")
            if "won" in events:
                return frames, moves
    raise ValueError("the plan does not finish")


def still(snap):
    balls, *middle, loose = snap
    return (tuple((pos, (0, 0), 0) for pos, _, _ in balls), *middle,
            tuple((pos, (0, 0), angle, 0) for pos, _, angle, _ in loose))


def finishes(level, snap, rest):
    world = World(level)
    world.restore(snap)
    for n, (direction, steps) in enumerate(rest):
        if direction:
            world.space.gravity = PULL[direction]
        for _ in range(steps + (60 if n == len(rest) - 1 else 0)):
            events = world.step()
            if "dead" in events:
                return False
            if "won" in events:
                return True
    return False


def checkpoints(level, plan, move_count, wide=False):
    """Flags for long levels: moments that are still winnable from a standstill."""
    if move_count < 7:
        return []
    wanted = [0.5] if move_count < 10 or wide else [0.33, 0.66] if move_count < 16 else [0.25, 0.5, 0.75]
    world, moves, last, moments = World(level), 0, None, []
    for k, (direction, steps) in enumerate(plan):
        fresh = bool(direction) and direction != last
        if direction:
            world.space.gravity = PULL[direction]
            moves += fresh
            last = direction
        for f in range(steps):
            if f % 4 == 0:
                moments.append((moves, fresh and f == 0, world.snapshot(), steps - f, k))
            if "won" in world.step():
                break
    flags, goal, taken = [], level["goal_rect"], 0
    for share in wanted:
        target = share * move_count
        near = [m for m in moments
                if (wide and 1 <= m[0] <= move_count)
                or (taken + 1 < m[0] <= move_count - 1
                    and abs(m[0] - target) <= max(1.5, move_count * 0.22))]
        near.sort(key=lambda m: (not m[1], abs(m[0] - target)))
        found, budget = False, 20000 if wide else 600
        for move, _, snap, left, k in near:
            balls, docked = snap[0], snap[1]
            live = [i for i, done in enumerate(docked) if not done]
            pos = balls[live[0]][0]
            if (any(math.dist(pos, p) < 90 for p in as_balls(level["start_pos"]))
                    or any(math.dist(pos, f["pos"]) < 90 for f in flags)
                    or (goal[0] - 40 < pos[0] < goal[0] + goal[2] + 40
                        and goal[1] - 40 < pos[1] < goal[1] + goal[3] + 40)):
                continue
            frozen = still(snap)
            for delta in range(-30, 61, 2) if wide else (0, -6, 6, -12, 12, -20, 20, 30):
                if left + delta < 1:
                    continue
                budget -= 1
                first = plan[k][0] or next((d for d, _ in reversed(plan[:k]) if d), None)
                if finishes(level, frozen, [[first, left + delta]] + plan[k + 1:]):
                    flags.append({"pos": [round(pos[0]), round(pos[1])],
                                  "open": [n for n, v in enumerate(snap[2]) if v],
                                  "broken": [n for n, v in enumerate(snap[7]) if v],
                                  "docked": [n for n, v in enumerate(docked) if v],
                                  "state": frozen})
                    found, taken = True, move
                    break
            if found or budget <= 0:
                break
    if not flags and not wide:
        return checkpoints(level, plan, move_count, True)
    return flags


def layout_id(level):
    from main import PhysicsGame              # the game's own fingerprint
    return PhysicsGame.layout_id(level)


# --- Commands ------------------------------------------------------------------
def check_one(level, plan):
    """A list of complaints about one level and its solution."""
    out = problems(level)
    if out or plan is None:
        return out + ([] if plan else ["no stored solution"])
    result, _ = replay(level, plan)
    if result != "won":
        out.append(f"stored solution ends '{result}'")
    elif level.get("par") is not None and changes(level, plan) > level["par"]:
        out.append(f"solution needs {changes(level, plan)} changes but par is {level['par']}")
    return out


def recorded():
    """Level ids proven by a win recorded in developer mode, with the layout still matching."""
    try:
        with gzip.open(ROUTES, "rt") as f:
            routes = json.load(f)
    except (OSError, ValueError):
        return {}
    return {key: route for key, route in routes.items() if route.get("angles")}


def proven_by_recording(level, routes):
    route = routes.get(str(level.get("level_id")))
    return bool(route and route["layout"] == layout_id(level))


def cmd_check(args):
    if args.file:
        level = pick(args)
        found = problems(level)
        print("\n".join(found) if found else "Format and start positions are fine.")
        if not found:
            print("To prove it can be cleared, run: solve")
        return 1 if found else 0
    levels, plans = read(LEVELS), read(SOLUTIONS, {})
    bad, edited, routes = 0, 0, recorded()
    ids = [level.get("level_id") for level in levels]
    for n in sorted({i for i in ids if ids.count(i) > 1}):
        print(f"level_id {n} is used more than once")
        bad += 1
    for index, level in enumerate(levels):
        key = str(level.get("level_id"))
        found = check_one(level, plans.get(key))
        if found and not problems(level) and proven_by_recording(level, routes):
            edited += 1                       # edited in the game and won there
            continue
        gem_plan = plans.get("g" + key)
        if not found and level.get("gems"):
            result, world = replay(level, gem_plan) if gem_plan else ("none", None)
            if result != "won" or not all(world.collected):
                found.append("no working solution that collects every gem")
        if found:
            bad += 1
            print(f"#{index} '{level.get('name')}': " + "; ".join(found))
    if edited:
        print(f"{edited} edited levels are proven by a win recorded in developer mode")
    print(f"{len(levels)} levels checked, {bad} with problems")
    return 1 if bad else 0


def pick(args):
    """The level in a file: a single level, or one slot of the editor's my_levels.json."""
    data = read(args.file)
    if "slots" in data:
        slot = str(args.slot or min(data["slots"], key=int))
        if slot not in data["slots"]:
            raise SystemExit(f"No slot {slot}. Slots here: {', '.join(data['slots'])}")
        return data["slots"][slot]
    return data


def search(level, args):
    found = problems(level)
    if found:
        raise SystemExit("\n".join(found))
    print(f"Searching for up to {args.time} seconds...")
    plan = solve(level, args.time, args.width, seed=args.seed)
    if plan is None:
        raise SystemExit("No solution found. Try --time 300, --width 400 or another --seed.")
    print("Solution:", json.dumps(plan))
    print(f"Gravity changes: {changes(level, plan)}. "
          f"Still wins with sloppy timing: {steadiness(level, plan):.0%}")
    return plan


def cmd_solve(args):
    search(pick(args), args)
    return 0


def cmd_add(args):
    level = dict(pick(args))
    levels, plans = read(LEVELS), read(SOLUTIONS, {})
    plan = search(level, args)
    taken = {entry["level_id"] for entry in levels}
    level["level_id"] = max(taken) + 1
    level["name"] = args.name or level.get("name", f"Level {level['level_id']}")
    if level.get("difficulty") == "custom":
        level["difficulty"] = "expert"
    level["par"] = changes(level, plan) + 1
    for key in ("cleared", "flags"):          # editor-only settings
        level.pop(key, None)
    levels.append(level)
    plans[str(level["level_id"])] = plan
    write_levels(levels)
    with open(SOLUTIONS, "w") as f:
        json.dump(plans, f, separators=(",", ":"))
    print(f"Added '{level['name']}' as level_id {level['level_id']} at position {len(levels) - 1}.")
    if level.get("gems"):
        print("It has gems: add a gem solution under key 'g<level_id>' (see the guide).")
    print("Now check PAGES in main.py covers that position, then run: help")
    return 0


def cmd_help(args):
    levels, plans = read(LEVELS), read(SOLUTIONS)
    routes, flagged, long = {}, 0, 0
    kept = recorded()
    for level in levels:
        key = str(level["level_id"])
        if proven_by_recording(level, kept) and (key not in plans
                                                 or replay(level, plans[key])[0] != "won"):
            routes[key] = kept[key]           # keep the win recorded in developer mode
            continue
        if key not in plans:
            print(f"'{level['name']}' has no solution, so no help")
            continue
        try:
            frames, moves = record(level, plans[key])
        except ValueError as error:
            print(f"'{level['name']}': {error}, so no help")
            continue
        flags = checkpoints(level, plans[key], len(moves))
        long += len(moves) >= 7
        flagged += bool(flags)
        routes[key] = {"layout": layout_id(level), "moves": moves, "flags": flags, "frames": frames}
    with gzip.open(ROUTES, "wt") as f:
        json.dump(routes, f, separators=(",", ":"))
    print(f"Wrote help for {len(routes)} levels; {flagged} of {long} long levels have checkpoints.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("check", "solve", "add", "help"))
    parser.add_argument("file", nargs="?")
    parser.add_argument("--slot", type=int, help="slot number inside my_levels.json")
    parser.add_argument("--name", help="name for an added level")
    parser.add_argument("--time", type=float, default=60, help="search time limit, seconds")
    parser.add_argument("--width", type=int, default=200, help="search width")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)
    if args.command in ("solve", "add") and not args.file:
        parser.error(f"{args.command} needs a level file")
    return {"check": cmd_check, "solve": cmd_solve, "add": cmd_add, "help": cmd_help}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
