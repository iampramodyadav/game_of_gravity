"""Ball skins. Three are free; one more opens for every 50 stars earned.

To add a skin: put a row in SKINS and, if it has a pattern, a branch in pattern().
"""
import math
import random

import pygame

from world import BALL_RADIUS

STARS_PER_SKIN = 50
# key, name, colour used for the trail and sparks. The first FREE cost nothing.
FREE = 3
SKINS = [
    ("sunny", "Sunny", (255, 200, 87)),
    ("coral", "Coral", (255, 112, 130)),
    ("mint", "Mint", (94, 242, 194)),
    ("tennis", "Tennis", (204, 240, 80)),
    ("football", "Football", (236, 238, 250)),
    ("basket", "Basketball", (242, 138, 56)),
    ("melon", "Watermelon", (250, 92, 104)),
    ("planet", "Planet", (126, 166, 255)),
    ("moon", "Moon", (190, 196, 214)),
    ("lava", "Lava", (255, 110, 40)),
    ("galaxy", "Galaxy", (178, 120, 255)),
]
KEYS = [key for key, _, _ in SKINS]
SIZE = 96                       # patterns are drawn large, then scaled down smoothly


def cost(key):
    return max(0, KEYS.index(key) - FREE + 1) * STARS_PER_SKIN


def colour(key):
    return SKINS[KEYS.index(key)][2]


