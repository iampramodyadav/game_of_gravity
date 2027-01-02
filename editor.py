"""Level editor: draw any kind of level, then play it from the "My levels" tab."""
import copy
import json
import math

import pygame

from assist import draw_flag
from world import (BAR_WIDTH, BALL_RADIUS, BOB_RADIUS, PORTAL_RADIUS, SAW_RADIUS, as_balls,
                   bar_corners, bob_start, circle_hits, inside)

CARDS = 8                  # level cards per page on the "My levels" tab
MAX_BALLS = 3
MAX_PLATES = 4
PULLS = [("none", [0, 0]), ("down", [0, 900]), ("right", [900, 0]),
         ("up", [0, -900]), ("left", [-900, 0])]
TOOLS = ["Wall", "Hazard", "Ball", "Goal", "Door", "Zone", "Fan", "Pad", "Portal", "Gem",
         "Crate", "Glass", "Mover", "Saw", "Magnet", "Water", "Seesaw", "Gate", "Pendulum",
         "Flag", "Lamp", "Erase"]
LINE_TOOLS = ("Seesaw", "Gate", "Pendulum")
MAX_MAGNETS = 4
MAX_BARS = 4
MAX_PENDULUMS = 3
WEIGHT_ORDER = ["normal", "heavy", "light"]
MAX_CRATES = 6
MAX_MOVING = 4
TURNS = [("up", [0, -1]), ("right", [1, 0]), ("down", [0, 1]), ("left", [-1, 0])]
MAX_GEMS = 3
MAX_FLAGS = 3
MAX_LAMPS = 6
MAX_PORTALS = 3
HELP = {
    "Wall": "Drag to draw a wall.",
    "Hazard": "Drag to draw a red hazard.",
    "Ball": "Tap to add. Drag to move. Tap a ball for heavy or light.",
    "Goal": "Drag to place the goal.",
    "Door": "Step 1 of 2: drag to draw the door.",
    "Zone": "Drag to draw a no-gravity zone.",
    "Erase": "Tap something to remove it.",
    "Fan": "Drag to draw wind. Tap Fan again to turn it",
    "Pad": "Drag a thin strip on a wall or floor. Tap Pad again to turn it",
    "Portal": "Tap to place one end of a portal pair.",
    "Crate": "Tap to drop a crate.",
    "Glass": "Drag to draw glass. Only a fast hit breaks it.",
    "Mover": "Drag to draw a platform.",
    "Saw": "Tap where the saw starts.",
    "Magnet": "Tap to place. Tap Magnet again to swap pull and push",
    "Water": "Drag to fill an area with water.",
    "Seesaw": "Drag from one end of the plank to the other.",
    "Gate": "Drag from the hinge to the tip.",
    "Pendulum": "Drag from the hook to where the spiked ball hangs.",
    "Gem": "Tap to place a gem. Up to 3, all optional to collect.",
    "Flag": "Tap to place a checkpoint where the ball will pass.",
    "Lamp": "Tap to place a lamp for dark levels. A ball touching it lights it.",
}


def blank_level(slot):
    return {"level_id": 1000 + slot, "name": f"My level {slot}", "difficulty": "custom",
            "lives": 3, "start_pos": [[80, 80]], "gravity_start": [0, 900],
            "damping_start": 0.4, "goal_rect": [670, 460, 90, 90],
            "walls": [], "hazards": [], "switches": [], "zones": [],
            "fans": [], "pads": [], "portals": [], "gems": [],
            "crates": [], "glass": [], "movers": [], "saws": [], "weights": [],
            "magnets": [], "water": [], "bars": [], "pendulums": [], "flags": [], "mirrored": [],
            "lamps": [], "dark": False, "preview": 0}


def tidy(level, slot):
    """Fill in anything an older or hand-written level leaves out."""
    full = {**blank_level(slot), **level, "level_id": 1000 + slot}
    full["start_pos"] = [list(p) for p in as_balls(full["start_pos"])]
    return full


def spare_goal(index):
    return [[670, 460, 90, 90], [40, 460, 90, 90], [670, 40, 90, 90]][index]


