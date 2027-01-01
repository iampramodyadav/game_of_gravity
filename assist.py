"""Help for stuck players: hints, watching the solution, and checkpoints.

routes.json.gz holds one recorded solution for every built-in level. It stores
where everything was, frame by frame, so it plays back the same on any device.
Your own levels get the same help from your winning runs, kept in
my_routes.json.gz, and from the flags you place in the editor.
"""
import gzip
import json
import math

import pygame

from world import BALL_RADIUS, World, as_balls

DIRS = {"U": ("up", -math.pi / 2), "D": ("down", math.pi / 2),
        "L": ("left", math.pi), "R": ("right", 0.0)}
CODES = [None, "U", "D", "L", "R"]
FLAG_REACH = 30       # how close a ball must come to take a checkpoint
MAX_RECORDING = 9000  # frames; longer runs are not kept for Hint and Watch
NAMES = ("right", "down-right", "down", "down-left", "left", "up-left", "up", "up-right")
MINT, MUTED, TEXT, INK, AMBER = ((90, 240, 190), (150, 155, 200), (244, 245, 255),
                                 (20, 21, 45), (255, 196, 80))


def move_angle(move):
    return move["angle"] if "angle" in move else DIRS[move["dir"]][1]


def draw_flag(surface, pos, color):
    x, y = pos
    pygame.draw.line(surface, color, (x, y + 14), (x, y - 16), 3)
    pygame.draw.polygon(surface, color, [(x + 1, y - 16), (x + 17, y - 10), (x + 1, y - 4)])
    pygame.draw.ellipse(surface, color, (x - 9, y + 11, 18, 6), 2)


def read_routes(path):
    try:
        with gzip.open(path, "rt") as f:
            return json.load(f)
    except (OSError, ValueError, EOFError):
        return {}