def pattern(key):
    """The flat face of a skin, SIZE x SIZE, clipped to a circle."""
    s, c, base = SIZE, SIZE // 2, colour(key)
    face = pygame.Surface((s, s), pygame.SRCALPHA)
    face.fill(base)
    circle, line = pygame.draw.circle, pygame.draw.line
    rng = random.Random(KEYS.index(key))
    if key == "tennis":
        for x in (-c // 2, s + c // 2):
            circle(face, (250, 252, 240), (x, c), int(s * 0.72), 8)
    elif key == "football":
        dark = (38, 40, 70)

        def pentagon(x, y, r, turn):
            points = [(x + r * math.cos(turn + k * math.tau / 5),
                       y + r * math.sin(turn + k * math.tau / 5)) for k in range(5)]
            pygame.draw.polygon(face, dark, points)
        pentagon(c, c, 17, -math.pi / 2)
        for k in range(5):
            a = -math.pi / 2 + k * math.tau / 5
            line(face, dark, (c, c), (c + 48 * math.cos(a), c + 48 * math.sin(a)), 4)
            pentagon(c + 45 * math.cos(a), c + 45 * math.sin(a), 13, a + math.pi)
    elif key == "basket":
        dark = (70, 30, 30)
        line(face, dark, (c, 0), (c, s), 6)
        line(face, dark, (0, c), (s, c), 6)
        for x in (-c // 2, s + c // 2):
            circle(face, dark, (x, c), int(s * 0.74), 6)
    elif key == "melon":
        circle(face, (60, 160, 80), (c, c), c)
        circle(face, (224, 245, 200), (c, c), c - 9)
        circle(face, base, (c, c), c - 15)
        for k in range(7):
            a = k * math.tau / 7
            circle(face, (50, 24, 40), (c + 20 * math.cos(a), c + 20 * math.sin(a)), 4)
    elif key == "planet":
        for y, h, shade in ((16, 12, (170, 200, 255)), (40, 8, (84, 118, 214)),
                            (62, 14, (150, 185, 255))):
            pygame.draw.rect(face, shade, (0, y, s, h))
        pygame.draw.ellipse(face, (255, 214, 140), (-14, c - 12, s + 28, 24), 6)
    elif key == "moon":
        for x, y, r in ((30, 32, 13), (64, 26, 7), (60, 62, 17), (26, 66, 8), (76, 48, 6)):
            circle(face, (150, 156, 178), (x, y), r)
            circle(face, (168, 174, 196), (x + 2, y + 2), r - 3)
    elif key == "lava":
        face.fill((70, 24, 30))
        for _ in range(9):
            x, y = rng.randrange(s), rng.randrange(s)
            for _ in range(4):
                nx, ny = x + rng.randrange(-22, 23), y + rng.randrange(-22, 23)
                line(face, base, (x, y), (nx, ny), 7)
                line(face, (255, 214, 90), (x, y), (nx, ny), 3)
                x, y = nx, ny
    elif key == "galaxy":
        face.fill((44, 26, 92))
        for k in range(70):
            r, a = k * 0.62, k * 0.33
            for turn in (0, math.pi):
                circle(face, base, (c + r * math.cos(a + turn), c + r * math.sin(a + turn)),
                       max(2, 7 - k // 12))
        for _ in range(28):
            circle(face, (255, 255, 255), (rng.randrange(s), rng.randrange(s)), rng.choice((1, 1, 2)))
    else:
        circle(face, tuple(min(255, v + 30) for v in base), (c, c), c - 8)
    clip = pygame.Surface((s, s), pygame.SRCALPHA)
    circle(clip, (255, 255, 255, 255), (c, c), c)
    face.blit(clip, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    return face


_cache = {}


def sprite(key, radius, turn):
    """A skin at this size, rolled to the angle `turn` (radians)."""
    step = int(round(math.degrees(turn) / 6)) % 60          # 60 angles is smooth enough
    found = _cache.get((key, radius, step))
    if found is None:
        flat = _cache.get((key, None, None))
        if flat is None:
            flat = _cache[(key, None, None)] = pattern(key)
        big = pygame.transform.rotozoom(flat, -step * 6, 1.0)
        trimmed = pygame.Surface((SIZE, SIZE), pygame.SRCALPHA)
        trimmed.blit(big, big.get_rect(center=(SIZE // 2, SIZE // 2)))
        found = _cache[(key, radius, step)] = pygame.transform.smoothscale(
            trimmed, (radius * 2, radius * 2))
    return found


def draw(surface, key, pos, radius=BALL_RADIUS, turn=0.0):
    x, y = int(pos[0]), int(pos[1])
    surface.blit(sprite(key, radius, turn), (x - radius, y - radius))
    pygame.draw.circle(surface, (40, 24, 56), (x, y), radius, max(1, radius // 10))
    pygame.draw.circle(surface, (255, 255, 255), (x - radius // 3, y - radius // 3),
                       max(2, radius // 6))         # the shine stays put while it rolls


class Skins:
    """Mixed into the game: choosing, unlocking and the skin screen."""

    def star_total(self):
        return sum(self.save_data.get("level_stars", {}).values())

    def skin_open(self, key):
        return self.skins_free or self.star_total() >= cost(key)

    def skin(self):
        key = self.save_data.get("skin", "sunny")
        return key if key in KEYS and self.skin_open(key) else "sunny"

    def choose_skin(self, key):
        if not self.skin_open(key):
            self.toast(f"{cost(key) - self.star_total()} more stars to unlock")
            return
        self.save_data["skin"] = key
        self.save_game()

    def draw_skins(self):
        have, chosen = self.star_total(), self.skin()
        self.text("Ball skins", 30, weight="Bold", midleft=(40, 46))
        self.button((872, 24, 112, 42), "Back", lambda: self.go("MENU"))
        locked = [key for key in KEYS if not self.skin_open(key)]
        if locked:
            nearest = cost(locked[0])
            self.text(f"{have} stars. {nearest - have} more unlocks {SKINS[KEYS.index(locked[0])][1]}.",
                      16, (255, 200, 87), "Medium", midleft=(40, 96))
            self.meter((40, 116, 320, 8), (have - nearest + STARS_PER_SKIN) / STARS_PER_SKIN,
                       (255, 200, 87))
        else:
            self.text(f"{have} stars. Every skin is unlocked.", 16, (255, 200, 87), "Medium",
                      midleft=(40, 96))
        for i, (key, name, _) in enumerate(SKINS):
            card = pygame.Rect(40 + (i % 4) * 240, 144 + (i // 4) * 176, 224, 160)
            open_ = self.skin_open(key)
            self.button(card, "", lambda k=key: self.choose_skin(k))
            if key == chosen:
                pygame.draw.rect(self.screen, (255, 200, 87), card, 3, border_radius=14)
            draw(self.screen, key, (card.centerx, card.y + 60), 36,
                 self.frame / 40 if key == chosen else 0.0)
            if not open_:
                veil = pygame.Surface((76, 76), pygame.SRCALPHA)
                pygame.draw.circle(veil, (20, 22, 56, 180), (38, 38), 37)
                self.screen.blit(veil, (card.centerx - 38, card.y + 22))
                self.padlock(card.centerx, card.y + 60)
            self.text(name, 16, weight="Medium", midtop=(card.centerx, card.y + 106))
            note = "In use" if key == chosen else "Tap to use" if open_ else f"{cost(key)} stars"
            self.text(note, 12, (160, 167, 222), midtop=(card.centerx, card.y + 132))