def problems(level):
    """Why a level can't be played yet, or None if it can."""
    balls = level["start_pos"]
    goals = level.get("goals") or [level["goal_rect"]] * len(balls)
    solid = level["walls"] + [s["door"] for s in level["switches"]]
    for i, (pos, goal) in enumerate(zip(balls, goals), 1):
        if any(circle_hits(pos, r) for r in solid):
            return f"Ball {i} starts inside a wall or door"
        if any(circle_hits(pos, r) for r in level["hazards"]):
            return f"Ball {i} starts on a hazard"
        if inside(pos, goal):
            return f"Ball {i} starts inside its goal"
    ends = [p[k] for p in level.get("portals", []) for k in ("a", "b")]
    for i, pos in enumerate(balls, 1):
        if any(math.dist(pos, end) < PORTAL_RADIUS for end in ends):
            return f"Ball {i} starts inside a portal"
    for point in level.get("gems", []) + ends:
        if any(inside(point, r) for r in solid):
            return "A gem or portal is buried in a wall or door"
    blades = [s["a"] for s in level.get("saws", [])]
    for i, pos in enumerate(balls, 1):
        if any(circle_hits(pos, [x - s / 2, y - s / 2, s, s]) for x, y, s in level.get("crates", [])):
            return f"Ball {i} starts inside a crate"
        if any(math.dist(pos, p) < BALL_RADIUS + SAW_RADIUS + 20 for p in blades):
            return f"Ball {i} starts too close to a saw"
        if any(circle_hits(pos, r) for r in level.get("glass", [])):
            return f"Ball {i} starts inside glass"
        if any(bar_distance(pos, b) < BALL_RADIUS for b in level.get("bars", [])):
            return f"Ball {i} starts inside a seesaw or gate"
        if any(math.dist(pos, bob_start(p)) < BALL_RADIUS + BOB_RADIUS + 20
               for p in level.get("pendulums", [])):
            return f"Ball {i} starts too close to a pendulum"
    for i, a in enumerate(balls):
        if any(math.dist(a, b) < BALL_RADIUS * 2 for b in balls[i + 1:]):
            return "Two balls overlap"
    if level.get("together") and not level.get("goals"):
        if max(level["goal_rect"][2:]) < 30 * (len(balls) - 1) + 10:
            return "Make the goal bigger so every ball fits"
    return None


def segment_distance(p, a, b):
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    t = max(0, min(1, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy or 1)))
    return math.dist(p, (ax + dx * t, ay + dy * t))


def bar_distance(point, bar):
    """How far a point is from the surface of a seesaw or gate."""
    c = bar_corners(bar)
    mid = lambda a, b: ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    return segment_distance(point, mid(c[0], c[3]), mid(c[1], c[2])) - BAR_WIDTH / 2


