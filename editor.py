"""Level editor: draw any kind of level, then play it from the "My levels" tab."""
import copy
import json
import math

import pygame

from world import BALL_RADIUS, as_balls, circle_hits, inside

CARDS = 8                  # level cards per page on the "My levels" tab
MAX_BALLS = 3
MAX_PLATES = 4
PULLS = [("none", [0, 0]), ("down", [0, 900]), ("right", [900, 0]),
         ("up", [0, -900]), ("left", [-900, 0])]
TOOLS = ["Wall", "Hazard", "Ball", "Goal", "Door", "Zone", "Erase"]
HELP = {
    "Wall": "Drag to draw a wall.",
    "Hazard": "Drag to draw a red hazard.",
    "Ball": "Tap to add a ball. Drag a ball to move it. Up to 3.",
    "Goal": "Drag to place the goal.",
    "Door": "Step 1 of 2: drag to draw the door.",
    "Zone": "Drag to draw a no-gravity zone.",
    "Erase": "Tap something to remove it.",
}


def blank_level(slot):
    return {"level_id": 1000 + slot, "name": f"My level {slot}", "difficulty": "custom",
            "lives": 3, "start_pos": [[80, 80]], "gravity_start": [0, 900],
            "damping_start": 0.4, "goal_rect": [670, 460, 90, 90],
            "walls": [], "hazards": [], "switches": [], "zones": []}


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
    for i, a in enumerate(balls):
        if any(math.dist(a, b) < BALL_RADIUS * 2 for b in balls[i + 1:]):
            return "Two balls overlap"
    if level.get("together") and not level.get("goals"):
        if max(level["goal_rect"][2:]) < 30 * (len(balls) - 1) + 10:
            return "Make the goal bigger so every ball fits"
    return None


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
            self.write_my_levels()
            earlier = [n for n in self.my_levels if n < gone]
            self.open_slot(max(earlier) if earlier else min(self.my_levels, default=1))
            self.toast(f"My level {gone} deleted")

    def cancel_drawing(self):
        self.drag = None
        self.moving = None
        self.door = None       # drawn, waiting for its plate
        self.plate_hold = False
        self.goal_ball = 0

    def choose_tool(self, name):
        self.tool = name
        self.confirm_delete = False
        self.drag = self.door = None

    # --- Saving ----------------------------------------------------------------
    def write_my_levels(self):
        try:
            with open(self.my_path, "w") as f:
                json.dump({"slots": {str(k): v for k, v in self.my_levels.items()}}, f, indent=1)
        except OSError:
            self.toast("Couldn't save your level")

    def autosave(self):
        self.confirm_delete = False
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
        self.custom_slot, self.custom_from = slot, origin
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
    def toggle_goals(self):
        self.remember()
        if self.draft.pop("goals", None) is None:
            count = len(self.draft["start_pos"])
            self.draft["goals"] = [list(self.draft["goal_rect"])] + [spare_goal(i) for i in range(1, count)]
        self.goal_ball = 0
        self.autosave()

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
        elif self.tool == "Ball":
            found = self.ball_at(pos)
            if found is not None:
                self.remember()
                self.moving = found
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
            self.moving = None
            self.autosave()
        if not self.drag:
            return
        rect = self.drag_rect()
        self.drag = None
        if rect[2] < 10 or rect[3] < 10:
            return
        if self.tool in ("Wall", "Hazard", "Zone"):
            key = {"Wall": "walls", "Hazard": "hazards", "Zone": "zones"}[self.tool]
            self.change(key, self.draft[key] + [rect])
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
            if self.draft.get("goals"):
                del self.draft["goals"][ball]
                self.draft["goal_rect"] = self.draft["goals"][0]
            self.goal_ball = 0
            self.autosave()
            return
        switches = self.draft["switches"]
        for i in reversed(range(len(switches))):
            if inside(local, switches[i]["plate"]) or inside(local, switches[i]["door"]):
                self.change("switches", switches[:i] + switches[i + 1:])
                return
        for key in ("hazards", "walls", "zones"):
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

    def draw_editor(self):
        colors = self.ball_colors
        draft = self.draft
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

        self.draw_editor_field()

        for i, name in enumerate(TOOLS):
            x, y, w = 840 + (i % 2) * 86, 80 + (i // 2) * 42, 82
            if name == "Erase":
                w = 168
            self.button((x, y, w, 36), name, lambda n=name: self.choose_tool(n),
                        active=self.tool == name, size=14)

        separate = bool(draft.get("goals"))
        together = bool(draft.get("together"))
        pull = next((n for n, v in PULLS if v == draft["gravity_start"]), "custom")
        rows = [("Goals: one each" if separate else "Goals: shared", self.toggle_goals),
                ("Win: all at once" if together else "Win: one by one",
                 lambda: self.change("together", None if together else True)),
                ("Plate: hold to open" if self.plate_hold else "Plate: stays open",
                 lambda: setattr(self, "plate_hold", not self.plate_hold)),
                (f"Start pull: {pull}", self.next_pull)]
        for i, (label, action) in enumerate(rows):
            self.button((840, 258 + i * 40, 168, 34), label, action, size=13)
        air = math.log(max(draft["damping_start"], 0.02)) / math.log(0.02)
        self.stepper(424, f"Air {round(air * 100)}%", lambda: self.step_air(-1), lambda: self.step_air(1))
        lives = draft["lives"]
        self.stepper(464, f"Lives {lives}", lambda: self.step_lives(-1), lambda: self.step_lives(1))

        if separate and self.tool == "Goal":
            self.text("Place goal for ball", 12, center=(924, 520))
            count = len(draft["start_pos"])
            self.goal_ball = min(self.goal_ball, count - 1)
            for i in range(count):
                center = (924 + (i - (count - 1) / 2) * 50, 552)
                rect = pygame.Rect(0, 0, 42, 36)
                rect.center = center
                self.button(rect, "", lambda i=i: setattr(self, "goal_ball", i),
                            active=i == self.goal_ball)
                self.draw_ball(self.screen, center, 11, colors[i])
                if i == self.goal_ball:
                    pygame.draw.circle(self.screen, (20, 22, 56), center, 12, 2)

        help_text = HELP[self.tool]
        if self.tool == "Door" and self.door is not None:
            help_text = "Step 2 of 2: drag to draw the plate that opens this door."
        status = problems(draft)
        if status is None:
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
        for rect, color in self.goal_list(draft):
            self.draw_goal(f, rect, color)
        self.draw_walls(f, [pygame.Rect(r) for r in draft["walls"]])
        self.draw_switches(f, draft["switches"], [False] * len(draft["switches"]))
        self.draw_hazards(f, [pygame.Rect(r) for r in draft["hazards"]])
        pygame.draw.rect(f, (132, 140, 204), (0, 0, 800, 600), 10)
        for i, pos in enumerate(draft["start_pos"]):
            self.draw_ball(f, pos, color=self.ball_colors[i])
        if self.door:
            pygame.draw.rect(f, (255, 160, 90), self.door, 3, border_radius=5)
        if self.drag:
            pygame.draw.rect(f, (244, 245, 255), self.drag_rect(), 2)
        self.screen.blit(f, self.field_rect)
