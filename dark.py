"""Dark levels: you see only what the balls and lit lamps light up. The rest is black.

A level is dark when it has "dark": true. Optional keys:
  preview  seconds the whole level is shown before the first move
  lamps    [[x, y]] switched on for good when a ball touches them
Darkness is drawing only. It changes nothing in world.py.
"""
import pygame

NIGHT = (0, 0, 0, 255)
BALL_LIGHT = 125        # radius of the light a ball carries
LAMP_LIGHT = 320
LAMP_TOUCH = 30
MAX_PREVIEW = 10


def light(radius, centre_alpha, edge=0.4):
    """A soft round hole in the dark. edge is the share of the radius that fades."""
    stamp = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    stamp.fill((255, 255, 255, 255))
    steps = 16
    for n in range(steps + 1):
        t = n / steps                       # 0 at the rim, 1 where it is fully lit
        alpha = int(255 + (centre_alpha - 255) * t)
        pygame.draw.circle(stamp, (255, 255, 255, alpha), (radius, radius),
                           int(radius * (1 - edge * t)))
    return stamp


class Dark:
    """Mixed into the game."""

    def dark_init(self):
        self.lights = {"ball": light(BALL_LIGHT, 0, edge=0.45), "lamp": light(LAMP_LIGHT, 0)}
        self.shade = pygame.Surface((800, 600), pygame.SRCALPHA)
        self.dark_reset()

    def dark_reset(self):
        """A new attempt: put the lamps out and start the preview again."""
        level = getattr(self, "level", None) or {}
        seconds = level.get("preview", 0) if level.get("dark") else 0
        self.preview_left = int(min(seconds, MAX_PREVIEW) * 60)
        self.lit = set()

    def dark_tick(self):
        if not self.ready:
            self.preview_left = 0           # moving ends the preview
        elif self.preview_left:
            self.preview_left -= 1

    def touch_lamps(self):
        for n, (x, y) in enumerate(self.level.get("lamps", [])):
            if n not in self.lit and any(
                    self.balls[i].position.get_distance((x, y)) < LAMP_TOUCH
                    for i in self.world.active()):
                self.lit.add(n)
                self.sounds.play("switch")

    def is_dark(self):
        """Lights come up for the preview, for Watch and when the level ends."""
        return (bool(self.level.get("dark")) and not self.preview_left and not self.watch
                and self.state not in ("WON", "LOST"))

    def draw_lamps(self, surface, lamps, lit=()):
        for n, (x, y) in enumerate(lamps):
            on = n in lit
            if on:
                pygame.draw.circle(surface, (255, 226, 140), (x, y), 15, 2)
            pygame.draw.circle(surface, (255, 226, 140) if on else (120, 112, 150), (x, y), 9)
            pygame.draw.rect(surface, (120, 112, 150), (x - 5, y + 9, 10, 6), border_radius=2)

    def draw_darkness(self, surface):
        def stamp(name, pos):
            image = self.lights[name]
            self.shade.blit(image, image.get_rect(center=(int(pos[0]), int(pos[1]))),
                            special_flags=pygame.BLEND_RGBA_MIN)

        self.shade.fill(NIGHT)
        for body in self.balls:                     # a ball in its goal still glows
            stamp("ball", body.position)
        for n, pos in enumerate(self.level.get("lamps", [])):
            if n in self.lit:
                stamp("lamp", pos)
        surface.blit(self.shade, (0, 0))
