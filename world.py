"""The physics rules, with no drawing, so levels can be tested without a screen."""
import math

import pymunk

BALL_RADIUS = 15
FPS = 60
FAN_PUSH = 1500          # stronger than gravity, so a fan can hold the ball up
PAD_SPEED = 850          # a bounce pad sends the ball off at least this fast
PORTAL_RADIUS = 24
GEM_RADIUS = 14
SAW_RADIUS = 22
FAN_FORCE = FAN_PUSH * 10        # the same push on every ball, so weight matters
# weight: (mass, speed needed to break glass)
WEIGHTS = {"normal": (10, 500), "heavy": (30, 300), "light": (3, 800)}
CRATE_MASS = 6
CRATE_BREAK = 420
MAGNET_FORCE = 24000     # at the centre, fading to nothing at the edge
# share of its weight that water holds up; above 1 it floats
BUOYANCY = {"normal": 0.75, "heavy": 0.3, "light": 1.6, "crate": 1.6}
WATER_DRAG = 3.0
BAR_WIDTH = 14
BOB_RADIUS = 18
BOB_MASS = 8
STATIC_LAYER = 0b10      # bars pass through fixed walls; their swing limit holds them


def slide(a, b, ticks, period):
    """A point gliding from a to b and back, once every `period` seconds."""
    t = (1 - math.cos(math.tau * ticks / (period * FPS))) / 2
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def saw_positions(level, ticks):
    return [slide(s["a"], s["b"], ticks, s["period"]) for s in level.get("saws", [])]


def bar_corners(bar, turned=0.0):
    """The four corners of a seesaw or gate that has turned `turned` radians.

    A seesaw is hinged in its middle; a gate is hinged at one end.
    """
    a = math.radians(bar["angle"]) + turned
    ux, uy = math.cos(a), math.sin(a)
    near = -bar["length"] / 2 if bar["kind"] == "seesaw" else 0
    far = near + bar["length"]
    half = BAR_WIDTH / 2
    px, py = bar["pivot"]
    return [(px + ux * t - uy * side, py + uy * t + ux * side)
            for t, side in ((near, -half), (far, -half), (far, half), (near, half))]


def bob_start(pendulum):
    a = math.radians(pendulum.get("angle", 90))
    x, y = pendulum["pivot"]
    return x + math.cos(a) * pendulum["length"], y + math.sin(a) * pendulum["length"]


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


def opposite_gravity(body, gravity, damping, dt):
    pymunk.Body.update_velocity(body, (-gravity[0], -gravity[1]), damping, dt)


