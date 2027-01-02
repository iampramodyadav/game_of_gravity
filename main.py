"""Gravity Puzzle: you don't move the ball, you change the laws around it."""
import faulthandler
import hashlib
import json
import math
import os
import random
import time
import traceback
import warnings

import pygame

from assist import Assist
from dark import Dark
from dev import Developer
import skins
from skins import Skins
from editor import CARDS, Editor
from sound import Sounds
from world import (BALL_RADIUS, FPS, GEM_RADIUS, PORTAL_RADIUS, SAW_RADIUS, BOB_RADIUS, bar_corners, bob_start, World, as_balls,
                   saw_positions)

# --- Configuration -----------------------------------------------------------
W, H = 1024, 700                       # logical canvas, scaled to any screen
FIELD = pygame.Rect(16, 80, 800, 600)  # the 800x600 level area
GRAVITY = 900
THICKEST = 0.02                        # pymunk damping at 100% air
AIR_STEP = 0.01
STICK_CENTER = (928, 514)
STICK_RADIUS = 86                      # lower right, under the thumb
STICK_DEAD = 18                        # touches this close to the middle are ignored
SNAP = math.radians(8)                 # pull near-straight angles to exactly straight

HERE = os.path.dirname(os.path.abspath(__file__))
LEVEL_FILE = os.path.join(HERE, "levels.json")
SAVE_FILE = os.path.join(HERE, "save_data.json")
CUSTOM_LEVEL_FILE = os.path.join(HERE, "custom_level.json")
ROUTES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "routes.json.gz")
MY_LEVELS_FILE = os.path.join(HERE, "my_levels.json")
MY_ROUTES_FILE = os.path.join(HERE, "my_routes.json.gz")
LOG_FILE = os.path.join(HERE, "problem_log.txt")
# Shown on devices without GPU scaling, such as Juno on iPad. Nothing is wrong.
warnings.filterwarnings("ignore", message="no fast renderer available")
GHOST_FILE = os.path.join(HERE, "ghosts.json")
SAVE_VERSION = 2
CAMPAIGN = 50                          # these unlock in order; later ones are open
PAGES = [("Levels", 0, 50), ("Teamwork", 50, 100), ("Expert", 100, 150), ("Physics", 150, 215), ("Master", 215, 230), ("Mirror", 230, 255), ("Dark", 255, 280)]
PER_SCREEN = 20
# Coins needed to open each tab. Every star and every gem you earn is one coin.
TAB_COST = {"Teamwork": 50, "Expert": 120, "Physics": 200, "Master": 300}
UNLOCK_ALL = False                     # set to True to try any level while designing
# True adds "Edit level" to the pause menu of every built-in level, and opens all levels.
DEVELOPER_MODE = False
BALL_COLORS = [(255, 200, 87), (108, 196, 255), (224, 140, 255)]
REDESIGNED = {3, 4, 7, 9, 10, 11, 12, 13, 14, 16, 18, 19, 20}

# --- Palette -----------------------------------------------------------------
INK = (20, 22, 56)
FIELD_TOP = (43, 48, 112)
FIELD_BOTTOM = (29, 32, 82)
PANEL = (38, 42, 98)
PANEL_HI = (58, 64, 138)
TEXT = (244, 245, 255)
MUTED = (160, 167, 222)
WALL = (201, 206, 245)
WALL_EDGE = (132, 140, 204)
CORAL = (255, 93, 115)
CORAL_DARK = (190, 48, 86)
MINT = (94, 242, 194)
AMBER = (255, 200, 87)

ARROWS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
KEY_DIRS = {pygame.K_UP: "up", pygame.K_DOWN: "down",
            pygame.K_LEFT: "left", pygame.K_RIGHT: "right"}
TIERS = {"easy": MINT, "medium": AMBER, "hard": (255, 145, 90), "insane": CORAL,
         "expert": (224, 140, 255), "physics": (90, 220, 240),
         "master": (255, 90, 90), "mirror": (150, 235, 255), "dark": (170, 150, 255)}


def damping_to_air(damping):
    return math.log(max(damping, THICKEST)) / math.log(THICKEST)


def air_to_damping(air):
    return THICKEST ** air


def angle_gap(a, b):
    return abs((a - b + math.pi) % math.tau - math.pi)


