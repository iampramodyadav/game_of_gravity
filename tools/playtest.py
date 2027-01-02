#!/usr/bin/env python3
"""Run the real game without a window, in a temporary copy so no saves are touched.

  python3 tools/playtest.py            # every test
  python3 tools/playtest.py levels     # play each stored solution in the game
  python3 tools/playtest.py taps       # random taps and keys, looking for crashes
  python3 tools/playtest.py shots DIR  # screenshots of the main screens into DIR
"""
import json
import os
import random
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PERSONAL = ("save_data.json", "my_levels.json", "my_routes.json.gz", "ghosts.json",
            "custom_level.json", "problem_log.txt", "__pycache__",
            "levels.before_edits.json", "routes.before_edits.json.gz")


def start():
    """Import the game from a clean copy."""
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    copy = os.path.join(tempfile.mkdtemp(), "game")
    shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(*PERSONAL))
    sys.path.insert(0, copy)
    import main
    import pygame
    return main, pygame, copy


def levels(main, copy):
    game = main.PhysicsGame()
    with open(os.path.join(copy, "tools", "solutions.json")) as f:
        solutions = json.load(f)
    names = {"U": "up", "D": "down", "L": "left", "R": "right"}
    rng, bad = random.Random(3), []
    for i, level in enumerate(game.levels):
        plan = solutions.get(str(level["level_id"]))
        game.load_level(i)
        if (game.route() or {}).get("angles"):       # proven by a developer-mode win
            plan = []
        elif not plan:
            bad.append((i, level["name"], "no stored solution"))
            continue
        for direction, steps in plan:
            if direction:
                game.set_gravity(names[direction])
            else:
                game.release()
            for _ in range(steps):
                game.tick()
                if game.state == "WON" or game.death_timer:
                    break
            if game.state == "WON" or game.death_timer:
                break
        for _ in range(60):
            if game.state == "WON" or game.death_timer:
                break
            game.tick()
        if plan and game.state != "WON":
            bad.append((i, level["name"], "not won"))
        game.load_level(i)
        if game.route():
            game.start_watch()
            for _ in range(40000):
                if not game.watch:
                    break
                game.tick()
            if game.watch:
                bad.append((i, level["name"], "Watch did not finish"))
        else:
            bad.append((i, level["name"], "no Hint or Watch"))
        game.draw()
    print(f"levels: {len(game.levels)} played, {len(bad)} problems")
    for item in bad:
        print("  ", item)
    return not bad


def taps(main, pygame):
    keys = [pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT, pygame.K_SPACE,
            pygame.K_RETURN, pygame.K_ESCAPE, pygame.K_r, pygame.K_w, pygame.K_s]
    seen = set()

    def post(kind, **data):
        pygame.event.post(pygame.event.Event(kind, **data))
    for seed in range(8):
        rng, game = random.Random(seed), main.PhysicsGame()
        if seed % 4 == 1:
            game.go("SELECT")
        elif seed % 4 == 2:
            game.go("EDITOR")
        elif seed % 4 == 3:
            game.load_level(rng.randrange(len(game.levels)))
        for frame in range(1500):
            game.running = True
            r, p = rng.random(), (rng.randrange(1024), rng.randrange(700))
            if r < 0.08:
                post(pygame.MOUSEBUTTONDOWN, pos=p, button=1)
            elif r < 0.14:
                post(pygame.MOUSEBUTTONUP, pos=p, button=1)
            elif r < 0.24:
                post(pygame.MOUSEMOTION, pos=p, rel=(1, 1), buttons=(1, 0, 0))
            elif r < 0.28:
                post(pygame.KEYDOWN, key=rng.choice(keys))
            elif r < 0.31:
                post(pygame.KEYUP, key=rng.choice(keys))
            game.handle_events()
            game.update()
            game.draw()
            seen.add(game.state)
            if frame % 500 == 499:
                game.load_level(rng.randrange(len(game.levels)))
    print("taps: no crashes. Screens reached:", ", ".join(sorted(seen)))
    return True


def shots(main, pygame, folder):
    os.makedirs(folder, exist_ok=True)
    game = main.PhysicsGame()

    def save(name):
        for _ in range(12):                 # let the screen fade finish
            game.frame += 1
            game.draw()
        pygame.image.save(game.screen, os.path.join(folder, name + ".png"))
    save("menu")
    game.go("SELECT")
    save("levels")
    game.load_level(0)
    save("playing")
    game.go("PAUSED")
    save("paused")
    game.load_level(0)
    game.win()
    save("won")
    game.go("STATS")
    save("stats")
    game.go("EDITOR")
    save("editor")
    game.go("SKINS")
    save("skins")
    dark = next((i for i, x in enumerate(game.levels) if x.get("dark")), None)
    if dark is not None:
        game.load_level(dark)
        game.preview_left = 0
        save("dark")
    print("shots saved in", folder)
    return True


def run(argv):
    what = argv[0] if argv else "all"
    if what not in ("all", "levels", "taps", "shots"):
        sys.exit(__doc__)
    folder = os.path.abspath(argv[1] if len(argv) > 1 else "screenshots")
    main, pygame, copy = start()
    ok = True
    if what in ("all", "levels"):
        ok &= levels(main, copy)
    if what in ("all", "taps"):
        ok &= taps(main, pygame)
    if what in ("all", "shots"):
        ok &= shots(main, pygame, folder)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    run(sys.argv[1:])