class Assist:
    """Mixed into the game. Uses its world, buttons and drawing helpers."""

    def assist_init(self, path, my_path):
        self.routes = read_routes(path)
        self.my_routes_path = my_path
        self.my_routes = read_routes(my_path)
        self.record_reset()
        self.assist_reset()

    def assist_reset(self):
        """A level was chosen or restarted."""
        level = getattr(self, "level", None)
        if level is None or level.get("level_id") != getattr(self, "hint_level", None):
            self.hints = 0
            self.hint_level = level.get("level_id") if level else None
        self.watch = None
        self.watch_armed = 0
        self.checkpoint = None
        self.flags_taken = set()
        self.flag_wait = 0

    # --- Recording runs on your own levels -------------------------------------
    def record_reset(self):
        """A run is starting from the beginning."""
        self.recording = {"frames": [], "moves": [], "changes": 0, "whole": True}

    def record_step(self, events):
        record = self.recording
        if self.level_index >= 0 or not record["whole"]:
            return
        angle = self.gravity_angle
        if self.changes != record["changes"]:
            record["changes"] = self.changes
            record["moves"].append({"angle": angle, "balls": [
                [round(b.position.x), round(b.position.y)] for b in self.balls]})
        elif record["moves"]:
            record["moves"][-1]["angle"] = angle       # still dragging
        if self.run_frames % 2 and "won" not in events:
            return
        if len(record["frames"]) * 2 > MAX_RECORDING:
            record["whole"] = False
            return
        world = self.world
        mask = lambda flags: sum(1 << n for n, on in enumerate(flags) if on)
        record["frames"].append([
            [None if angle is None else round(math.degrees(angle), 1), self.changes],
            [round(v) for b in world.balls for v in b.position],
            mask(world.docked), mask(world.open), mask(world.broken), mask(world.collected),
            [round(v) for b, _, _ in world.crates
             for v in (b.position.x, b.position.y, math.degrees(b.angle))],
            [round(math.degrees(b.angle)) for b, _, _ in world.bars],
            [round(v) for b, _, _ in world.pendulums for v in b.position]])

    def keep_recording(self):
        """You won your own level: that run becomes its Hint and Watch."""
        record = self.recording
        if not record["whole"]:
            return
        key, layout = str(self.level["level_id"]), self.layout_id(self.level)
        old = self.my_routes.get(key)
        if old and old["layout"] == layout and old["changes"] < self.changes:
            return                                  # the shorter solution stays
        self.my_routes[key] = {"layout": layout, "changes": self.changes, "angles": True,
                               "moves": record["moves"], "frames": record["frames"]}
        self.write_my_routes()

    def forget_recording(self, level_id):
        if self.my_routes.pop(str(level_id), None):
            self.write_my_routes()

    def write_my_routes(self):
        try:
            with gzip.open(self.my_routes_path, "wt") as f:
                json.dump(self.my_routes, f, separators=(",", ":"))
        except OSError:
            self.toast("Couldn't save the solution")

    def route(self):
        """The recorded solution for this level, if it still matches the level."""
        routes = self.routes if self.level_index >= 0 else self.my_routes
        route = routes.get(str(self.level["level_id"]))
        if route and route["layout"] == self.layout_id(self.level):
            return route
        return None

    # --- Hints -----------------------------------------------------------------
    def show_hint(self):
        route = self.route()
        if not route or self.watch:
            return
        moves = route["moves"]
        if not moves:
            self.toast("No gravity changes needed: press Space")
            return
        self.hints = min(len(moves), self.hints + 1)
        angle = move_angle(moves[self.hints - 1])
        word = NAMES[round(angle / (math.pi / 4)) % 8]
        spots = moves[self.hints - 1]["balls"]
        at_start = all(math.dist(spot, start) < 3
                       for spot, start in zip(spots, as_balls(self.level["start_pos"])))
        where = "at the start" if at_start else f"at marker {self.hints}"
        self.toast(f"Move {self.hints} of {len(moves)}: {word} {where}")

    def draw_hints(self, surface):
        route = self.route()
        if not route or not self.hints or self.watch:
            return
        placed = []
        for number, move in enumerate(route["moves"][:self.hints], 1):
            newest = number == self.hints
            layer = pygame.Surface((800, 600), pygame.SRCALPHA)
            alpha = 255 if newest else 120
            angle = move_angle(move)
            dx, dy = math.cos(angle), math.sin(angle)
            for i, (x, y) in enumerate(move["balls"]):
                pygame.draw.circle(layer, (*self.ball_colors[i], alpha), (x, y), BALL_RADIUS + 3, 2)
            x, y = move["balls"][0]
            tip = (x + dx * 40, y + dy * 40)
            pygame.draw.line(layer, (*AMBER, alpha), (x + dx * 16, y + dy * 16), tip, 5)
            pygame.draw.polygon(layer, (*AMBER, alpha), [
                (tip[0] + dx * 10, tip[1] + dy * 10),
                (tip[0] - dy * 8, tip[1] + dx * 8), (tip[0] + dy * 8, tip[1] - dx * 8)])
            # Numbers step sideways so moves made from one spot stay readable.
            while any(math.dist((x, y), p) < 20 for p in placed):
                x += 22 if x < 700 else -22
            placed.append((x, y))
            pygame.draw.circle(layer, (*INK, alpha), (x, y), 12)
            pygame.draw.circle(layer, (*AMBER, alpha), (x, y), 12, 2)
            surface.blit(layer, (0, 0))
            self.text(str(number), 13, TEXT if newest else MUTED, "Bold", surface=surface,
                      center=(x, y))

    # --- Watching the solution -------------------------------------------------
    def ask_watch(self):
        """Watching restarts the level, so ask twice if moves would be lost."""
        if not self.route():
            return
        if self.changes and not self.watch_armed:
            self.watch_armed = 150
            self.toast("Tap Watch again to restart")
            return
        self.start_watch()

    def start_watch(self):
        route = self.route()
        self.restart()
        self.watch = {"route": route, "tick": 0, "code": None if route.get("angles") else 0}
        self.ready = False

    def watch_tick(self):
        watch = self.watch
        frames = watch["route"]["frames"]
        watch["tick"] += 1
        step = watch["tick"] // 2
        if step >= len(frames):
            if step >= len(frames) + 45:
                self.restart()
                self.toast("Your turn")
            return
        (code, balls, docked, opened, broken, collected, crates, bars, bobs) = frames[step]
        world = self.world
        if code != watch["code"]:
            previous, watch["code"] = watch["code"], code
            if watch["route"].get("angles"):      # your own run: [degrees, changes]
                degrees, count = code
                angle = None if degrees is None else math.radians(degrees)
                new_move = count != (previous[1] if previous else 0)
                self.changes = count
            else:
                angle, new_move = DIRS[CODES[code]][1], True
                self.changes += 1
            if angle is not None:
                self.gravity_angle = angle
                gx, gy = math.cos(angle) * 900, math.sin(angle) * 900
                self.space.gravity = (round(gx, 6), round(gy, 6))
                if new_move:
                    self.sounds.gravity(angle)
        world.ticks = watch["tick"]
        for i, body in enumerate(self.balls):
            body.position = balls[2 * i], balls[2 * i + 1]
            world.docked[i] = bool(docked >> i & 1)
            self.trails[i].append(tuple(body.position))
            del self.trails[i][:-18]
        for n in range(len(world.open)):
            world.set_open(n, bool(opened >> n & 1))
        for n in range(len(world.glass)):
            world.set_broken(n, bool(broken >> n & 1))
        self.shards()
        world.collected = [bool(collected >> n & 1) for n in range(len(world.gems))]
        for n, (body, _, _) in enumerate(world.crates):
            body.position = crates[3 * n], crates[3 * n + 1]
            body.angle = math.radians(crates[3 * n + 2])
        for n, (body, _, _) in enumerate(world.bars):
            body.angle = math.radians(bars[n])
        for n, (body, _, _) in enumerate(world.pendulums):
            body.position = bobs[2 * n], bobs[2 * n + 1]
        for body, _, mover in world.movers:
            body.position = world.mover_centre(mover, world.ticks)

    # --- Checkpoints -----------------------------------------------------------
    def flags(self):
        if self.level_index < 0:
            return [{"pos": pos} for pos in self.level.get("flags", [])]
        route = self.route()
        return route["flags"] if route else []

    def survivable(self, state):
        """From a standstill here, is there a direction that isn't quick death?"""
        for pull in ((0, 900), (0, -900), (900, 0), (-900, 0)):
            world = World(self.level)
            world.restore(state)
            world.space.gravity = pull
            if not any("dead" in world.step() for _ in range(60)):
                return True
        return False

    def check_flags(self):
        """Take a flag when a ball reaches it with the same progress made.

        Each flag stores a moment that is known to be winnable from a standstill,
        and that moment is what a lost life returns to.
        """
        self.flag_wait = max(0, self.flag_wait - 1)
        for n, flag in enumerate(self.flags()):
            if n in self.flags_taken:
                continue
            near = any(math.dist(self.balls[i].position, flag["pos"]) < FLAG_REACH
                       for i in self.world.active())
            # Doors, glass and balls already home by here must be done too.
            done = (all(self.world.open[k] for k in flag.get("open", ()))
                    and all(self.world.broken[k] for k in flag.get("broken", ()))
                    and all(self.world.docked[k] for k in flag.get("docked", ())))
            if near and done:
                state = flag.get("state")
                if state is None:       # your own flag: return to this very moment
                    if self.flag_wait:
                        continue
                    state = self.still(self.world.snapshot())
                    if not self.survivable(state):
                        self.flag_wait = 20
                        continue
                    self.flags_taken.add(n)
                else:
                    self.flags_taken.update(range(n + 1))
                self.checkpoint = {"world": state, "changes": self.changes,
                                   "collected": list(self.world.collected),
                                   "run": len(self.run), "frames": self.run_frames}
                self.sounds.play("checkpoint")
                self.toast("Checkpoint")

    @staticmethod
    def still(snap):
        """The same moment with nothing moving."""
        balls, *middle, loose = snap
        return (tuple((pos, (0, 0), 0) for pos, _, _ in balls), *middle,
                tuple((pos, (0, 0), angle, 0) for pos, _, angle, _ in loose))

    def return_to_checkpoint(self):
        saved = self.checkpoint
        run = self.run[:saved["run"]]
        self.spawn()
        self.world.restore(saved["world"])
        self.world.collected = list(saved["collected"])       # keep your own gems
        self.changes = saved["changes"]
        gx, gy = self.space.gravity
        self.gravity_angle = self.gesture_from = math.atan2(gy, gx) if gx or gy else None
        self.run, self.run_frames = run, saved["frames"]
        self.recording["whole"] = False      # the run now has a jump in it
        self.shattered = {n for n, gone in enumerate(self.world.broken) if gone}

    def draw_flags(self, surface):
        if self.watch:
            return
        for n, flag in enumerate(self.flags()):
            draw_flag(surface, flag["pos"], MINT if n in self.flags_taken else MUTED)