def line_piece(tool, start, end):
    """The seesaw, gate or pendulum described by a drag, or None if too short."""
    length = math.dist(start, end)
    if length < 50:
        return None
    angle = round(math.degrees(math.atan2(end[1] - start[1], end[0] - start[0])))
    if tool == "Pendulum":
        return {"pivot": list(start), "length": round(length), "angle": angle}
    if tool == "Gate":
        return {"kind": "gate", "pivot": list(start), "length": round(length),
                "angle": angle, "swing": 95}
    return {"kind": "seesaw", "pivot": [(start[0] + end[0]) // 2, (start[1] + end[1]) // 2],
            "length": round(length), "angle": angle, "swing": 30}


class Editor:
    """Mixed into the game; uses its drawing helpers."""

    def editor_init(self, path, old_path):
        self.my_path = path
        data = self.read_json(path, None)
        if data is None:
            old = self.read_json(old_path, None)      # level saved by the earlier editor
            data = {"slots": {"1": old}} if old else {"slots": {}}
        self.my_levels = {int(k): tidy(v, int(k)) for k, v in data.get("slots", {}).items()}
        self.tool = "Wall"
        self.show_rules = False
        self.pointer = (0, 0)
        self.my_page = 0
        self.open_slot(min(self.my_levels, default=1))

    def open_slot(self, slot):
        self.slot = slot
        self.draft = copy.deepcopy(self.my_levels.get(slot) or blank_level(slot))
        self.history = []
        self.confirm_delete = False
        self.cancel_drawing()

    # --- Any number of levels ---------------------------------------------------
    def free_slot(self):
        slot = 1
        while slot in self.my_levels:
            slot += 1
        return slot

    def browse(self, step):
        slots = sorted(set(self.my_levels) | {self.slot})
        self.open_slot(slots[(slots.index(self.slot) + step) % len(slots)])

    def new_level(self):
        if self.slot not in self.my_levels:
            self.toast("This level is already new. Draw something")
            return
        self.open_slot(self.free_slot())
        self.autosave()

    def delete_level(self):
        """Deleting can't be undone, so it takes a second tap."""
        if self.slot not in self.my_levels:
            self.toast("Nothing to delete")
        elif not self.confirm_delete:
            self.confirm_delete = True
            self.toast("Tap again to delete for good")
        else:
            gone = self.slot
            del self.my_levels[gone]
            self.ghosts.pop(str(1000 + gone), None)
            self.forget_recording(1000 + gone)
            self.write_my_levels()
            earlier = [n for n in self.my_levels if n < gone]
            self.open_slot(max(earlier) if earlier else min(self.my_levels, default=1))
            self.toast(f"My level {gone} deleted")

    def cancel_drawing(self):
        self.drag = None
        self.portal = None     # first end, waiting for the second
        self.track = None      # platform or saw start, waiting for where it travels
        self.press_spot = None
        self.turn = 0          # which way the next fan or pad points
        self.magnet_push = 1   # 1 pulls, -1 pushes
        self.line = None       # start of a seesaw, gate or pendulum being dragged
        self.moving = None
        self.door = None       # drawn, waiting for its plate
        self.plate_hold = False
        self.goal_ball = 0

    def choose_tool(self, name):
        if name == "Flag" and self.dev_index is not None:
            self.toast("Built-in levels get checkpoints by themselves")
            return
        if name == self.tool and name in ("Fan", "Pad"):
            self.turn = (self.turn + 1) % len(TURNS)
        elif name == self.tool == "Magnet":
            self.magnet_push = -self.magnet_push
        elif name != self.tool:
            self.turn = 0
            self.magnet_push = 1
        self.portal = self.track = None
        self.tool = name
        self.confirm_delete = False
        self.drag = self.door = self.line = None

    # --- Saving ----------------------------------------------------------------
    def write_my_levels(self):
        try:
            with open(self.my_path, "w") as f:
                json.dump({"slots": {str(k): v for k, v in self.my_levels.items()}}, f, indent=1)
        except OSError:
            self.toast("Couldn't save your level")

    def autosave(self):
        self.confirm_delete = False
        if self.dev_index is not None:        # built-in levels are saved only on request
            self.dev_confirm = None
            return
        self.my_levels[self.slot] = copy.deepcopy(self.draft)
        self.write_my_levels()

    def remember(self):
        self.history.append(copy.deepcopy(self.draft))
        del self.history[:-60]

    def undo(self):
        if self.history:
            self.draft = self.history.pop()
            self.cancel_drawing()
            self.autosave()

    def change(self, key, value):
        self.remember()
        if value is None:
            self.draft.pop(key, None)
        else:
            self.draft[key] = value
        self.autosave()

    def clear_level(self):
        self.remember()
        self.draft = blank_level(self.slot)
        self.cancel_drawing()
        self.autosave()
        self.toast("Cleared. Undo brings it back")

    # --- Playing ---------------------------------------------------------------
    def play_mine(self, slot, origin):
        level = copy.deepcopy(self.draft if origin == "EDITOR" else self.my_levels[slot])
        trouble = problems(level)
        if trouble:
            self.toast(trouble)
            return
        if origin == "EDITOR" and self.dev_index is not None:
            level = self.dev_result()          # play exactly what would be saved
        self.custom_slot, self.custom_from = (None if origin == "EDITOR" and self.dev_index is not None else slot), origin
        self.cancel_drawing()
        self.load_level(-1, level)

    def mark_cleared(self):
        """Winning your own level proves it can be done; remember that and the par."""
        saved = self.my_levels.get(self.custom_slot)
        if not saved or self.layout_id(saved) != self.layout_id(self.level):
            return
        layout = self.layout_id(saved)
        best = saved.get("par") if saved.get("cleared") == layout else None
        saved["cleared"] = layout
        saved["par"] = self.changes if best is None else min(best, self.changes)
        if self.slot == self.custom_slot:
            self.draft.update(cleared=layout, par=saved["par"])
        self.write_my_levels()

    def cleared_par(self, level):
        return level.get("par") if level.get("cleared") == self.layout_id(level) else None

    # --- Settings --------------------------------------------------------------
    def toggle_rules(self):
        self.show_rules = not self.show_rules
    def toggle_goals(self):
        self.remember()
        if self.draft.pop("goals", None) is None:
            count = len(self.draft["start_pos"])
            self.draft["goals"] = [list(self.draft["goal_rect"])] + [spare_goal(i) for i in range(1, count)]
        self.goal_ball = 0
        self.autosave()

    def toggle_mirror(self):
        on = not any(self.draft["mirrored"])
        self.remember()
        if on and len(self.draft["start_pos"]) < 2:      # mirroring needs a partner
            self.draft["start_pos"].append([720, 80])
            if self.draft.get("goals"):
                self.draft["goals"].append(spare_goal(1))
            self.toast("Added a second ball. Drag it where you like.")
        count = len(self.draft["start_pos"])
        self.draft["mirrored"] = [False] + [True] * (count - 1) if on else []
        self.autosave()

    def toggle_dark(self):
        self.remember()
        self.draft["dark"] = not self.draft["dark"]
        if self.draft["dark"] and not self.draft["preview"]:
            self.draft["preview"] = 3
        self.autosave()

    def next_preview(self):
        choices = [0, 3, 5, 8]
        now = self.draft["preview"]
        self.change("preview", choices[(choices.index(now) + 1) % 4] if now in choices else 0)

    def next_pull(self):
        values = [v for _, v in PULLS]
        here = values.index(self.draft["gravity_start"]) if self.draft["gravity_start"] in values else 0
        self.change("gravity_start", values[(here + 1) % len(values)])

    def step_air(self, amount):
        air = math.log(max(self.draft["damping_start"], 0.02)) / math.log(0.02)
        air = min(1.0, max(0.0, round(air * 10 + amount) / 10))
        self.change("damping_start", round(0.02 ** air, 4))

    def step_lives(self, amount):
        self.change("lives", min(9, max(1, self.draft["lives"] + amount)))

    # --- Drawing on the field --------------------------------------------------
    def snapped(self, pos):
        x = min(800, max(0, pos[0] - self.field_rect.x))
        y = min(600, max(0, pos[1] - self.field_rect.y))
        return round(x / 10) * 10, round(y / 10) * 10

    @staticmethod
    def ball_spot(point):
        return [min(775, max(25, point[0])), min(575, max(25, point[1]))]

    def ball_at(self, pos):
        local = (pos[0] - self.field_rect.x, pos[1] - self.field_rect.y)
        for i, ball in enumerate(self.draft["start_pos"]):
            if math.dist(local, ball) <= BALL_RADIUS + 6:
                return i
        return None

    def drag_rect(self):
        (x1, y1), (x2, y2) = self.drag, self.snapped(self.pointer)
        return [min(x1, x2), min(y1, y2), abs(x1 - x2), abs(y1 - y2)]

    def editor_press(self, pos):
        self.pointer = pos
        if not self.field_rect.collidepoint(pos):
            return
        if self.tool == "Erase":
            self.erase(pos)
        elif self.tool == "Gem":
            if len(self.draft["gems"]) >= MAX_GEMS:
                self.toast(f"{MAX_GEMS} gems is the limit")
            else:
                self.change("gems", self.draft["gems"] + [self.ball_spot(self.snapped(pos))])
        elif self.tool == "Lamp":
            spot = self.ball_spot(self.snapped(pos))
            if len(self.draft["lamps"]) >= MAX_LAMPS:
                self.toast(f"{MAX_LAMPS} lamps is the limit")
            else:
                self.change("lamps", self.draft["lamps"] + [spot])
                if not self.draft["dark"]:
                    self.toast("Turn on Dark in Level rules")
        elif self.tool == "Flag":
            spot = self.ball_spot(self.snapped(pos))
            if len(self.draft["flags"]) >= MAX_FLAGS:
                self.toast(f"{MAX_FLAGS} flags is the limit")
            elif any(inside(spot, r) for r in self.draft["walls"] + self.draft["hazards"]):
                self.toast("Put the flag in open space")
            else:
                self.change("flags", self.draft["flags"] + [spot])
        elif self.tool == "Crate":
            if len(self.draft["crates"]) >= MAX_CRATES:
                self.toast(f"{MAX_CRATES} crates is the limit")
            else:
                x, y = self.ball_spot(self.snapped(pos))
                self.change("crates", self.draft["crates"] + [[x, y, 44]])
        elif self.tool == "Magnet":
            if len(self.draft["magnets"]) >= MAX_MAGNETS:
                self.toast(f"{MAX_MAGNETS} magnets is the limit")
            else:
                magnet = {"pos": list(self.snapped(pos)), "radius": 140, "push": self.magnet_push}
                self.change("magnets", self.draft["magnets"] + [magnet])
        elif self.tool in LINE_TOOLS:
            self.line = self.snapped(pos)
        elif self.tool == "Saw" or (self.tool == "Mover" and self.track is not None):
            self.place_track(self.snapped(pos))
        elif self.tool == "Portal":
            self.place_portal(self.ball_spot(self.snapped(pos)))
        elif self.tool == "Ball":
            found = self.ball_at(pos)
            if found is not None:
                self.remember()
                self.moving = found
                self.press_spot = self.snapped(pos)
            else:
                self.add_ball(self.ball_spot(self.snapped(pos)))
        else:
            self.drag = self.snapped(pos)

    def editor_move(self, pos):
        self.pointer = pos
        if self.moving is not None:
            self.draft["start_pos"][self.moving] = self.ball_spot(self.snapped(pos))

    def editor_release(self, pos):
        self.pointer = pos
        if self.moving is not None:
            if self.snapped(pos) == self.press_spot:      # a tap changes the weight
                self.cycle_weight(self.moving)
            self.moving = None
            self.autosave()
        if self.line is not None:
            start, self.line = self.line, None
            key, limit = (("pendulums", MAX_PENDULUMS) if self.tool == "Pendulum"
                          else ("bars", MAX_BARS))
            piece = line_piece(self.tool, start, self.snapped(pos))
            if piece is None:
                self.toast("Drag a bit further")
            elif len(self.draft[key]) >= limit:
                self.toast(f"{limit} of those is the limit")
            else:
                self.change(key, self.draft[key] + [piece])
        if not self.drag:
            return
        rect = self.drag_rect()
        self.drag = None
        if rect[2] < 10 or rect[3] < 10:
            return
        if self.tool in ("Wall", "Hazard", "Zone", "Water"):
            key = {"Wall": "walls", "Hazard": "hazards", "Zone": "zones", "Water": "water"}[self.tool]
            self.change(key, self.draft[key] + [rect])
        elif self.tool == "Glass":
            self.change("glass", self.draft["glass"] + [rect])
        elif self.tool == "Mover":
            if len(self.draft["movers"]) >= MAX_MOVING:
                self.toast(f"{MAX_MOVING} platforms is the limit")
            else:
                self.track = rect
        elif self.tool in ("Fan", "Pad"):
            key = "fans" if self.tool == "Fan" else "pads"
            piece = {"rect": rect, "dir": TURNS[self.turn][1]}
            self.change(key, self.draft[key] + [piece])
        elif self.tool == "Goal":
            if rect[2] < 30 or rect[3] < 30:
                self.toast("Draw a bigger goal")
            elif self.draft.get("goals"):
                goals = copy.deepcopy(self.draft["goals"])
                goals[self.goal_ball] = rect
                self.change("goals", goals)
                self.draft["goal_rect"] = goals[0]
                self.autosave()
            else:
                self.change("goal_rect", rect)
        elif self.tool == "Door":
            if self.door is None:
                if len(self.draft["switches"]) >= MAX_PLATES:
                    self.toast(f"{MAX_PLATES} doors is the limit")
                else:
                    self.door = rect
            else:
                switch = {"plate": rect, "door": self.door, "hold": self.plate_hold}
                self.door = None
                self.change("switches", self.draft["switches"] + [switch])

    def cycle_weight(self, i):
        weights = list(self.draft["weights"])
        weights += ["normal"] * (len(self.draft["start_pos"]) - len(weights))
        weights[i] = WEIGHT_ORDER[(WEIGHT_ORDER.index(weights[i]) + 1) % 3]
        self.draft["weights"] = weights
        self.toast(f"Ball {i + 1} is {weights[i]}")

    def place_track(self, point):
        """Second tap for a platform, or first and second taps for a saw."""
        if self.tool == "Mover":
            x, y, w, h = self.track
            to = [min(790 - w, max(10, point[0] - w // 2)), min(590 - h, max(10, point[1] - h // 2))]
            mover = {"rect": self.track, "to": to, "period": 4}
            self.track = None
            self.change("movers", self.draft["movers"] + [mover])
        elif len(self.draft["saws"]) >= MAX_MOVING and self.track is None:
            self.toast(f"{MAX_MOVING} saws is the limit")
        elif self.track is None:
            self.track = self.ball_spot(point)
        else:
            saw = {"a": self.track, "b": self.ball_spot(point), "period": 3}
            self.track = None
            self.change("saws", self.draft["saws"] + [saw])

    def place_portal(self, spot):
        if len(self.draft["portals"]) >= MAX_PORTALS:
            self.toast(f"{MAX_PORTALS} portal pairs is the limit")
        elif self.portal is None:
            self.portal = spot
        elif math.dist(self.portal, spot) < PORTAL_RADIUS * 3:
            self.toast("Put the other end further away")
        else:
            pair = {"a": self.portal, "b": spot}
            self.portal = None
            self.change("portals", self.draft["portals"] + [pair])

    def add_ball(self, spot):
        if len(self.draft["start_pos"]) >= MAX_BALLS:
            self.toast("3 balls is the limit. Drag one to move it")
            return
        self.remember()
        self.draft["start_pos"].append(spot)
        if self.draft.get("goals"):
            self.draft["goals"].append(spare_goal(len(self.draft["start_pos"]) - 1))
        self.autosave()

    def erase(self, pos):
        local = (pos[0] - self.field_rect.x, pos[1] - self.field_rect.y)
        ball = self.ball_at(pos)
        if ball is not None:
            if len(self.draft["start_pos"]) == 1:
                self.toast("A level needs one ball")
                return
            self.remember()
            del self.draft["start_pos"][ball]
            if ball < len(self.draft["weights"]):
                del self.draft["weights"][ball]
            if ball < len(self.draft["mirrored"]):
                del self.draft["mirrored"][ball]
            if self.draft.get("goals"):
                del self.draft["goals"][ball]
                self.draft["goal_rect"] = self.draft["goals"][0]
            self.goal_ball = 0
            self.autosave()
            return
        lamps = self.draft["lamps"]
        for i, lamp in enumerate(lamps):
            if math.dist(local, lamp) <= 20:
                self.change("lamps", lamps[:i] + lamps[i + 1:])
                return
        flags = self.draft["flags"]
        for i, flag in enumerate(flags):
            if math.dist(local, flag) <= 20:
                self.change("flags", flags[:i] + flags[i + 1:])
                return
        magnets = self.draft["magnets"]
        for i, magnet in enumerate(magnets):
            if math.dist(local, magnet["pos"]) <= 22:
                self.change("magnets", magnets[:i] + magnets[i + 1:])
                return
        swings = self.draft["pendulums"]
        for i, swing in enumerate(swings):
            if min(math.dist(local, bob_start(swing)), math.dist(local, swing["pivot"])) <= 24:
                self.change("pendulums", swings[:i] + swings[i + 1:])
                return
        bars = self.draft["bars"]
        for i, bar in enumerate(bars):
            if bar_distance(local, bar) <= 8:
                self.change("bars", bars[:i] + bars[i + 1:])
                return
        crates = self.draft["crates"]
        for i, (x, y, size) in reversed(list(enumerate(crates))):
            if inside(local, [x - size / 2, y - size / 2, size, size]):
                self.change("crates", crates[:i] + crates[i + 1:])
                return
        saws = self.draft["saws"]
        for i, saw in enumerate(saws):
            if min(math.dist(local, saw["a"]), math.dist(local, saw["b"])) <= SAW_RADIUS:
                self.change("saws", saws[:i] + saws[i + 1:])
                return
        movers = self.draft["movers"]
        for i, m in enumerate(movers):
            if inside(local, m["rect"]):
                self.change("movers", movers[:i] + movers[i + 1:])
                return
        glass = self.draft["glass"]
        for i, pane in enumerate(glass):
            if inside(local, pane):
                self.change("glass", glass[:i] + glass[i + 1:])
                return
        gems = self.draft["gems"]
        for i, gem in enumerate(gems):
            if math.dist(local, gem) <= 20:
                self.change("gems", gems[:i] + gems[i + 1:])
                return
        portals = self.draft["portals"]
        for i, pair in enumerate(portals):
            if min(math.dist(local, pair["a"]), math.dist(local, pair["b"])) <= PORTAL_RADIUS:
                self.change("portals", portals[:i] + portals[i + 1:])
                return
        for key in ("pads", "fans"):
            pieces = self.draft[key]
            if key == "fans" and any(inside(local, r) for r in self.draft["walls"] + self.draft["hazards"]):
                break                      # a wall or hazard drawn over a fan goes first
            for i in reversed(range(len(pieces))):
                if inside(local, pieces[i]["rect"]):
                    self.change(key, pieces[:i] + pieces[i + 1:])
                    return
        switches = self.draft["switches"]
        for i in reversed(range(len(switches))):
            if inside(local, switches[i]["plate"]) or inside(local, switches[i]["door"]):
                self.change("switches", switches[:i] + switches[i + 1:])
                return
        for key in ("hazards", "walls", "water", "zones"):
            items = self.draft[key]
            for i in reversed(range(len(items))):
                if inside(local, items[i]):
                    self.change(key, items[:i] + items[i + 1:])
                    return

    # --- Screen ----------------------------------------------------------------
    def stepper(self, y, label, down, up):
        self.button((840, y, 40, 34), "-", down, size=18)
        self.text(label, 13, center=(924, y + 17))
        self.button((968, y, 40, 34), "+", up, size=18)

    def draw_slot_bar(self):
        self.text("Editor", 26, weight="Bold", midleft=(16, 40))
        self.button((122, 20, 40, 40), "<", lambda: self.browse(-1))
        self.text(f"My level {self.slot}", 15, weight="Medium", center=(235, 40))
        self.button((308, 20, 40, 40), ">", lambda: self.browse(1))
        self.button((358, 20, 76, 40), "New", self.new_level, size=15)
        self.button((444, 20, 84, 40), "Delete", self.delete_level, active=self.confirm_delete, size=15)
        self.button((538, 20, 82, 40), "Undo", self.undo, size=15)
        self.button((630, 20, 82, 40), "Clear", self.clear_level, size=15)
        self.button((722, 20, 94, 40), "Menu", lambda: (self.cancel_drawing(), self.go("MENU")), size=15)
        self.button((840, 18, 168, 44), "Test play",
                    lambda: self.play_mine(self.slot, "EDITOR"), primary=True)

    def draw_editor(self):
        colors = self.ball_colors
        draft = self.draft
        if self.dev_index is not None:
            self.draw_dev_bar()
        else:
            self.draw_slot_bar()

        self.draw_editor_field()

        separate = bool(draft.get("goals"))
        if not self.show_rules:
            for i, name in enumerate(TOOLS):
                x, y = 840 + (i % 3) * 57, 80 + (i // 3) * 46
                self.button((x, y, 54, 40), name, lambda n=name: self.choose_tool(n),
                            active=self.tool == name, size=10 if len(name) > 7 else 11 if len(name) > 6 else 12)
            if separate and self.tool == "Goal":
                self.text("Place goal for ball", 12, center=(924, 552))
                count = len(draft["start_pos"])
                self.goal_ball = min(self.goal_ball, count - 1)
                for i in range(count):
                    center = (924 + (i - (count - 1) / 2) * 50, 584)
                    rect = pygame.Rect(0, 0, 42, 36)
                    rect.center = center
                    self.button(rect, "", lambda i=i: setattr(self, "goal_ball", i),
                                active=i == self.goal_ball)
                    self.draw_ball(self.screen, center, 11, colors[i])
                    if i == self.goal_ball:
                        pygame.draw.circle(self.screen, (20, 22, 56), center, 12, 2)
        else:
            together = bool(draft.get("together"))
            pull = next((n for n, v in PULLS if v == draft["gravity_start"]), "custom")
            rows = [("Goals: one each" if separate else "Goals: shared", self.toggle_goals),
                    ("Win: all at once" if together else "Win: one by one",
                     lambda: self.change("together", None if together else True)),
                    ("Plate: hold to open" if self.plate_hold else "Plate: stays open",
                     lambda: setattr(self, "plate_hold", not self.plate_hold)),
                    (f"Start pull: {pull}", self.next_pull),
                    ("Ball 2+: mirrored" if any(draft["mirrored"]) else "Ball 2+: normal",
                     self.toggle_mirror),
                    ("Dark: on" if draft["dark"] else "Dark: off", self.toggle_dark),
                    (f"Preview: {draft['preview']} s" if draft["preview"] else "Preview: none",
                     self.next_preview)]
            for i, (label, action) in enumerate(rows):
                self.button((840, 92 + i * 40, 168, 36), label, action, size=13)
            air = math.log(max(draft["damping_start"], 0.02)) / math.log(0.02)
            self.stepper(380, f"Air {round(air * 100)}%", lambda: self.step_air(-1), lambda: self.step_air(1))
            lives = draft["lives"]
            self.stepper(428, f"Lives {lives}", lambda: self.step_lives(-1), lambda: self.step_lives(1))
            if self.dev_index is not None:
                self.stepper(476, f"Par {draft['par']}", lambda: self.step_par(-1),
                             lambda: self.step_par(1))
        self.button((840, 640, 168, 40), "Back to tools" if self.show_rules else "Level rules",
                    self.toggle_rules, size=14)

        help_text = HELP[self.tool]
        if self.tool == "Mover" and self.track is not None:
            help_text = "Now tap where the platform travels to."
        if self.tool == "Saw" and self.track is not None:
            help_text = "Now tap the other end. Tap the same spot to keep it still."
        if self.tool in ("Fan", "Pad"):
            help_text += f". Now: {TURNS[self.turn][0]}"
        if self.tool == "Magnet":
            help_text += f". Now: {'pull' if self.magnet_push > 0 else 'push'}"
        if self.tool == "Portal" and self.portal is not None:
            help_text = "Now tap where the other end goes."
        if self.tool == "Door" and self.door is not None:
            help_text = "Step 2 of 2: drag to draw the plate that opens this door."
        status = problems(draft)
        if status is None and self.dev_index is not None:
            status = ("Proven: ready to save" if self.dev_proven(self.dev_result())
                      else "Win a test play to keep Hint and Watch")
        elif status is None:
            par = self.cleared_par(draft)
            status = f"Cleared by you, par {par}" if par is not None else "Test play to prove it can be cleared"
        self.text(help_text, 13, midleft=(18, 690))
        self.text(status, 13, (160, 167, 222), midright=(814, 690))

    def draw_editor_field(self):
        f, draft = self.field, self.draft
        f.blit(self.field_bg, (0, 0))
        for x in range(0, 800, 50):
            pygame.draw.line(f, (58, 64, 138), (x, 0), (x, 600))
        for y in range(0, 600, 50):
            pygame.draw.line(f, (58, 64, 138), (0, y), (800, y))
        self.draw_zones(f, draft["zones"])
        self.draw_fans(f, draft["fans"])
        self.draw_water(f, draft["water"])
        self.draw_magnets(f, draft["magnets"])
        for rect, color in self.goal_list(draft):
            self.draw_goal(f, rect, color)
        self.draw_walls(f, [pygame.Rect(r) for r in draft["walls"]])
        self.draw_bars(f, draft["bars"], [0] * len(draft["bars"]))
        self.draw_glass(f, draft["glass"], [])
        self.draw_movers(f, draft["movers"], [pygame.Rect(m["rect"]) for m in draft["movers"]])
        self.draw_switches(f, draft["switches"], [False] * len(draft["switches"]))
        self.draw_hazards(f, [pygame.Rect(r) for r in draft["hazards"]])
        self.draw_pads(f, draft["pads"])
        self.draw_portals(f, draft["portals"])
        for x, y in draft["gems"]:
            self.draw_gem(f, x, y)
        if self.portal:
            pygame.draw.circle(f, (255, 150, 210), self.portal, PORTAL_RADIUS, 2)
        pygame.draw.rect(f, (132, 140, 204), (0, 0, 800, 600), 10)
        for x, y, size in draft["crates"]:
            self.draw_crate(f, x, y, size)
        self.draw_saws(f, draft["saws"], [s["a"] for s in draft["saws"]])
        self.draw_pendulums(f, draft["pendulums"], [bob_start(p) for p in draft["pendulums"]])
        for pos in draft["flags"]:
            draw_flag(f, pos, (90, 240, 190))
        self.draw_lamps(f, draft["lamps"], range(len(draft["lamps"])))
        if self.line is not None:
            pygame.draw.line(f, (244, 245, 255), self.line, self.snapped(self.pointer), 3)
        for i, pos in enumerate(draft["start_pos"]):
            self.draw_ball(f, pos, color=self.ball_colors[i])
            if i < len(draft["weights"]):
                self.draw_weight(f, pos, draft["weights"][i])
            if i < len(draft["mirrored"]) and draft["mirrored"][i]:
                self.draw_mirrored(f, pos)
        if self.track is not None:
            if self.tool == "Mover":
                pygame.draw.rect(f, (255, 200, 87), self.track, 2)
            else:
                pygame.draw.circle(f, (255, 93, 115), self.track, SAW_RADIUS, 2)
        if self.door:
            pygame.draw.rect(f, (255, 160, 90), self.door, 3, border_radius=5)
        if self.drag:
            pygame.draw.rect(f, (244, 245, 255), self.drag_rect(), 2)
        self.screen.blit(f, self.field_rect)