def mix(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


class Particle:
    def __init__(self, x, y, vx, vy, color, life, size):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.color, self.life, self.max_life, self.size = color, life, life, size

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vx *= 0.94
        self.vy *= 0.94
        self.life -= 1

    def draw(self, screen):
        t = self.life / self.max_life
        pygame.draw.circle(screen, mix(FIELD_BOTTOM, self.color, t),
                           (int(self.x), int(self.y)), max(1, int(self.size * t)))


# Speed (px/s) a ball must change by in one frame to count as a hit
HIT_SOFT = 170      # squash and a quiet thud
HIT_DUST = 320      # also throws up dust
HIT_SHAKE = 520     # also shakes the field


class PhysicsGame(Editor, Assist, Dark, Developer, Skins):
    field_rect = FIELD
    ball_colors = BALL_COLORS
    skins_free = False      # every skin open, for developer mode

    def __init__(self):
        Sounds.prepare()
        pygame.init()
        try:
            self.screen = pygame.display.set_mode((W, H), pygame.SCALED | pygame.RESIZABLE)
        except pygame.error:
            self.screen = pygame.display.set_mode((W, H))
        pygame.display.set_caption("Gravity Puzzle")
        self.clock = pygame.time.Clock()
        self.fonts = {}
        self.levels = self.read_json(LEVEL_FILE, [])
        self.shake = 0.0
        self.load_save_data()
        self.unlock_after_cleared()
        self.sounds = Sounds()
        self.sounds.muted = self.save_data.get("muted", False)
        self.sounds.music_on = self.save_data.get("music", True)
        self.ghosts = self.read_json(GHOST_FILE, {})
        self.page = 0
        self.sub = 0           # screen of cards within a tab
        self.field_bg = self.make_gradient(FIELD.size, FIELD_TOP, FIELD_BOTTOM)
        self.field = pygame.Surface(FIELD.size)
        rng = random.Random(7)
        self.motes = [[rng.uniform(0, 800), rng.uniform(0, 600), rng.uniform(0.5, 1.3)]
                      for _ in range(70)]
        self.hot = []          # clickable areas drawn this frame: (rect, action)
        self.held = None       # "thicker" / "thinner" while an air button is held
        self.stick_held = False
        self.stick_held = False
        self.key_settle = 0
        self.pressed = None            # the button just tapped, drawn pushed in
        self.touching = False          # a finger leaves no hovering pointer
        self.fade = 0
        self.shown = None
        self.win_frame = 0
        self.confetti = []
        self.state = "MENU"
        self.running = True
        self.frame = 0
        self.message = ""
        self.message_timer = 0
        self.custom_slot, self.custom_from = 1, "EDITOR"
        self.editor_init(MY_LEVELS_FILE, CUSTOM_LEVEL_FILE)
        self.demo_reset()
        self.assist_init(ROUTES_FILE, MY_ROUTES_FILE)
        self.dark_init()
        self.dev_init(LEVEL_FILE, ROUTES_FILE)
        self.skins_free = UNLOCK_ALL or DEVELOPER_MODE

    # --- Files ---------------------------------------------------------------
    @staticmethod
    def read_json(path, default):
        try:
            with open(path) as f:
                return json.load(f)
        except (OSError, ValueError):
            return default

    def load_save_data(self):
        blank = {"version": SAVE_VERSION, "unlocked_levels": 1, "level_scores": {},
                 "level_stars": {}, "total_time": 0, "total_deaths": 0,
                 "muted": False, "music": True, "ghost_on": True, "shake": True, "skin": "sunny"}
        data = self.read_json(SAVE_FILE, None)
        if data is None:
            self.save_data = blank
            return
        if data.get("version") != SAVE_VERSION:
            # Redesigned levels start fresh; other scores move to the new scale.
            data["level_scores"] = {
                k: max(100, 10000 - (10000 - v) // 5)
                for k, v in data.get("level_scores", {}).items()
                if int(k) not in REDESIGNED and v > 0}
            data["version"] = SAVE_VERSION
        self.save_data = {**blank, **data}

    def unlock_after_cleared(self):
        """Anyone who had finished the old last level gets the new ones after it."""
        for i, level in enumerate(self.levels[:CAMPAIGN]):
            if str(level["level_id"]) in self.save_data["level_scores"]:
                unlock = min(CAMPAIGN, i + 2)
                self.save_data["unlocked_levels"] = max(self.save_data["unlocked_levels"], unlock)

    @staticmethod
    def place(index):
        """(tab, number within the tab) for a level's position in the file."""
        for tab, (_, first, end) in enumerate(PAGES):
            if first <= index < end:
                return tab, index - first + 1
        return 0, index + 1

    @staticmethod
    def page_name(tab):
        return PAGES[tab][0]

    def save_game(self):
        try:
            with open(SAVE_FILE, "w") as f:
                json.dump(self.save_data, f, indent=2)
        except OSError:
            self.toast("Couldn't save progress")

    # --- Level lifecycle -----------------------------------------------------
    def load_level(self, index, custom=None):
        """Start a fresh attempt: full lives, zero time."""
        if custom is None and not 0 <= index < len(self.levels):
            self.state = "SELECT"
            return
        self.level = custom if custom is not None else self.levels[index]
        self.level_index = -1 if custom is not None else index
        if self.level_index >= 0:          # "All levels" returns to this card
            self.page, number = self.place(index)
            self.sub = (number - 1) // PER_SCREEN
        self.lives = self.level.get("lives", 3)
        self.level_time = 0
        self.changes = 0
        self.deaths_here = 0
        self.spawn()
        self.assist_reset()
        self.dark_reset()

    def spawn(self):
        """Put the ball back at the start. Lives and time carry over."""
        data = self.level
        self.world = World(data)
        self.space = self.world.space
        gx, gy = data["gravity_start"]
        self.gravity_angle = math.atan2(gy, gx) if gx or gy else None
        self.gesture_from = self.gravity_angle
        self.gesture_counted = False
        self.stick_held = False
        self.key_settle = 0
        self.walls = [pygame.Rect(w) for w in data["walls"]]
        self.hazards = [pygame.Rect(h) for h in data.get("hazards", [])]
        self.balls = self.world.balls
        self.run = []          # this run's path, kept as the ghost if it is the fastest
        self.record_reset()
        self.run_frames = 0
        self.trails = [[] for _ in self.balls]
        self.particles = []
        self.squash = [[0.0, 0.0] for _ in self.balls]     # amount, angle of the hit
        self.hit_wait = [0] * len(self.balls)
        self.shake = 0.0
        self.ready = True      # frozen until the player releases the ball
        self.shattered = set()
        self.death_timer = 0
        self.held = None
        self.state = "PLAYING"

    def set_gravity(self, name):
        dx, dy = ARROWS[name]
        self.aim(math.atan2(dy, dx))

    def aim(self, angle, new_gesture=True):
        """Point gravity at any angle (radians, 0 is right, clockwise on screen).

        One touch, drag or key press counts as one gravity change. A drag that
        swings more than 100 degrees past its last count counts again.
        """
        if self.state != "PLAYING" or self.death_timer or self.watch:
            return
        quarter = math.pi / 2
        nearest = round(angle / quarter) * quarter
        if angle_gap(angle, nearest) <= SNAP:
            angle = nearest
        before = self.changes
        if new_gesture:
            self.gesture_from = self.gravity_angle
            self.gesture_counted = False
        limit = math.radians(100 if self.gesture_counted else 20)
        if self.gesture_from is None or angle_gap(angle, self.gesture_from) >= limit:
            self.changes += 1
            self.gesture_from = angle
            self.gesture_counted = True
        if self.changes > before:
            self.sounds.gravity(angle)
        self.space.gravity = (round(math.cos(angle) * GRAVITY, 6),
                              round(math.sin(angle) * GRAVITY, 6))
        self.gravity_angle = angle
        self.ready = False

    def aim_stick(self, pos, new_gesture):
        dx, dy = pos[0] - STICK_CENTER[0], pos[1] - STICK_CENTER[1]
        if math.hypot(dx, dy) >= STICK_DEAD:
            self.aim(math.atan2(dy, dx), new_gesture)

    def held_arrows(self):
        keys = pygame.key.get_pressed()
        x = keys[pygame.K_RIGHT] - keys[pygame.K_LEFT]
        y = keys[pygame.K_DOWN] - keys[pygame.K_UP]
        return x, y

    def press_arrow(self, name):
        """Two arrows held together give a diagonal."""
        x, y = self.held_arrows()
        dx, dy = ARROWS[name]
        joined = (x and not dx) or (y and not dy)
        self.key_settle = 0
        self.aim(math.atan2(dy or y, dx or x), new_gesture=not joined)

    def release(self):
        if self.state == "PLAYING" and not self.death_timer:
            self.ready = False

    def change_air(self, amount):
        if self.watch:
            return
        air = damping_to_air(self.space.damping) + amount
        self.space.damping = air_to_damping(min(1.0, max(0.0, air)))

    def tick(self):
        """Advance one frame of play."""
        for p in self.particles[:]:
            p.update()
            if p.life <= 0:
                self.particles.remove(p)
        if self.death_timer:
            self.death_timer -= 1
            if not self.death_timer:
                if self.lives > 0 and self.checkpoint:
                    self.return_to_checkpoint()
                elif self.lives > 0:
                    self.spawn()
                else:
                    self.state = "LOST"
            return
        if self.watch_armed:
            self.watch_armed -= 1
        if self.watch:
            self.watch_tick()
            return
        self.dark_tick()
        if self.ready:
            return
        before = [tuple(body.velocity) for body in self.balls]
        events = self.world.step()
        self.level_time += 1
        self.run_frames += 1
        if self.run_frames % 2 == 0:
            self.run.append([[round(x), round(y)] for x, y in (b.position for b in self.balls)])
        for body, trail in zip(self.balls, self.trails):
            trail.append(tuple(body.position))
            del trail[:-18]
        self.record_step(events)
        self.touch_lamps()
        if "dead" in events:
            self.die()
            self.shake = 9.0
            return
        self.impacts(before, events)
        if "break" in events:
            self.shards()
            self.shake = max(self.shake, 6.0)
        for event in ("splash", "break", "bounce", "portal", "gem", "dock", "switch"):
            if event in events:
                self.sounds.play(event)
        if "won" in events:
            self.sounds.play("goal")
            self.win()
        else:
            self.check_flags()

    def impacts(self, before, events):
        """Squash, dust, shake and thud for balls that just hit something.

        This only reads the physics, so levels and ghosts play exactly as before.
        """
        hardest = 0
        for i, body in enumerate(self.balls):
            self.squash[i][0] *= 0.72
            self.hit_wait[i] = max(0, self.hit_wait[i] - 1)
            if self.world.docked[i]:
                continue
            dx = body.velocity.x - before[i][0]
            dy = body.velocity.y - before[i][1]
            hit = math.hypot(dx, dy)
            if hit < HIT_SOFT or self.hit_wait[i]:
                continue
            self.hit_wait[i] = 6
            hardest = max(hardest, hit)
            nx, ny = dx / hit, dy / hit          # away from the thing that was hit
            self.squash[i] = [min(0.36, hit / 2000), math.atan2(ny, nx)]
            if hit > HIT_DUST:
                x = body.position.x - nx * BALL_RADIUS
                y = body.position.y - ny * BALL_RADIUS
                for _ in range(min(12, int(hit / 70))):
                    along = random.uniform(-3, 3)
                    out = random.uniform(0.3, 1.6)
                    self.particles.append(Particle(x, y, -ny * along + nx * out,
                                                   nx * along + ny * out,
                                                   mix(BALL_COLORS[i], TEXT, 0.5), 20, 3))
            if hit > HIT_SHAKE:
                self.shake = max(self.shake, min(7.0, 2 + (hit - HIT_SHAKE) / 110))
        if hardest and "bounce" not in events:   # pads already make their own sound
            self.sounds.thud(min(1.0, (hardest - HIT_SOFT) / 600))

    def draw_mirrored(self, surface, pos):
        """A hole in the middle marks a ball that falls the opposite way."""
        center = (int(pos[0]), int(pos[1]))
        pygame.draw.circle(surface, INK, center, 7)
        pygame.draw.circle(surface, (244, 245, 255), center, 7, 2)

    def draw_squashed(self, surface, pos, squash, color, skin=None, turn=0.0):
        """A ball flattened against whatever it just hit."""
        amount, angle = squash
        if amount < 0.04:
            self.draw_player(surface, pos, color, skin, turn)
            return
        size = BALL_RADIUS * 2 + 4
        ball = pygame.Surface((size, size), pygame.SRCALPHA)
        self.draw_player(ball, (size // 2, size // 2), color, skin, turn)
        turned = pygame.transform.rotate(ball, math.degrees(angle))   # hit axis to x
        w, h = turned.get_size()
        flat = pygame.transform.smoothscale(
            turned, (max(1, round(w * (1 - amount))), round(h * (1 + amount * 0.6))))
        shape = pygame.transform.rotate(flat, -math.degrees(angle))
        centre = (pos[0] - math.cos(angle) * BALL_RADIUS * amount,    # stay touching
                  pos[1] - math.sin(angle) * BALL_RADIUS * amount)
        surface.blit(shape, shape.get_rect(center=(round(centre[0]), round(centre[1]))))

    def shards(self):
        """Glass pieces fly from any pane broken this frame."""
        for n, rect in enumerate(self.world.glass):
            if self.world.broken[n] and n not in self.shattered:
                self.shattered.add(n)
                x, y, w, h = rect
                for _ in range(36):
                    self.particles.append(Particle(
                        random.uniform(x, x + w), random.uniform(y, y + h),
                        random.uniform(-4, 4), random.uniform(-4, 4), (190, 235, 255), 35, 4))

    def die(self):
        self.sounds.play("death")
        for i in self.world.active():
            x, y = self.balls[i].position
            for _ in range(28):
                a, s = random.uniform(0, math.tau), random.uniform(2, 8)
                self.particles.append(Particle(x, y, math.cos(a) * s, math.sin(a) * s,
                                               random.choice((skins.colour(self.skin()) if len(self.balls) == 1 else BALL_COLORS[i],
                                                              CORAL)), 40, 6))
        self.lives -= 1
        self.deaths_here += 1
        self.death_timer = 45
        self.save_data["total_deaths"] += 1
        self.save_game()

    def win(self):
        score = max(100, 10000 - self.level_time * 2)
        par = self.level.get("par") if self.level_index >= 0 else self.cleared_par(self.level)
        stars = 1 + (self.deaths_here == 0) + (par is None or self.changes <= par)
        self.result = {"score": score, "stars": stars, "best": False,
                       "gems": sum(self.world.collected)}
        if self.level_index >= 0:
            key = str(self.level["level_id"])
            save = self.save_data
            coins = self.coins()
            had = self.star_total()
            closed = [n for n in range(len(PAGES)) if not self.tab_open(n)]
            if score > save["level_scores"].get(key, 0):
                save["level_scores"][key] = score
                self.result["best"] = True
            save["level_stars"][key] = max(stars, save["level_stars"].get(key, 0))
            if self.world.gems:
                gems = save.setdefault("level_gems", {})
                gems[key] = max(self.result["gems"], gems.get(key, 0))
            if self.level_index < CAMPAIGN:
                unlock = min(CAMPAIGN, self.level_index + 2)
                save["unlocked_levels"] = max(save["unlocked_levels"], unlock)
            self.result["coins"] = self.coins() - coins
            self.result["opened"] = [PAGES[n][0] for n in closed if self.tab_open(n)]
            self.result["opened"] += [f"{skins.SKINS[skins.KEYS.index(k)][1]} skin" for k in skins.KEYS
                                      if had < skins.cost(k) <= self.star_total()]
            self.keep_ghost(key)
            save["total_time"] += self.level_time / FPS
            self.save_game()
        elif self.custom_slot is None:      # a developer test play
            self.dev_keep_run()
        else:
            self.mark_cleared()
            self.keep_recording()
            self.keep_ghost(str(self.level["level_id"]))
        self.state = "WON"
        self.win_frame = self.frame
        colors = (AMBER, MINT, CORAL, TEXT, (108, 196, 255), (224, 140, 255))
        self.confetti = [[random.uniform(250, 580), random.uniform(-60, 60) + 120,
                          random.uniform(-3, 3), random.uniform(-6, -1), random.choice(colors),
                          random.randint(70, 130)] for _ in range(26 * self.result["stars"])]

    @staticmethod
    def layout_id(level):
        """Changes whenever the level does, so old ghosts are not replayed on new walls."""
        keys = ("start_pos", "gravity_start", "damping_start", "goal_rect", "goals",
                "together", "walls", "hazards", "switches", "zones")
        # Newer elements only count when used, so older ghosts and records stay valid.
        extra = [[k, level[k]] for k in ("fans", "pads", "portals", "gems", "crates", "glass", "movers",
                                        "saws", "weights", "magnets",
                                        "water", "bars", "pendulums", "mirrored") if level.get(k)]
        text = json.dumps([level.get(k) for k in keys] + extra)
        return hashlib.md5(text.encode()).hexdigest()[:10]

    def ghost(self):
        ghost = self.ghosts.get(str(self.level["level_id"]))
        if ghost and ghost["layout"] == self.layout_id(self.level):
            return ghost
        return None

    def keep_ghost(self, key):
        old = self.ghost()
        if old and old["frames"] <= self.run_frames:
            return
        self.ghosts[key] = {"layout": self.layout_id(self.level),
                            "frames": self.run_frames, "path": self.run}
        try:
            with open(GHOST_FILE, "w") as f:
                json.dump(self.ghosts, f, separators=(",", ":"))
        except OSError:
            self.toast("Couldn't save the ghost run")

    def toggle(self, key):
        """Flip a saved on/off setting."""
        self.save_data[key] = not self.save_data.get(key, False)
        self.sounds.muted = self.save_data.get("muted", False)
        self.sounds.music_on = self.save_data.get("music", True)
        self.save_game()

    def is_open(self, index):
        if UNLOCK_ALL or DEVELOPER_MODE:
            return True
        return (self.tab_open(self.place(index)[0])
                and (index >= CAMPAIGN or index < self.save_data["unlocked_levels"]))

    def coins(self):
        """Stars plus gems across the built-in levels. Coins are never spent."""
        scores, stars = self.save_data["level_scores"], self.save_data["level_stars"]
        gems = self.save_data.get("level_gems", {})
        total = 0
        for level in self.levels:
            key = str(level["level_id"])
            total += stars.get(key, 1 if key in scores else 0) + gems.get(key, 0)
        return total

    def tab_open(self, tab):
        name, first, end = PAGES[tab]
        if UNLOCK_ALL or DEVELOPER_MODE or self.coins() >= TAB_COST.get(name, 0):
            return True
        # Anyone who already cleared a level here keeps the tab.
        return any(str(level["level_id"]) in self.save_data["level_scores"]
                   for level in self.levels[first:end])

    def restart(self):
        custom = self.level if self.level_index == -1 else None
        self.load_level(self.level_index, custom)

    def exit_label(self):
        if self.level_index >= 0:
            return "All levels"
        return "Back to editor" if self.custom_from == "EDITOR" else "My levels"

    def leave_level(self):
        self.go("EDITOR" if self.level_index < 0 and self.custom_from == "EDITOR" else "SELECT")

    def next_level(self):
        following = self.level_index + 1
        if 0 <= self.level_index and following < len(self.levels) and self.is_open(following):
            self.load_level(following)
            return
        if 0 <= self.level_index and following < len(self.levels):
            self.show_tab(self.place(following)[0])     # show what it takes to open
        self.go("SELECT")

    def go(self, state):
        if state in ("MENU", "SELECT", "STATS") and self.state in ("PLAYING", "PAUSED", "WON", "LOST"):
            self.message_timer = 0
        self.state = state
        self.held = None
        self.stick_held = False

    def toast(self, text):
        self.message, self.message_timer = text, 120

    def continue_index(self):
        return min(self.save_data["unlocked_levels"], CAMPAIGN, len(self.levels)) - 1

    # --- Drawing helpers -----------------------------------------------------
    def font(self, size, weight="Regular"):
        key = (size, weight)
        if key not in self.fonts:
            path = os.path.join(HERE, "assets", f"Poppins-{weight}.ttf")
            if os.path.exists(path):
                self.fonts[key] = pygame.font.Font(path, size)
            else:
                self.fonts[key] = pygame.font.Font(None, int(size * 1.35))
        return self.fonts[key]

    def text(self, value, size, color=TEXT, weight="Regular", surface=None, **where):
        surf = self.font(size, weight).render(str(value), True, color)
        rect = surf.get_rect(**where)
        (surface or self.screen).blit(surf, rect)
        return rect

    @staticmethod
    def make_gradient(size, top, bottom):
        surf = pygame.Surface(size)
        for y in range(size[1]):
            pygame.draw.line(surf, mix(top, bottom, y / size[1]), (0, y), (size[0], y))
        return surf

    def button(self, rect, label, action, primary=False, active=False, size=18, icon=None):
        rect = pygame.Rect(rect)
        hover = not self.touching and rect.collidepoint(pygame.mouse.get_pos())
        down = (self.pressed is not None and self.pressed[0] == tuple(rect)
                and self.pressed[1] == self.state and self.frame - self.pressed[2] < 9)
        if primary or active:
            face, ink = (mix(AMBER, TEXT, 0.25) if hover else AMBER), INK
        else:
            face, ink = (PANEL_HI if hover else PANEL), TEXT
        pygame.draw.rect(self.screen, mix(face, (0, 0, 0), 0.35), rect.move(0, 4), border_radius=14)
        top = rect.move(0, 3) if down else rect
        pygame.draw.rect(self.screen, mix(face, TEXT, 0.18) if down else face, top, border_radius=14)
        if label:
            shift = 12 if icon else 0
            placed = self.text(label, size, ink, "Medium", center=(top.centerx + shift, top.centery))
            if icon:
                self.icon(icon, (placed.left - 16, top.centery), ink)
        self.hot.append((rect, action))
        return ink

    def icon(self, name, center, color):
        x, y = center
        if name == "pause":
            for dx in (-6, 2):
                pygame.draw.rect(self.screen, color, (x + dx, y - 7, 4, 14), border_radius=2)
        elif name == "restart":
            pygame.draw.arc(self.screen, color, (x - 8, y - 8, 16, 16), 1.2, 6.0, 3)
            pygame.draw.polygon(self.screen, color, ((x + 3, y - 10), (x + 10, y - 5), (x + 2, y - 2)))

    def arrow(self, center, direction, color, size=12):
        cx, cy = center
        dx, dy = ARROWS[direction]
        tip = (cx + dx * size, cy + dy * size)
        left = (cx - dx * size * 0.6 - dy * size, cy - dy * size * 0.6 + dx * size)
        right = (cx - dx * size * 0.6 + dy * size, cy - dy * size * 0.6 - dx * size)
        pygame.draw.polygon(self.screen, color, (tip, left, right))

    def star(self, center, radius, filled, surface=None):
        cx, cy = center
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            r = radius if i % 2 == 0 else radius * 0.48
            pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
        pygame.draw.polygon(surface or self.screen, AMBER if filled else PANEL_HI, pts)

    def draw_ball(self, surface, pos, radius=BALL_RADIUS, color=AMBER):
        x, y = int(pos[0]), int(pos[1])
        pygame.draw.circle(surface, mix(color, (70, 30, 60), 0.45), (x, y), radius)
        pygame.draw.circle(surface, color, (x - 1, y - 1), radius - 2)
        pygame.draw.circle(surface, mix(color, (255, 255, 255), 0.65), (x - radius // 3, y - radius // 3),
                           max(2, radius // 4))

    def draw_player(self, surface, pos, color, skin=None, turn=0.0, radius=BALL_RADIUS):
        """The chosen skin, or a plain ball in this colour."""
        if skin and skin != "sunny":
            skins.draw(surface, skin, pos, radius, turn)
        else:
            self.draw_ball(surface, pos, radius, color)

    def draw_motes(self, surface, gravity, air):
        """Dust in the air shows the current laws: it falls with gravity, slows in thick air."""
        gx, gy = gravity
        length = math.hypot(gx, gy)
        ux, uy = (gx / length, gy / length) if length else (0, 0)
        speed = 3.2 - 2.7 * air
        color = mix(FIELD_TOP, MUTED, 0.3 + 0.35 * air)
        for m in self.motes:
            m[0] = (m[0] + (ux * speed or math.sin(self.frame / 90 + m[1]) * 0.15) * m[2]) % 800
            m[1] = (m[1] + (uy * speed or math.cos(self.frame / 90 + m[0]) * 0.15) * m[2]) % 600
            tail = 9 * (1 - air) * m[2]
            if tail > 2 and length:
                pygame.draw.line(surface, color, (m[0], m[1]), (m[0] - ux * tail, m[1] - uy * tail), 2)
            else:
                pygame.draw.circle(surface, color, (int(m[0]), int(m[1])), 1 + int(air * 1.5))

    def draw_walls(self, surface, walls):
        for r in walls:
            pygame.draw.rect(surface, (22, 24, 62), r.move(4, 6), border_radius=6)
        for r in walls:
            pygame.draw.rect(surface, WALL_EDGE, r, border_radius=6)
            pygame.draw.rect(surface, WALL, r.inflate(-4, -4), border_radius=4)

    def draw_hazards(self, surface, hazards):
        pulse = (math.sin(self.frame / 12) + 1) / 2
        for r in hazards:
            pygame.draw.rect(surface, mix(FIELD_BOTTOM, CORAL, 0.25 + 0.2 * pulse),
                             r.inflate(6, 6), border_radius=5)
            pygame.draw.rect(surface, mix(CORAL_DARK, CORAL, pulse), r)
            old = surface.get_clip()
            surface.set_clip(r.clip(old))
            shift = (self.frame // 4) % 16
            for x in range(r.left - r.height - 16, r.right, 16):
                pygame.draw.line(surface, CORAL_DARK, (x + shift, r.bottom),
                                 (x + shift + r.height, r.top), 5)
            surface.set_clip(old)

    def draw_goal(self, surface, r, color=MINT):
        pygame.draw.rect(surface, mix(FIELD_TOP, color, 0.18), r, border_radius=12)
        pygame.draw.rect(surface, color, r, 3, border_radius=12)
        reach = min(r.width, r.height) / 2 - 6
        for i in range(3):
            t = (self.frame / 90 + i / 3) % 1
            radius = int(reach * (1 - t))
            if radius > 2:
                pygame.draw.circle(surface, mix(FIELD_TOP, color, 0.3 + 0.7 * t), r.center, radius, 2)

    def goal_list(self, level):
        """(rect, color) pairs: matching colors when each ball has its own goal."""
        if level.get("goals"):
            return [(pygame.Rect(g), BALL_COLORS[i]) for i, g in enumerate(level["goals"])]
        return [(pygame.Rect(level["goal_rect"]), MINT)]

    def draw_zones(self, surface, zones):
        for z in zones:
            r = pygame.Rect(z)
            pygame.draw.rect(surface, mix(FIELD_BOTTOM, (120, 90, 220), 0.45), r, border_radius=16)
            pygame.draw.rect(surface, (170, 140, 255), r, 2, border_radius=16)
            for i in range(r.w * r.h // 3500):
                x = r.x + 8 + (i * 73) % max(1, r.w - 16)
                y = r.y + 8 + (i * 131) % max(1, r.h - 16)
                bob = math.sin(self.frame / 30 + i) * 4
                pygame.draw.circle(surface, (196, 176, 255), (x, int(y + bob)), 2)
            self.text("No gravity", 14, (196, 176, 255), "Medium", surface, center=r.center)

    def draw_fans(self, surface, fans):
        for fan in fans:
            r, (dx, dy) = pygame.Rect(fan["rect"]), fan["dir"]
            pygame.draw.rect(surface, mix(FIELD_BOTTOM, (90, 220, 240), 0.22), r, border_radius=10)
            pygame.draw.rect(surface, (90, 220, 240), r, 2, border_radius=10)
            old = surface.get_clip()
            surface.set_clip(r.clip(old))
            shift = (self.frame * 2) % 50
            color = (150, 235, 245)
            for x in range(r.left - 50, r.right + 50, 50):
                for y in range(r.top - 50, r.bottom + 50, 50):
                    cx, cy = x + 25 + dx * shift, y + 25 + dy * shift
                    pygame.draw.lines(surface, color, False,
                                      ((cx - dx * 7 - dy * 9, cy - dy * 7 + dx * 9),
                                       (cx + dx * 4, cy + dy * 4),
                                       (cx - dx * 7 + dy * 9, cy - dy * 7 - dx * 9)), 2)
            surface.set_clip(old)

    def draw_pads(self, surface, pads):
        lime = (170, 240, 100)
        for pad in pads:
            r, (dx, dy) = pygame.Rect(pad["rect"]), pad["dir"]
            pygame.draw.rect(surface, mix(lime, FIELD_BOTTOM, 0.45), r, border_radius=8)
            pygame.draw.rect(surface, lime, r, 3, border_radius=8)
            lift = 3 + 3 * math.sin(self.frame / 8)
            long = r.w if dy else r.h
            for k in range(max(1, long // 40)):
                offset = (k + 0.5) * long / max(1, long // 40) - long / 2
                cx = r.centerx + abs(dy) * offset + dx * (14 + lift)
                cy = r.centery + abs(dx) * offset + dy * (14 + lift)
                pygame.draw.lines(surface, lime, False,
                                  ((cx - dy * 8 - dx * 6, cy + dx * 8 - dy * 6), (cx, cy),
                                   (cx + dy * 8 - dx * 6, cy - dx * 8 - dy * 6)), 3)

    def draw_portals(self, surface, portals):
        colors = [(255, 150, 210), (120, 255, 220), (255, 230, 110)]
        for n, portal in enumerate(portals):
            color = colors[n % len(colors)]
            for x, y in (portal["a"], portal["b"]):
                pygame.draw.circle(surface, mix(INK, color, 0.2), (x, y), PORTAL_RADIUS)
                pygame.draw.circle(surface, color, (x, y), PORTAL_RADIUS, 3)
                for k in range(3):
                    a = self.frame / 14 + k * math.tau / 3
                    pygame.draw.line(surface, color,
                                     (x + math.cos(a) * 6, y + math.sin(a) * 6),
                                     (x + math.cos(a + 0.9) * 18, y + math.sin(a + 0.9) * 18), 3)

    def draw_crate(self, surface, x, y, size, angle=0.0):
        half = size / 2
        c, s = math.cos(angle), math.sin(angle)
        points = [(x + dx * c - dy * s, y + dx * s + dy * c)
                  for dx, dy in ((-half, -half), (half, -half), (half, half), (-half, half))]
        pygame.draw.polygon(surface, (184, 128, 82), points)
        pygame.draw.line(surface, (130, 84, 56), points[0], points[2], 4)
        pygame.draw.line(surface, (130, 84, 56), points[1], points[3], 4)
        pygame.draw.polygon(surface, (226, 176, 120), points, 4)

    def draw_glass(self, surface, panes, broken):
        for n, pane in enumerate(panes):
            r = pygame.Rect(pane)
            if n < len(broken) and broken[n]:
                pygame.draw.rect(surface, mix(FIELD_TOP, (190, 235, 255), 0.25), r, 1)
                continue
            pygame.draw.rect(surface, mix(FIELD_TOP, (170, 225, 255), 0.5), r)
            pygame.draw.rect(surface, (210, 245, 255), r, 2)
            old = surface.get_clip()
            surface.set_clip(r.clip(old))
            for k in range(0, r.w + r.h, 34):
                pygame.draw.line(surface, (235, 252, 255), (r.x + k, r.y), (r.x + k - 16, r.y + 16), 2)
            surface.set_clip(old)

    def draw_movers(self, surface, movers, rects):
        """rects: where each platform is now."""
        for mover, rect in zip(movers, rects):
            x, y, w, h = mover["rect"]
            start = (x + w // 2, y + h // 2)
            end = (mover["to"][0] + w // 2, mover["to"][1] + h // 2)
            pygame.draw.line(surface, mix(FIELD_TOP, AMBER, 0.35), start, end, 3)
            pygame.draw.circle(surface, mix(FIELD_TOP, AMBER, 0.6), end, 5)
            pygame.draw.rect(surface, WALL_EDGE, rect, border_radius=6)
            pygame.draw.rect(surface, AMBER, rect, 3, border_radius=6)

    def draw_water(self, surface, pools):
        for pool in pools:
            r = pygame.Rect(pool)
            layer = pygame.Surface(r.size, pygame.SRCALPHA)
            layer.fill((60, 150, 255, 80))
            for row in range(8, r.h, 34):
                points = [(x, row + math.sin((x + self.frame * 1.5 + row * 3) / 14) * 4)
                          for x in range(0, r.w + 8, 8)]
                pygame.draw.lines(layer, (170, 215, 255, 110), False, points, 2)
            surface.blit(layer, r.topleft)
            pygame.draw.line(surface, (150, 205, 255), r.topleft, (r.right - 1, r.top), 3)

    def draw_magnets(self, surface, magnets):
        for magnet in magnets:
            x, y = magnet["pos"]
            pulls = magnet["push"] > 0
            color = (255, 110, 130) if pulls else (110, 185, 255)
            radius = magnet["radius"]
            pygame.draw.circle(surface, mix(FIELD_TOP, color, 0.3), (x, y), radius, 1)
            for k in range(3):       # rings run inwards to pull, outwards to push
                t = (self.frame / 70 + k / 3) % 1
                size = radius * ((1 - t) if pulls else t)
                if size > 16:
                    pygame.draw.circle(surface, mix(FIELD_TOP, color, 0.45), (x, y), int(size), 2)
            pygame.draw.circle(surface, color, (x, y), 15)
            pygame.draw.circle(surface, INK, (x, y), 15, 2)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):   # arrows in or out
                tip, base = (4, 11) if pulls else (12, 5)
                pygame.draw.polygon(surface, INK, [
                    (x + dx * tip, y + dy * tip),
                    (x + dx * base - dy * 5, y + dy * base + dx * 5),
                    (x + dx * base + dy * 5, y + dy * base - dx * 5)])

    def draw_bars(self, surface, bars, angles):
        for bar, turned in zip(bars, angles):
            corners = bar_corners(bar, turned)
            gate = bar["kind"] == "gate"
            color = (196, 160, 255) if gate else (240, 200, 130)
            pygame.draw.polygon(surface, color, corners)
            pygame.draw.polygon(surface, mix(color, INK, 0.35), corners, 2)
            x, y = bar["pivot"]
            pygame.draw.circle(surface, INK, (x, y), 7)
            pygame.draw.circle(surface, TEXT, (x, y), 3)

    def draw_pendulums(self, surface, pendulums, bobs):
        for swing, (x, y) in zip(pendulums, bobs):
            pivot = swing["pivot"]
            pygame.draw.line(surface, WALL_EDGE, pivot, (x, y), 4)
            pygame.draw.circle(surface, INK, pivot, 8)
            pygame.draw.circle(surface, WALL_EDGE, pivot, 8, 2)
            spikes = []
            for k in range(16):
                a = k * math.tau / 16
                r = BOB_RADIUS + 4 if k % 2 == 0 else BOB_RADIUS - 4
                spikes.append((x + math.cos(a) * r, y + math.sin(a) * r))
            pygame.draw.polygon(surface, CORAL, spikes)
            pygame.draw.circle(surface, CORAL_DARK, (int(x), int(y)), 9)

    def draw_saws(self, surface, saws, positions):
        for saw, (x, y) in zip(saws, positions):
            pygame.draw.line(surface, mix(FIELD_TOP, CORAL, 0.35), saw["a"], saw["b"], 3)
            spin = self.frame / 6
            teeth = []
            for k in range(20):
                a = spin + k * math.tau / 20
                r = SAW_RADIUS if k % 2 else SAW_RADIUS * 0.68
                teeth.append((x + math.cos(a) * r, y + math.sin(a) * r))
            pygame.draw.polygon(surface, CORAL, teeth)
            pygame.draw.circle(surface, CORAL_DARK, (int(x), int(y)), 8)

    def draw_weight(self, surface, pos, kind):
        x, y = int(pos[0]), int(pos[1])
        if kind == "heavy":          # thick dark band
            pygame.draw.circle(surface, INK, (x, y), BALL_RADIUS, 4)
            pygame.draw.circle(surface, INK, (x, y), 5)
        elif kind == "light":        # hollow, like a bubble
            pygame.draw.circle(surface, mix(FIELD_TOP, TEXT, 0.15), (x, y), BALL_RADIUS - 5)
            pygame.draw.circle(surface, TEXT, (x, y), BALL_RADIUS + 2, 2)

    def draw_gem(self, surface, x, y, size=GEM_RADIUS, filled=True):
        squash = 0.55 + 0.45 * abs(math.sin(self.frame / 25 + x))
        w = size * (squash if filled else 1)
        points = ((x, y - size), (x + w, y), (x, y + size), (x - w, y))
        pygame.draw.polygon(surface, (130, 240, 255) if filled else PANEL_HI, points)
        if filled:
            pygame.draw.polygon(surface, TEXT, points, 2)

    def draw_switches(self, surface, switches, opened):
        colors = [(255, 160, 90), (120, 230, 140), (240, 120, 200), (240, 230, 100)]
        for i, switch in enumerate(switches):
            color = colors[i % len(colors)]
            door, plate = pygame.Rect(switch["door"]), pygame.Rect(switch["plate"])
            if opened[i]:
                pygame.draw.rect(surface, mix(FIELD_TOP, color, 0.5), door, 2, border_radius=5)
            else:
                pygame.draw.rect(surface, mix(color, FIELD_BOTTOM, 0.15), door, border_radius=5)
                pygame.draw.rect(surface, color, door, 3, border_radius=5)
            pygame.draw.rect(surface, mix(FIELD_TOP, color, 0.75 if opened[i] else 0.35),
                             plate, border_radius=6)
            pygame.draw.rect(surface, color, plate, 3, border_radius=6)
            if switch.get("hold"):
                pygame.draw.circle(surface, color, plate.center, min(plate.size) // 4, 2)

    # --- Screens -------------------------------------------------------------
    def demo_reset(self):
        self.demo = [620.0, 350.0, 3.0, 0.0]
        self.demo_dir = "down"

    def draw_menu(self):
        box = pygame.Rect(480, 150, 480, 440)
        self.screen.blit(pygame.transform.smoothscale(self.field_bg, box.size), box)
        # A ball in a box, with gravity turning every couple of seconds.
        if self.frame % 110 == 0:
            self.demo_dir = random.choice([d for d in ARROWS if d != self.demo_dir])
        d = self.demo
        gx, gy = ARROWS[self.demo_dir]
        d[2] = (d[2] + gx * 0.35) * 0.992
        d[3] = (d[3] + gy * 0.35) * 0.992
        d[0] += d[2]
        d[1] += d[3]
        for axis, low, high in ((0, box.left + 24, box.right - 24), (1, box.top + 24, box.bottom - 24)):
            if not low <= d[axis] <= high:
                d[axis] = min(high, max(low, d[axis]))
                d[axis + 2] *= -0.75
        pygame.draw.rect(self.screen, WALL_EDGE, box, 4, border_radius=16)
        gx, gy = ARROWS[self.demo_dir]
        for k in range(3):                      # three chevrons drifting the way it falls
            t = ((self.frame / 50 + k / 3) % 1)
            px = box.centerx + gx * (t - 0.5) * 150
            py = box.centery + gy * (t - 0.5) * 150
            color = mix(FIELD_TOP, TEXT, 0.3 * math.sin(t * math.pi))
            pygame.draw.lines(self.screen, color, False,
                              [(px - gx * 16 - gy * 30, py - gy * 16 + gx * 30), (px + gx * 10, py + gy * 10),
                               (px - gx * 16 + gy * 30, py - gy * 16 - gx * 30)], 7)
        self.draw_player(self.screen, d[:2], AMBER, self.skin(), d[0] / 24, 24)

        self.text("Gravity", 72, TEXT, "Bold", topleft=(64, 92))
        self.text("Puzzle", 72, TEXT, "Bold", topleft=(64, 170))
        self.text("Don't move the ball. Change the world.", 17, MUTED, topleft=(68, 268))
        have = self.coins()
        goal = next(((name, TAB_COST[name]) for n, (name, _, _) in enumerate(PAGES)
                     if name in TAB_COST and not self.tab_open(n)), None)
        if goal:
            self.text(f"{have} coins. {goal[1] - have} more opens {goal[0]}.", 15, AMBER, "Medium",
                      topleft=(68, 300))
            self.meter((68, 326, 300, 6), have / goal[1], AMBER)
        else:
            self.text(f"Coins: {have}", 16, AMBER, "Bold", topleft=(68, 306))
        next_up = self.continue_index()
        self.button((68, 342, 300, 62), f"Play level {self.place(next_up)[1]}",
                    lambda: self.load_level(next_up), primary=True, size=22)
        self.button((68, 424, 300, 50), "All levels", lambda: self.go("SELECT"))
        self.button((68, 490, 300, 50), "Level editor", lambda: self.go("EDITOR"))
        self.button((68, 556, 144, 50), "Ball skins", lambda: self.go("SKINS"))
        self.button((224, 556, 144, 50), "Stats", lambda: self.go("STATS"))
        self.button((68, 622, 96, 50), "Music: " + ("on" if self.save_data["music"] else "off"),
                    lambda: self.toggle("music"), size=13)
        self.button((170, 622, 96, 50), "Sound: " + ("off" if self.save_data["muted"] else "on"),
                    lambda: self.toggle("muted"), size=13)
        self.button((272, 622, 96, 50), "Quit", self.quit, size=13)

    def meter(self, rect, share, color):
        rect = pygame.Rect(rect)
        pygame.draw.rect(self.screen, PANEL, rect, border_radius=rect.h // 2)
        if share > 0:
            rect.w = max(rect.h, int(rect.w * min(1, share)))
            pygame.draw.rect(self.screen, color, rect, border_radius=rect.h // 2)

    def quit(self):
        self.running = False

    def draw_thumbnail(self, level, rect):
        pygame.draw.rect(self.screen, FIELD_BOTTOM, rect, border_radius=4)
        sx, sy = rect.width / 800, rect.height / 600

        def scaled(r):
            return pygame.Rect(rect.x + r[0] * sx, rect.y + r[1] * sy,
                               max(2, r[2] * sx), max(2, r[3] * sy))
        if level.get("dark"):                   # don't give a dark level away
            pygame.draw.rect(self.screen, (4, 5, 18), rect, border_radius=4)
            for r, color in self.goal_list(level):
                pygame.draw.rect(self.screen, color, scaled(r))
            for i, (x, y) in enumerate(as_balls(level["start_pos"])):
                pygame.draw.circle(self.screen, BALL_COLORS[i],
                                   (rect.x + int(x * sx), rect.y + int(y * sy)), 3)
            return
        for z in level.get("zones", []):
            pygame.draw.rect(self.screen, (110, 88, 200), scaled(z))
        for fan in level.get("fans", []):
            pygame.draw.rect(self.screen, (60, 140, 170), scaled(fan["rect"]))
        for r in level.get("water", []):
            pygame.draw.rect(self.screen, (60, 120, 220), scaled(r))
        for magnet in level.get("magnets", []):
            x, y = magnet["pos"]
            pygame.draw.circle(self.screen, CORAL if magnet["push"] > 0 else (110, 185, 255),
                               (rect.x + int(x * sx), rect.y + int(y * sy)), 3)
        for r in level["walls"]:
            pygame.draw.rect(self.screen, WALL_EDGE, scaled(r))
        for bar in level.get("bars", []):
            pygame.draw.polygon(self.screen, (196, 160, 255),
                                [(rect.x + x * sx, rect.y + y * sy) for x, y in bar_corners(bar)])
        for swing in level.get("pendulums", []):
            x, y = bob_start(swing)
            px, py = swing["pivot"]
            end = (rect.x + int(x * sx), rect.y + int(y * sy))
            pygame.draw.line(self.screen, WALL_EDGE, (rect.x + px * sx, rect.y + py * sy), end)
            pygame.draw.circle(self.screen, CORAL, end, 3)
        for r in level.get("glass", []):
            pygame.draw.rect(self.screen, (190, 235, 255), scaled(r))
        for m in level.get("movers", []):
            pygame.draw.rect(self.screen, AMBER, scaled(m["rect"]))
        for x, y, size in level.get("crates", []):
            pygame.draw.rect(self.screen, (200, 145, 95), scaled((x - size / 2, y - size / 2, size, size)))
        for saw in level.get("saws", []):
            pygame.draw.circle(self.screen, CORAL, (rect.x + int(saw["a"][0] * sx),
                                                    rect.y + int(saw["a"][1] * sy)), 3)
        for pad in level.get("pads", []):
            pygame.draw.rect(self.screen, (170, 240, 100), scaled(pad["rect"]))
        for portal in level.get("portals", []):
            for x, y in (portal["a"], portal["b"]):
                pygame.draw.circle(self.screen, (255, 150, 210),
                                   (rect.x + int(x * sx), rect.y + int(y * sy)), 3)
        for switch in level.get("switches", []):
            pygame.draw.rect(self.screen, (255, 160, 90), scaled(switch["door"]))
            pygame.draw.rect(self.screen, (255, 160, 90), scaled(switch["plate"]), 1)
        for r in level.get("hazards", []):
            pygame.draw.rect(self.screen, CORAL, scaled(r))
        for r, color in self.goal_list(level):
            pygame.draw.rect(self.screen, color, scaled(r))
        for i, (x, y) in enumerate(as_balls(level["start_pos"])):
            pygame.draw.circle(self.screen, BALL_COLORS[i],
                               (rect.x + int(x * sx), rect.y + int(y * sy)), 3)

    def draw_select(self):
        self.button((872, 24, 112, 42), "Back", lambda: self.go("MENU"))
        labels = [name for name, _, _ in PAGES] + ["My levels"]
        for page, label in enumerate(labels):
            self.button((24 + page * 105, 24, 101, 42), label,
                        lambda p=page: self.show_tab(p), active=self.page == page, size=15)
        for page, (name, _, _) in enumerate(PAGES):
            if not self.tab_open(page):
                self.padlock(24 + page * 105 + 88, 21)
        self.text(f"Coins: {self.coins()}", 17, AMBER, "Bold", midleft=(40, 666))
        mouse = pygame.mouse.get_pos()
        if self.page == len(PAGES):
            self.draw_my_levels()
            return
        if not self.tab_open(self.page):
            self.draw_locked_tab()
            return
        _, first, end = PAGES[self.page]
        end = min(end, len(self.levels))
        screens = max(1, (end - first + PER_SCREEN - 1) // PER_SCREEN)
        self.sub = max(0, min(self.sub, screens - 1))
        start = first + self.sub * PER_SCREEN
        for i in range(start, min(end, start + PER_SCREEN)):
            level, slot = self.levels[i], i - start
            card = pygame.Rect(40 + (slot % 4) * 240, 80 + (slot // 4) * 112, 224, 100)
            open_ = self.is_open(i)
            face = PANEL_HI if open_ and not self.touching and card.collidepoint(mouse) else PANEL
            pygame.draw.rect(self.screen, face if open_ else mix(INK, PANEL, 0.45), card, border_radius=12)
            tier = TIERS.get(level.get("difficulty"), MUTED)
            pygame.draw.rect(self.screen, tier if open_ else mix(INK, tier, 0.35),
                             (card.x, card.y + 14, 5, card.height - 28), border_radius=3)
            self.text(i - first + 1, 26, TEXT if open_ else MUTED, "Bold",
                      topleft=(card.x + 16, card.y + 8))
            self.text(level["name"], 13, TEXT if open_ else MUTED, "Medium",
                      topleft=(card.x + 16, card.y + 45))
            if open_:
                stars = self.save_data["level_stars"].get(str(level["level_id"]), 0)
                for s in range(3):
                    self.star((card.x + 25 + s * 22, card.y + 78), 9, s < stars)
                if level.get("gems"):
                    got = self.save_data.get("level_gems", {}).get(str(level["level_id"]), 0)
                    for k in range(len(level["gems"])):
                        self.draw_gem(self.screen, card.x + 94 + k * 13, card.y + 78, 6, k < got)
                self.draw_thumbnail(level, pygame.Rect(card.right - 92, card.y + 10, 82, 62))
                self.hot.append((card, lambda i=i: self.load_level(i)))
            else:
                self.padlock(card.x + 24, card.y + 74)
            if open_ and i < CAMPAIGN and i == self.continue_index():
                pygame.draw.rect(self.screen, AMBER, card, 2, border_radius=12)
            self.text(level.get("difficulty", "").capitalize(), 11, tier if open_ else MUTED,
                      bottomright=(card.right - 10, card.bottom - 7))

        scores = self.save_data["level_scores"]
        done = sum(str(level["level_id"]) in scores for level in self.levels[first:end])
        self.text(f"{done} of {end - first} cleared", 15, MUTED, midright=(984, 656))
        self.meter((844, 672, 140, 6), done / max(1, end - first), MINT)
        if screens > 1:
            self.button((300, 646, 120, 40), "Previous",
                        lambda: setattr(self, "sub", (self.sub - 1) % screens), size=15)
            low, high = start - first + 1, min(end, start + PER_SCREEN) - first
            self.text(f"{low}-{high} of {end - first}", 15, center=(W // 2, 666))
            self.button((604, 646, 120, 40), "Next",
                        lambda: setattr(self, "sub", (self.sub + 1) % screens), size=15)

    def padlock(self, x, y):
        pygame.draw.rect(self.screen, AMBER, (x - 6, y, 12, 10), border_radius=2)
        pygame.draw.arc(self.screen, AMBER, (x - 4, y - 7, 9, 13), 0, math.pi, 2)

    def draw_locked_tab(self):
        name = PAGES[self.page][0]
        need, have = TAB_COST[name], self.coins()
        box = pygame.Rect(0, 0, 560, 340)
        box.center = (W // 2, 340)
        pygame.draw.rect(self.screen, PANEL, box, border_radius=22)
        self.text(f"{name} is locked", 34, TEXT, "Bold", midtop=(box.centerx, box.top + 34))
        self.text(f"{have} of {need} coins", 24, AMBER, "Bold", midtop=(box.centerx, box.top + 104))
        bar = pygame.Rect(box.left + 60, box.top + 152, box.width - 120, 18)
        pygame.draw.rect(self.screen, INK, bar, border_radius=9)
        if have:
            pygame.draw.rect(self.screen, AMBER, (bar.x, bar.y, bar.width * min(have, need) // need, 18),
                             border_radius=9)
        self.text("Every star and every gem is 1 coin.", 15, TEXT,
                  midtop=(box.centerx, box.top + 192))
        self.text("Replay levels to win the stars you missed.", 15, MUTED,
                  midtop=(box.centerx, box.top + 220))
        self.button((box.centerx - 110, box.bottom - 70, 220, 46), "Go to Levels",
                    lambda: self.show_tab(0), primary=True)

    def show_tab(self, page):
        self.page, self.sub = page, 0

    def draw_my_levels(self):
        mouse = pygame.mouse.get_pos()
        slots = sorted(self.my_levels) + [None]          # None is the "new level" card
        pages = (len(slots) + CARDS - 1) // CARDS
        self.my_page = max(0, min(self.my_page, pages - 1))
        for i, slot in enumerate(slots[self.my_page * CARDS:(self.my_page + 1) * CARDS]):
            card = pygame.Rect(40 + (i % 4) * 240, 100 + (i // 4) * 190, 224, 170)
            hover = card.collidepoint(mouse)
            pygame.draw.rect(self.screen, PANEL_HI if hover else PANEL, card, border_radius=12)
            if slot is None:
                self.text("+", 54, AMBER, "Medium", center=(card.centerx, card.centery - 16))
                self.text("New level", 16, TEXT, "Medium", center=(card.centerx, card.centery + 36))
                self.hot.append((card, self.create_level))
                continue
            level = self.my_levels[slot]
            self.text(f"My level {slot}", 16, TEXT, "Medium", topleft=(card.x + 14, card.y + 10))
            self.draw_thumbnail(level, pygame.Rect(card.x + 14, card.y + 40, 128, 96))
            self.hot.append((card, lambda n=slot: self.play_mine(n, "SELECT")))
            done = self.cleared_par(level) is not None
            self.text("Cleared" if done else "Not cleared yet", 12, MINT if done else MUTED,
                      topleft=(card.x + 14, card.y + 144))
            self.button((card.right - 70, card.y + 132, 60, 30), "Edit",
                        lambda n=slot: (self.open_slot(n), self.go("EDITOR")), size=13)
        self.text("Tap a level to play it. Edit changes or deletes it.", 14, MUTED, midtop=(W // 2, 490))
        if pages > 1:
            self.button((300, 540, 120, 44), "Previous",
                        lambda: setattr(self, "my_page", (self.my_page - 1) % pages), size=15)
            self.text(f"Page {self.my_page + 1} of {pages}", 15, center=(W // 2, 562))
            self.button((604, 540, 120, 44), "Next",
                        lambda: setattr(self, "my_page", (self.my_page + 1) % pages), size=15)

    def create_level(self):
        self.open_slot(self.free_slot())
        self.autosave()
        self.go("EDITOR")

    def draw_stats(self):
        self.text("Stats", 40, TEXT, "Bold", topleft=(64, 40))
        self.button((872, 40, 112, 42), "Back", lambda: self.go("MENU"))
        save = self.save_data
        minutes, seconds = divmod(int(save["total_time"]), 60)
        rows = [("Levels cleared", f"{len(save['level_scores'])} of {len(self.levels)}"),
                ("Stars", f"{sum(save['level_stars'].values())} of {len(self.levels) * 3}"),
                ("Time in cleared runs", f"{minutes}m {seconds:02d}s"),
                ("Deaths", save["total_deaths"]),
                ("Coins", self.coins())]
        for i, (label, value) in enumerate(rows):
            y = 150 + i * 90
            pygame.draw.rect(self.screen, PANEL, (64, y, 400, 72), border_radius=14)
            self.text(label, 18, MUTED, midleft=(88, y + 36))
            self.text(value, 28, TEXT, "Bold", midright=(440, y + 36))
        for i, (name, first, end) in enumerate(PAGES):
            y = 150 + i * 63
            levels = self.levels[first:end]
            done = sum(str(level["level_id"]) in save["level_scores"] for level in levels)
            self.text(name, 17, TEXT, "Medium", topleft=(520, y))
            self.text(f"{done} of {len(levels)}", 15, MUTED, topright=(960, y + 2))
            self.meter((520, y + 32, 440, 10), done / max(1, len(levels)), MINT)

    def draw_field(self):
        f = self.field
        f.blit(self.field_bg, (0, 0))
        self.draw_motes(f, self.space.gravity, damping_to_air(self.space.damping))
        self.draw_zones(f, self.level.get("zones", []))
        self.draw_fans(f, self.world.fans)
        self.draw_water(f, self.world.water)
        self.draw_magnets(f, self.world.magnets)
        for rect, color in self.goal_list(self.level):
            self.draw_goal(f, rect, color)
        self.draw_walls(f, self.walls)
        self.draw_bars(f, [b for _, _, b in self.world.bars],
                       [body.angle for body, _, _ in self.world.bars])
        self.draw_glass(f, self.world.glass, self.world.broken)
        self.draw_movers(f, [m for _, _, m in self.world.movers],
                         [pygame.Rect(body.position.x - m["rect"][2] / 2,
                                      body.position.y - m["rect"][3] / 2, m["rect"][2], m["rect"][3])
                          for body, _, m in self.world.movers])
        self.draw_switches(f, self.world.switches, self.world.open)
        self.draw_hazards(f, self.hazards)
        self.draw_pads(f, self.world.pads)
        self.draw_portals(f, self.world.portals)
        for (x, y), taken in zip(self.world.gems, self.world.collected):
            if not taken:
                self.draw_gem(f, x, y)
        pygame.draw.rect(f, WALL_EDGE, (0, 0, 800, 600), 10)
        for body, _, size in self.world.crates:
            self.draw_crate(f, body.position.x, body.position.y, size, body.angle)
        self.draw_saws(f, self.world.saws, saw_positions(self.level, self.world.ticks))
        self.draw_pendulums(f, [p for _, _, p in self.world.pendulums],
                            [tuple(body.position) for body, _, _ in self.world.pendulums])
        self.draw_flags(f)
        ghost = self.ghost()
        if ghost and not self.ready and not self.watch and self.save_data["ghost_on"]:
            step = self.run_frames // 2
            if step < len(ghost["path"]):
                layer = pygame.Surface((800, 600), pygame.SRCALPHA)
                for i, (x, y) in enumerate(ghost["path"][step]):
                    pygame.draw.circle(layer, (*BALL_COLORS[i], 70), (x, y), BALL_RADIUS)
                    pygame.draw.circle(layer, (*TEXT, 130), (x, y), BALL_RADIUS, 2)
                f.blit(layer, (0, 0))
        if not self.death_timer:
            skin = self.skin() if len(self.balls) == 1 else None
            for i, (body, trail) in enumerate(zip(self.balls, self.trails)):
                color = skins.colour(skin) if skin else BALL_COLORS[i]
                if self.world.docked[i]:
                    self.draw_player(f, body.position, color, skin, body.angle, 11)
                    continue
                for k, (x, y) in enumerate(trail):
                    t = (k + 1) / len(trail)
                    pygame.draw.circle(f, mix(FIELD_TOP, color, t * 0.6), (int(x), int(y)),
                                       max(1, int(BALL_RADIUS * t * 0.7)))
                self.draw_squashed(f, body.position, self.squash[i], color, skin, body.angle)
                self.draw_weight(f, body.position, self.world.weights[i])
                if self.world.mirrored[i]:
                    self.draw_mirrored(f, body.position)
                if self.ready and self.gravity_angle is not None:
                    dx, dy = math.cos(self.gravity_angle), math.sin(self.gravity_angle)
                    if self.world.mirrored[i]:
                        dx, dy = -dx, -dy
                    for k in range(1, 4):
                        x, y = body.position
                        pygame.draw.circle(f, color, (int(x + dx * (18 + k * 12)),
                                                      int(y + dy * (18 + k * 12))), 4 - k // 2)
        for p in self.particles:
            p.draw(f)
        self.draw_lamps(f, self.level.get("lamps", []), self.lit)
        if self.is_dark():
            self.draw_darkness(f)
            pygame.draw.rect(f, WALL_EDGE, (0, 0, 800, 600), 10)
        self.draw_hints(f)
        x, y = FIELD.topleft
        if self.state == "PLAYING" and self.shake > 0.5 and self.save_data["shake"]:
            x += round(random.uniform(-self.shake, self.shake))
            y += round(random.uniform(-self.shake, self.shake))
        self.screen.blit(f, (x, y))

    def draw_playing(self):
        level = self.level
        self.draw_field()
        number = "" if self.level_index == -1 else f"{self.place(self.level_index)[1]}. "
        title = self.text(number + level["name"], 30, TEXT, "Bold", midleft=(16, 40))
        for n, taken in enumerate(self.world.collected):
            self.draw_gem(self.screen, title.right + 22 + n * 24, 40, 10, taken)
        for i in range(level.get("lives", 3)):
            center = (486 + i * 24, 42)
            if i < self.lives:
                self.draw_player(self.screen, center, AMBER, self.skin(), radius=9)
            else:
                pygame.draw.circle(self.screen, PANEL_HI, center, 9, 2)
        self.text("Lives", 12, MUTED, midbottom=(486 + (level.get("lives", 3) - 1) * 12, 28))
        par = level.get("par") if self.level_index >= 0 else self.cleared_par(level)
        for x, label, value in ((664, "Gravity changes", f"{self.changes} / {par}" if par else self.changes),
                                (776, "Time", f"{self.level_time / FPS:.1f}s")):
            self.text(label, 12, MUTED, midbottom=(x, 28))
            color = CORAL if label != "Time" and par and self.changes > par else TEXT
            self.text(value, 22, color, "Medium", midtop=(x, 30))

        live = self.state == "PLAYING"
        start = len(self.hot)
        self.button((840, 18, 168, 44), "Pause", lambda: self.go("PAUSED"), icon="pause")
        self.text("Gravity", 14, MUTED, midbottom=(STICK_CENTER[0], STICK_CENTER[1] - STICK_RADIUS - 4))
        self.draw_stick()
        air = damping_to_air(self.space.damping)
        self.text("Air thickness", 14, MUTED, midtop=(924, 256))
        self.text(f"{round(air * 100)}%", 28, TEXT, "Bold", midtop=(924, 278))
        meter = pygame.Rect(850, 330, 148, 14)
        pygame.draw.rect(self.screen, PANEL, meter, border_radius=7)
        if air > 0.01:
            pygame.draw.rect(self.screen, MINT, (meter.x, meter.y, meter.w * air, meter.h), border_radius=7)
        self.button((840, 358, 78, 40), "Less", "thinner")
        self.button((930, 358, 78, 40), "More", "thicker")
        if self.watch:
            self.button((840, 198, 168, 40), "Stop watching", self.restart, primary=True, size=15)
        elif self.route():
            self.button((840, 198, 78, 40), "Hint", self.show_hint, size=14)
            self.button((930, 198, 78, 40), "Watch", self.ask_watch, size=14)
        self.button((840, 86, 168, 46), "Restart level", self.restart, size=16, icon="restart")
        self.button((840, 144, 78, 42), "Sound" if not self.save_data.get("muted") else "Muted",
                    lambda: self.toggle("muted"), size=13)
        self.button((930, 144, 78, 42), "Ghost", lambda: self.toggle("ghost_on"),
                    active=self.save_data["ghost_on"] and self.ghost() is not None, size=13)
        self.text("Drag or arrows: gravity", 12, MUTED, midtop=(924, 620))
        self.text("W / S: air", 12, MUTED, midtop=(924, 640))
        self.text("R: restart, Esc: pause", 12, MUTED, midtop=(924, 660))
        if not live:
            del self.hot[start:]

        if live and self.ready:
            lines = self.wrap(level.get("hint", ""), 15, 520) if level.get("hint") else []
            if self.preview_left:
                lines.append(f"Memorise it: lights out in {math.ceil(self.preview_left / FPS)}")
            lines.append("Choose a direction to begin, or press Space")
            pill = pygame.Rect(0, 0, 560, 24 * len(lines) + 22)
            # Sit wherever the message hides the fewest balls and goals.
            important = [pygame.Rect(FIELD.x + x - 20, FIELD.y + y - 20, 40, 40)
                         for x, y in as_balls(level["start_pos"])]
            important += [rect.move(FIELD.topleft) for rect, _ in self.goal_list(level)]
            important += [pygame.Rect(s['plate']).move(FIELD.topleft)
                          for s in level.get('switches', [])]
            spots = [FIELD.bottom - 18 - pill.h, FIELD.top + 18,
                     FIELD.centery - pill.h // 2, FIELD.top + 390, FIELD.top + 120]
            important += [pygame.Rect(z).move(FIELD.topleft) for z in level.get('zones', [])]
            important += [pygame.Rect(h).move(FIELD.topleft) for h in level.get('hazards', [])]
            important += [pygame.Rect(x - 24, y - 24, 48, 48).move(FIELD.topleft)
                          for p in level.get('portals', []) for x, y in (p['a'], p['b'])]
            important += [pygame.Rect(x - 14, y - 14, 28, 28).move(FIELD.topleft)
                          for x, y in level.get('gems', [])]
            important += [pygame.Rect(p['rect']).move(FIELD.topleft) for p in level.get('pads', [])]
            important += [pygame.Rect(x - s / 2, y - s / 2, s, s).move(FIELD.topleft)
                          for x, y, s in level.get('crates', [])]
            important += [pygame.Rect(r).move(FIELD.topleft) for r in level.get('glass', [])]
            important += [pygame.Rect(f['rect']).move(FIELD.topleft) for f in level.get('fans', [])]
            important += [pygame.Rect(s['a'][0] - 22, s['a'][1] - 22, 44, 44).move(FIELD.topleft)
                          for s in level.get('saws', [])]
            important += [pygame.Rect(m['rect']).move(FIELD.topleft) for m in level.get('movers', [])]
            important += [pygame.Rect(r).move(FIELD.topleft) for r in level.get('water', [])]
            important += [pygame.Rect(m['pos'][0] - 20, m['pos'][1] - 20, 40, 40).move(FIELD.topleft)
                          for m in level.get('magnets', [])]
            for bar in level.get('bars', []):
                xs, ys = zip(*bar_corners(bar))
                important.append(pygame.Rect(min(xs), min(ys), max(xs) - min(xs),
                                             max(ys) - min(ys)).move(FIELD.topleft))
            for swing in level.get('pendulums', []):
                x, y = bob_start(swing)
                important.append(pygame.Rect(x - 20, y - 20, 40, 40).move(FIELD.topleft))
            pill.centerx = FIELD.centerx
            pill.y = min(spots, key=lambda y: len(
                pygame.Rect(pill.x, y, pill.w, pill.h).collidelistall(important)))
            pygame.draw.rect(self.screen, INK, pill, border_radius=20)
            pygame.draw.rect(self.screen, PANEL_HI, pill, 2, border_radius=20)
            for n, line in enumerate(lines):
                last = n == len(lines) - 1
                self.text(line, 13 if last else 15, MUTED if last else TEXT,
                          center=(pill.centerx, pill.y + 23 + n * 24))
            self.hot.append((pill, self.release))
        if live and self.death_timer:
            label = "Out of lives" if self.lives <= 0 else f"{self.lives} {'life' if self.lives == 1 else 'lives'} left"
            self.text(label, 40, CORAL, "Bold", center=FIELD.center)

    def draw_stick(self):
        cx, cy = STICK_CENTER
        pygame.draw.circle(self.screen, mix(PANEL, (0, 0, 0), 0.35), (cx, cy + 4), STICK_RADIUS)
        pygame.draw.circle(self.screen, PANEL, STICK_CENTER, STICK_RADIUS)
        pygame.draw.circle(self.screen, PANEL_HI, STICK_CENTER, STICK_RADIUS, 2)
        for name, (dx, dy) in ARROWS.items():
            self.arrow((cx + dx * 66, cy + dy * 66), name, MUTED, 8)
        knob = STICK_CENTER
        if self.gravity_angle is not None:
            knob = (cx + math.cos(self.gravity_angle) * 40, cy + math.sin(self.gravity_angle) * 40)
            pygame.draw.line(self.screen, PANEL_HI, STICK_CENTER, knob, 14)
        pygame.draw.circle(self.screen, PANEL_HI, STICK_CENTER, 8)
        self.draw_player(self.screen, knob, AMBER, self.skin(), radius=30 if self.stick_held else 26)

    def wrap(self, text, size, width):
        lines, line = [], ""
        for word in text.split():
            trial = f"{line} {word}".strip()
            if line and self.font(size).size(trial)[0] > width:
                lines.append(line)
                line = word
            else:
                line = trial
        return lines + [line]

    def draw_overlay(self):
        shade = pygame.Surface(FIELD.size, pygame.SRCALPHA)
        shade.fill((*INK, 190))
        self.screen.blit(shade, FIELD)
        editable = DEVELOPER_MODE and self.level_index >= 0
        tall = (576 if editable else 514) if self.state == "PAUSED" else 390
        card = pygame.Rect(0, 0, 420, tall)
        card.center = FIELD.center
        pygame.draw.rect(self.screen, INK, card, border_radius=22)
        pygame.draw.rect(self.screen, PANEL_HI, card, 2, border_radius=22)
        cx, top = card.centerx, card.top

        def choice(row, label, action, primary=False):
            self.button((cx - 130, top + 188 + row * 62, 260, 48), label, action, primary=primary)

        if self.state == "PAUSED":
            self.text("Paused", 36, TEXT, "Bold", midtop=(cx, top + 26))
            number = "" if self.level_index == -1 else f"{self.place(self.level_index)[1]}. "
            self.text(number + self.level["name"], 16, MUTED, midtop=(cx, top + 80))
            for dx, label, value in ((-110, "Lives", self.lives), (0, "Gravity changes", self.changes),
                                     (110, "Time", f"{self.level_time / FPS:.1f}s")):
                self.text(value, 24, TEXT, "Bold", midtop=(cx + dx, top + 112))
                self.text(label, 12, MUTED, midtop=(cx + dx, top + 146))
            choice(0, "Resume", lambda: self.go("PLAYING"), True)
            choice(1, "Restart level", self.restart)
            choice(2, self.exit_label(), self.leave_level)
            choice(3, "Screen shake: " + ("on" if self.save_data["shake"] else "off"),
                   lambda: self.toggle("shake"))
            choice(4, "Music: " + ("on" if self.save_data["music"] else "off"),
                   lambda: self.toggle("music"))
            if editable:
                choice(5, "Edit level", self.dev_open)
        elif self.state == "LOST":
            self.text("Out of lives", 36, CORAL, "Bold", midtop=(cx, top + 60))
            self.text("The level restarts with full lives.", 15, MUTED, midtop=(cx, top + 118))
            choice(0, "Try again", self.restart, True)
            choice(1, self.exit_label(), self.leave_level)
        else:
            r = self.result
            self.text("Level cleared", 32, MINT, "Bold", midtop=(cx, top + 18))
            age = self.frame - self.win_frame
            for s in range(3):
                since = age - 10 - s * 14
                earned = s < r["stars"] and since >= 0
                grow = 1 + max(0, 10 - since) * 0.05 if earned else 1
                self.star((cx - 58 + s * 58, top + 98), int(25 * grow), earned)
            best = ", new best" if r["best"] else ""
            if r.get("coins"):
                best += f", +{r['coins']} coin" + ("s" if r["coins"] > 1 else "")
            if self.world.gems:
                best += f", gems {r['gems']} of {len(self.world.gems)}"
            self.text(f"Score {r['score']}{best}", 17, TEXT, "Medium", midtop=(cx, top + 130))
            if r.get("opened"):
                self.text(" and ".join(r["opened"]) + " unlocked!", 17, AMBER, "Bold",
                          midtop=(cx, top + 156))
            else:
                self.text("Stars: clear it, lose no life, stay within par", 12, MUTED,
                          midtop=(cx, top + 158))
            if self.level_index >= 0:
                last = self.level_index == len(self.levels) - 1
                choice(0, "All levels" if last else "Next level", self.next_level, True)
                choice(1, "Play again", self.restart)
                if not last:
                    choice(2, "All levels", lambda: self.go("SELECT"))
            else:
                choice(0, self.exit_label(), self.leave_level, True)
                choice(1, "Play again", self.restart)

    # --- Main loop -----------------------------------------------------------
    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                # A close signal left over from the last run can arrive at launch.
                if self.frame < 30:
                    self.log("ignored a close request during startup")
                    continue
                self.running = False
                return          # the window is gone, so touch nothing else
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.touching = bool(getattr(event, "touch", False))
                # A new touch ends any earlier one whose release never arrived.
                self.held = None
                self.stick_held = False
                if self.state == "PLAYING" and math.dist(event.pos, STICK_CENTER) <= STICK_RADIUS:
                    self.stick_held = True
                    self.aim_stick(event.pos, True)
                    continue
                for rect, action in reversed(self.hot):
                    if rect.collidepoint(event.pos):
                        if isinstance(action, str):
                            self.held = action
                        else:
                            self.pressed = (tuple(rect), self.state, self.frame)
                            if self.state != "EDITOR" and rect.w < 400:
                                self.sounds.play("tap")
                            action()
                        self.hot = []
                        break
                else:
                    if self.state == "EDITOR":
                        self.editor_press(event.pos)
            elif event.type == pygame.MOUSEMOTION and self.stick_held:
                self.aim_stick(event.pos, False)
            elif event.type == pygame.MOUSEMOTION and self.state == "EDITOR":
                self.editor_move(event.pos)
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self.held = None
                self.stick_held = False
                if self.state == "EDITOR":
                    self.editor_release(event.pos)
            elif event.type == pygame.KEYDOWN:
                self.handle_key(event.key)
            elif event.type == pygame.KEYUP and event.key in KEY_DIRS:
                # Wait a moment, so letting go of a diagonal keeps the diagonal.
                self.key_settle = 8

    def handle_key(self, key):
        enter = key in (pygame.K_RETURN, pygame.K_SPACE)
        if self.state == "PLAYING":
            if key in KEY_DIRS:
                self.press_arrow(KEY_DIRS[key])
            elif key == pygame.K_SPACE:
                self.release()
            elif key == pygame.K_r:
                self.restart()
            elif key == pygame.K_ESCAPE:
                self.go("PAUSED")
        elif self.state == "PAUSED" and (enter or key == pygame.K_ESCAPE):
            self.go("PLAYING")
        elif self.state == "WON" and enter:
            self.next_level() if self.level_index >= 0 else self.leave_level()
        elif self.state == "LOST" and (enter or key == pygame.K_r):
            self.restart()
        elif self.state == "MENU" and enter:
            self.load_level(self.continue_index())
        elif key == pygame.K_ESCAPE:
            self.go("MENU")

    def update(self):
        self.frame += 1
        if self.frame > 2:         # after the first picture, so start-up looks instant
            self.sounds.update_music()
        if self.message_timer:
            self.message_timer -= 1
        self.shake *= 0.84
        if self.state == "PLAYING":
            keys = pygame.key.get_pressed()
            if keys[pygame.K_w] or self.held == "thicker":
                self.change_air(AIR_STEP)
            if keys[pygame.K_s] or self.held == "thinner":
                self.change_air(-AIR_STEP)
            if self.key_settle:
                self.key_settle -= 1
                x, y = self.held_arrows()
                if not self.key_settle and (x or y):
                    self.aim(math.atan2(y, x), new_gesture=False)
            self.tick()

    def draw(self):
        self.screen.fill(INK)
        self.hot = []
        if self.state in ("PLAYING", "PAUSED", "WON", "LOST"):
            self.draw_playing()
            if self.state != "PLAYING":
                self.draw_overlay()
        else:
            {"MENU": self.draw_menu, "SELECT": self.draw_select,
             "STATS": self.draw_stats, "EDITOR": self.draw_editor, "SKINS": self.draw_skins}[self.state]()
        if self.state == "WON":
            for c in self.confetti:
                if c[5] > 0:
                    c[0] += c[2]
                    c[1] += c[3]
                    c[3] += 0.16
                    c[5] -= 1
                    pygame.draw.rect(self.screen, c[4], (c[0], c[1], 7, 5 + c[5] % 12 // 2))
        screen = "play" if self.state in ("PLAYING", "PAUSED", "WON", "LOST") else self.state
        if screen != self.shown:
            self.fade = 8 if self.shown else 0
            self.shown = screen
        if self.fade:
            veil = pygame.Surface((W, H))
            veil.fill(INK)
            veil.set_alpha(self.fade * 28)
            self.screen.blit(veil, (0, 0))
            self.fade -= 1
        if self.message_timer:
            pill = pygame.Rect(0, 0, 280, 40)
            pill.midbottom = (FIELD.centerx, H - 30)
            pygame.draw.rect(self.screen, INK, pill, border_radius=20)
            self.text(self.message, 15, center=pill.center)

    def log(self, line):
        try:
            with open(LOG_FILE, "a") as f:
                f.write(line + "\n")
        except OSError:
            pass

    def run(self):
        pygame.event.clear()      # drop anything queued by an earlier run
        log = None
        try:
            log = open(LOG_FILE, "a")
        except OSError:
            pass
        try:
            while self.running:
                # If the game stops responding for 5 seconds, record where it is stuck.
                if log and self.frame % 60 == 0:
                    faulthandler.dump_traceback_later(5, file=log)
                started = time.monotonic()
                self.handle_events()
                if not self.running:
                    break
                self.update()
                self.draw()
                pygame.display.flip()
                took = time.monotonic() - started
                if log and took > 0.5:
                    log.write(f"slow frame: {took:.1f}s on {self.state}\n")
                    log.flush()
                self.clock.tick(FPS)
        except Exception:
            if log:
                traceback.print_exc(file=log)
            raise
        finally:
            # Always shut down, so the next run starts from a clean state.
            faulthandler.cancel_dump_traceback_later()
            if log:
                log.close()
            pygame.quit()


if __name__ == "__main__":
    PhysicsGame().run()
