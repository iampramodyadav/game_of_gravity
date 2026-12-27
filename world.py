"""The physics rules, with no drawing, so levels can be tested without a screen."""
import pymunk

BALL_RADIUS = 15
FPS = 60


def as_balls(start):
    return start if isinstance(start[0], (list, tuple)) else [start]


def circle_hits(pos, rect, radius=BALL_RADIUS):
    x, y = pos
    left, top, w, h = rect
    dx = x - min(max(x, left), left + w)
    dy = y - min(max(y, top), top + h)
    return dx * dx + dy * dy < radius * radius


def inside(pos, rect):
    x, y = pos
    left, top, w, h = rect
    return left <= x < left + w and top <= y < top + h


class World:
    """One attempt at a level.

    Optional level keys on top of the basics:
      start_pos  a list of [x, y] for several balls
      goals      one goal per ball, in order (otherwise all share goal_rect)
      together   true if every ball must be in the goal at the same moment
      switches   [{"plate": rect, "door": rect, "hold": bool}]
      zones      rects with no gravity inside
    """

    def __init__(self, level):
        self.level = level
        self.space = pymunk.Space()
        self.space.gravity = tuple(level["gravity_start"])
        self.space.damping = level["damping_start"]
        self.hazards = level.get("hazards", [])
        self.zones = level.get("zones", [])
        self.switches = level.get("switches", [])
        self.together = level.get("together", False)
        edges = [(0, 0, 800, 10), (0, 590, 800, 10), (0, 0, 10, 600), (790, 0, 10, 600)]
        for rect in edges + [tuple(r) for r in level["walls"]]:
            self.space.add(*self.block(rect))
        self.doors = [self.block(s["door"]) for s in self.switches]
        for door in self.doors:
            self.space.add(*door)
        self.open = [False] * len(self.switches)
        starts = as_balls(level["start_pos"])
        self.goals = level.get("goals") or [level["goal_rect"]] * len(starts)
        self.balls, self.shapes = [], []
        for x, y in starts:
            body = pymunk.Body(10, pymunk.moment_for_circle(10, 0, BALL_RADIUS))
            body.position = x, y
            shape = pymunk.Circle(body, BALL_RADIUS)
            shape.elasticity, shape.friction = 0.8, 0.5
            self.space.add(body, shape)
            self.balls.append(body)
            self.shapes.append(shape)
        self.docked = [False] * len(starts)

    @staticmethod
    def block(rect):
        x, y, w, h = rect
        body = pymunk.Body(body_type=pymunk.Body.STATIC)
        body.position = (x + w / 2, y + h / 2)
        shape = pymunk.Poly.create_box(body, (w, h))
        shape.elasticity, shape.friction = 0.8, 0.5
        return body, shape

    def active(self):
        return [i for i, done in enumerate(self.docked) if not done]

    def set_open(self, i, value):
        if self.open[i] == value:
            return False
        if value:
            self.space.remove(*self.doors[i])
        else:
            self.space.add(*self.doors[i])
        self.open[i] = value
        return True

    def dock(self, i):
        self.docked[i] = True
        self.space.remove(self.balls[i], self.shapes[i])

    def step(self):
        """Advance one frame. Returns events: "dead", "won", "dock", "switch"."""
        gx, gy = self.space.gravity
        if self.zones:
            for i in self.active():
                body = self.balls[i]
                if any(inside(body.position, z) for z in self.zones):
                    body.apply_force_at_world_point((-gx * body.mass, -gy * body.mass),
                                                    body.position)
        self.space.step(1 / FPS)
        events = []
        live = self.active()
        if any(circle_hits(self.balls[i].position, h) for i in live for h in self.hazards):
            return ["dead"]
        for n, switch in enumerate(self.switches):
            pressed = any(circle_hits(self.balls[i].position, switch["plate"]) for i in live)
            if pressed and self.set_open(n, True):
                events.append("switch")
            elif (not pressed and switch.get("hold") and self.open[n]
                  and not any(circle_hits(self.balls[i].position, switch["door"]) for i in live)):
                self.set_open(n, False)
                events.append("switch")
        arrived = [i for i in live if inside(self.balls[i].position, self.goals[i])]
        if self.together:
            if len(arrived) == len(self.balls):
                events.append("won")
        else:
            for i in arrived:
                self.dock(i)
                events.append("dock")
            if all(self.docked):
                events.append("won")
        return events

    # Snapshots let the level checker branch from any moment.
    def snapshot(self):
        return (tuple((tuple(b.position), tuple(b.velocity), b.angular_velocity)
                      for b in self.balls),
                tuple(self.docked), tuple(self.open), tuple(self.space.gravity))

    def restore(self, snap):
        balls, docked, opened, gravity = snap
        for i, value in enumerate(opened):
            self.set_open(i, value)
        for i, (pos, vel, spin) in enumerate(balls):
            body = self.balls[i]
            if self.docked[i] and not docked[i]:
                self.space.add(body, self.shapes[i])
            elif docked[i] and not self.docked[i]:
                self.space.remove(body, self.shapes[i])
            self.docked[i] = docked[i]
            body.position, body.velocity, body.angular_velocity = pos, vel, spin
            body.force = (0, 0)
        self.space.gravity = gravity