class World:
    """One attempt at a level.

    Optional level keys on top of the basics:
      start_pos  a list of [x, y] for several balls
      goals      one goal per ball, in order (otherwise all share goal_rect)
      together   true if every ball must be in the goal at the same moment
      switches   [{"plate": rect, "door": rect, "hold": bool}]
      zones      rects with no gravity inside
      fans       [{"rect": rect, "dir": [dx, dy]}] wind that pushes balls
      pads       [{"rect": rect, "dir": [dx, dy]}] bounce pads
      portals    [{"a": [x, y], "b": [x, y]}] two-way, speed is kept
      gems       [[x, y]] optional things to collect
      crates     [[x, y, size]] loose boxes (centre and side length)
      glass      rects that shatter when hit fast enough
      movers     [{"rect": rect, "to": [x, y], "period": seconds}] sliding platforms
      saws       [{"a": [x, y], "b": [x, y], "period": seconds}] moving blades
      weights    "normal", "heavy" or "light" for each ball, in order
      magnets    [{"pos": [x, y], "radius": r, "push": 1 pulls, -1 pushes}]
      water      rects that slow things down and hold them up
      bars       [{"kind": "seesaw" or "gate", "pivot": [x, y], "length": n,
                   "angle": degrees, "swing": degrees either way}]
      pendulums  [{"pivot": [x, y], "length": n, "angle": degrees}] spiked swinging ball
      mirrored   true or false for each ball: a mirrored ball is pulled the opposite way
    """

    def __init__(self, level):
        self.level = level
        self.space = pymunk.Space()
        self.space.gravity = tuple(level["gravity_start"])
        self.space.damping = level["damping_start"]
        self.hazards = level.get("hazards", [])
        self.zones = level.get("zones", [])
        self.switches = level.get("switches", [])
        self.fans = level.get("fans", [])
        self.pads = level.get("pads", [])
        self.portals = level.get("portals", [])
        self.gems = level.get("gems", [])
        self.together = level.get("together", False)
        edges = [(0, 0, 800, 10), (0, 590, 800, 10), (0, 0, 10, 600), (790, 0, 10, 600)]
        for rect in edges + [tuple(r) for r in level["walls"]]:
            body, shape = self.block(rect)
            shape.filter = pymunk.ShapeFilter(categories=STATIC_LAYER)
            self.space.add(body, shape)
        self.doors = [self.block(s["door"]) for s in self.switches]
        for door in self.doors:
            self.space.add(*door)
        self.open = [False] * len(self.switches)
        starts = as_balls(level["start_pos"])
        self.goals = level.get("goals") or [level["goal_rect"]] * len(starts)
        self.balls, self.shapes = [], []
        kinds = level.get("weights", [])
        self.weights = [kinds[i] if i < len(kinds) else "normal" for i in range(len(starts))]
        for (x, y), kind in zip(starts, self.weights):
            mass = WEIGHTS[kind][0]
            body = pymunk.Body(mass, pymunk.moment_for_circle(mass, 0, BALL_RADIUS))
            body.position = x, y
            shape = pymunk.Circle(body, BALL_RADIUS)
            shape.elasticity, shape.friction = 0.8, 0.5
            self.space.add(body, shape)
            self.balls.append(body)
            self.shapes.append(shape)
        flips = level.get("mirrored", [])
        self.mirrored = [bool(i < len(flips) and flips[i]) for i in range(len(starts))]
        for body, flipped in zip(self.balls, self.mirrored):
            if flipped:
                body.velocity_func = opposite_gravity
        self.docked = [False] * len(starts)
        self.in_portal = [False] * len(starts)   # must leave a portal before reusing it
        self.collected = [False] * len(self.gems)
        self.ticks = 0          # frames since release; moving things follow this clock
        self.saws = level.get("saws", [])
        self.crates = []
        for x, y, size in level.get("crates", []):
            body = pymunk.Body(CRATE_MASS, pymunk.moment_for_box(CRATE_MASS, (size, size)))
            body.position = x, y
            shape = pymunk.Poly.create_box(body, (size, size))
            shape.elasticity, shape.friction = 0.2, 0.6
            self.space.add(body, shape)
            self.crates.append((body, shape, size))
        self.glass = level.get("glass", [])
        self.panes = [self.block(r) for r in self.glass]
        for pane in self.panes:
            self.space.add(*pane)
        self.broken = [False] * len(self.glass)
        self.movers = []
        for m in level.get("movers", []):
            x, y, w, h = m["rect"]
            body = pymunk.Body(body_type=pymunk.Body.KINEMATIC)
            body.position = (x + w / 2, y + h / 2)
            shape = pymunk.Poly.create_box(body, (w, h))
            shape.elasticity, shape.friction = 0.4, 0.8
            self.space.add(body, shape)
            self.movers.append((body, shape, m))
        self.magnets = level.get("magnets", [])
        self.water = level.get("water", [])
        self.wet = [False] * len(starts)
        self.bars = []
        for bar in level.get("bars", []):
            px, py = bar["pivot"]
            body = pymunk.Body()
            body.position = px, py
            shape = pymunk.Poly(body, [(x - px, y - py) for x, y in bar_corners(bar)])
            shape.mass = 6
            shape.elasticity, shape.friction = 0.3, 0.6
            shape.filter = pymunk.ShapeFilter(mask=pymunk.ShapeFilter.ALL_MASKS() ^ STATIC_LAYER)
            swing = math.radians(bar["swing"])
            self.space.add(body, shape,
                           pymunk.PivotJoint(self.space.static_body, body, (px, py)),
                           pymunk.RotaryLimitJoint(self.space.static_body, body, -swing, swing))
            self.bars.append((body, shape, bar))
        self.pendulums = []
        for swing in level.get("pendulums", []):
            body = pymunk.Body(BOB_MASS, pymunk.moment_for_circle(BOB_MASS, 0, BOB_RADIUS))
            body.position = bob_start(swing)
            shape = pymunk.Circle(body, BOB_RADIUS)
            shape.elasticity, shape.friction = 0.6, 0.3
            self.space.add(body, shape, pymunk.PinJoint(self.space.static_body, body,
                                                        tuple(swing["pivot"]), (0, 0)))
            self.pendulums.append((body, shape, swing))
        # everything that moves freely besides the balls
        self.loose = [c[0] for c in self.crates] + [b[0] for b in self.bars + self.pendulums]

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

    def mover_centre(self, mover, ticks):
        x, y, w, h = mover["rect"]
        px, py = slide((x, y), mover["to"], ticks, mover["period"])
        return px + w / 2, py + h / 2

    def set_broken(self, n, value):
        if self.broken[n] != value:
            if value:
                self.space.remove(*self.panes[n])
            else:
                self.space.add(*self.panes[n])
            self.broken[n] = value

    def shatter(self):
        """Break any pane that is about to be hit hard enough."""
        hitters = [(self.balls[i], BALL_RADIUS, WEIGHTS[self.weights[i]][1]) for i in self.active()]
        hitters += [(body, size / 2, CRATE_BREAK) for body, _, size in self.crates]
        hitters += [(body, BOB_RADIUS, CRATE_BREAK) for body, _, _ in self.pendulums]
        broke = False
        for body, radius, needed in hitters:
            x, y = body.position
            vx, vy = body.velocity
            for n, (left, top, w, h) in enumerate(self.glass):
                if self.broken[n]:
                    continue
                dx = min(max(x, left), left + w) - x
                dy = min(max(y, top), top + h) - y
                gap = math.hypot(dx, dy)
                if not gap:
                    continue
                closing = (vx * dx + vy * dy) / gap
                if closing >= needed and gap - radius <= closing / FPS + 1:
                    self.set_broken(n, True)
                    body.velocity = (vx * 0.75, vy * 0.75)
                    broke = True
        return broke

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
                    mass = -body.mass if self.mirrored[i] else body.mass
                    body.apply_force_at_world_point((-gx * mass, -gy * mass), body.position)
            for body, _, _ in self.crates:
                if any(inside(body.position, z) for z in self.zones):
                    body.apply_force_at_world_point((-gx * body.mass, -gy * body.mass),
                                                    body.position)
        if self.fans:
            for body in [self.balls[i] for i in self.active()] + [c[0] for c in self.crates]:
                for fan in self.fans:
                    if inside(body.position, fan["rect"]):
                        dx, dy = fan["dir"]
                        body.apply_force_at_world_point(
                            (dx * FAN_FORCE, dy * FAN_FORCE), body.position)
        for magnet in self.magnets:
            for body in [self.balls[i] for i in self.active()] + [c[0] for c in self.crates]:
                dx = magnet["pos"][0] - body.position.x
                dy = magnet["pos"][1] - body.position.y
                gap = math.hypot(dx, dy)
                if 1 < gap < magnet["radius"]:
                    pull = magnet["push"] * MAGNET_FORCE * (1 - gap / magnet["radius"]) / gap
                    body.apply_force_at_world_point((dx * pull, dy * pull), body.position)
        events = ["break"] if self.glass and self.shatter() else []
        if self.water:
            floaters = [(self.balls[i], BUOYANCY[self.weights[i]], i) for i in self.active()]
            floaters += [(c[0], BUOYANCY["crate"], None) for c in self.crates]
            for body, lift, i in floaters:
                wet = any(inside(body.position, r) for r in self.water)
                if wet:
                    vx, vy = body.velocity
                    up = -lift if i is not None and self.mirrored[i] else lift
                    body.apply_force_at_world_point(
                        (body.mass * (-gx * up - vx * WATER_DRAG),
                         body.mass * (-gy * up - vy * WATER_DRAG)), body.position)
                if i is not None:
                    if wet and not self.wet[i] and abs(body.velocity) > 120:
                        events.append("splash")
                    self.wet[i] = wet
        self.ticks += 1
        for body, _, mover in self.movers:
            tx, ty = self.mover_centre(mover, self.ticks)
            body.velocity = ((tx - body.position.x) * FPS, (ty - body.position.y) * FPS)
        self.space.step(1 / FPS)
        live = self.active()
        for i in live:
            body = self.balls[i]
            if self.portals:
                self.use_portals(i, events)
            for pad in self.pads:
                if circle_hits(body.position, pad["rect"]):
                    dx, dy = pad["dir"]
                    vx, vy = body.velocity
                    along = vx * dx + vy * dy
                    if along < PAD_SPEED * 0.9:
                        body.velocity = (vx + (PAD_SPEED - along) * dx, vy + (PAD_SPEED - along) * dy)
                        events.append("bounce")
            for n, (x, y) in enumerate(self.gems):
                if not self.collected[n] and body.position.get_distance((x, y)) < BALL_RADIUS + GEM_RADIUS:
                    self.collected[n] = True
                    events.append("gem")
        if any(circle_hits(self.balls[i].position, h) for i in live for h in self.hazards):
            return events + ["dead"]
        if self.saws:
            blades = saw_positions(self.level, self.ticks)
            if any(self.balls[i].position.get_distance(p) < BALL_RADIUS + SAW_RADIUS - 3
                   for i in live for p in blades):
                return events + ["dead"]
        if any(self.balls[i].position.get_distance(body.position) < BALL_RADIUS + BOB_RADIUS - 3
               for i in live for body, _, _ in self.pendulums):
            return events + ["dead"]
        for n, switch in enumerate(self.switches):
            pressed = (any(circle_hits(self.balls[i].position, switch["plate"]) for i in live)
                       or any(circle_hits(body.position, switch["plate"], size / 2)
                              for body, _, size in self.crates))
            if pressed and self.set_open(n, True):
                events.append("switch")
            elif (not pressed and switch.get("hold") and self.open[n]
                  and not any(circle_hits(self.balls[i].position, switch["door"]) for i in live)
                  and not any(circle_hits(body.position, switch["door"], size / 2)
                              for body, _, size in self.crates)):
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

    def use_portals(self, i, events):
        body = self.balls[i]
        for portal in self.portals:
            for here, there in (("a", "b"), ("b", "a")):
                if body.position.get_distance(tuple(portal[here])) < PORTAL_RADIUS:
                    if not self.in_portal[i]:
                        self.in_portal[i] = True
                        body.position = tuple(portal[there])
                        events.append("portal")
                    return
        self.in_portal[i] = False

    # Snapshots let the level checker branch from any moment.
    def snapshot(self):
        return (tuple((tuple(b.position), tuple(b.velocity), b.angular_velocity)
                      for b in self.balls),
                tuple(self.docked), tuple(self.open), tuple(self.space.gravity),
                tuple(self.in_portal), tuple(self.collected), self.ticks, tuple(self.broken),
                tuple((tuple(b.position), tuple(b.velocity), b.angle, b.angular_velocity)
                      for b in self.loose))

    def restore(self, snap):
        balls, docked, opened, gravity, in_portal, collected, ticks, broken, loose = snap
        self.ticks = ticks
        for n, value in enumerate(broken):
            self.set_broken(n, value)
        for body, _, mover in self.movers:
            body.position = self.mover_centre(mover, ticks)
            body.velocity = (0, 0)
            self.space.reindex_shapes_for_body(body)
        for body, (pos, vel, angle, spin) in zip(self.loose, loose):
            body.position, body.velocity, body.angle, body.angular_velocity = pos, vel, angle, spin
            body.force = (0, 0)
            self.space.reindex_shapes_for_body(body)
        self.in_portal, self.collected = list(in_portal), list(collected)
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
