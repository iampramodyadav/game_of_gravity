# Gravity Puzzle developer guide

For people and AI assistants who want to add levels or change the code.

**Contents:** [Quick start](#1-quick-start) · [Rules for AI assistants](#2-rules-for-ai-assistants) ·
[Files](#3-files) · [How the game runs](#4-how-the-game-runs) · [Physics](#5-physics-and-units) ·
[Level format](#6-level-format) · [Making levels](#7-making-levels) · [Level tool](#8-the-level-tool) ·
[Hint, Watch, checkpoints, ghost](#9-hint-watch-checkpoints-and-ghost) · [Saved files](#10-saved-files) ·
[Editor](#11-the-editor) · [Changing the code](#12-changing-the-code) · [Testing](#13-testing) ·
[Known limits](#14-known-limits)

If this guide and the code disagree, the code is right. Fix the guide.

---

## 1. Quick start

The player never moves the ball. They turn **gravity** (and change **air thickness**)
until every ball reaches its goal.

```bash
pip install pygame-ce pymunk
python3 main.py                      # play
python3 tools/leveltool.py check     # prove the built-in levels can still be cleared
```

Developed with Python 3.13, pygame-ce 2.5.7 and pymunk 7.4.0 on Linux. It is played
on an iPad in the Juno app. On iPad, open `main.py` and run it. The level tool is meant
for a computer with a terminal.

---

## 2. Rules for AI assistants

1. **Read before changing.** `world.py` defines what happens. The other files draw it
   or edit it.
2. **A level is not done until a solution replays to "won".** Looking correct is not
   enough. Run `python3 tools/leveltool.py check`.
3. **Never draw or decide anything inside `world.py`.** The game, the solver and the
   recorder all share it.
4. **Any physics change can break any level.** Run `check` after it, then rebuild help
   with `help`.
5. **Keep `level_id` values.** Saved stars, scores, ghosts and help are stored under them.
6. **Don't ship or overwrite the player's files:** `save_data.json`, `my_levels.json`,
   `my_routes.json.gz`, `ghosts.json`, `custom_level.json`, `problem_log.txt`.
7. **Touch first.** Every action needs an on-screen control. Keyboard keys are extras.
8. **Say what you could not test**, such as real touch, sound, or iPad speed.
9. A solver proves a level *can* be cleared. It says nothing about whether it is *fun*.
   Ask the person to play it.

---

## 3. Files

| File | What is in it |
|---|---|
| `world.py` | Physics and rules only. Class `World` is one attempt at a level. |
| `main.py` | Class `PhysicsGame`: screens, input, drawing, scoring, saving. |
| `editor.py` | Class `Editor`, mixed into the game: the level editor and `problems()` for editor levels. |
| `assist.py` | Class `Assist`, mixed into the game: Hint, Watch, checkpoints, recording your own wins. |
| `sound.py` | Sounds made in code. There are no audio files. |
| `levels.json` | The built-in levels, as one JSON list. |
| `levels_previous.json` | An older level set, kept as a backup. The game doesn't load it. |
| `routes.json.gz` | Recorded solutions and checkpoints for built-in levels. Generated. |
| `tools/leveltool.py` | Check, solve and add levels, and rebuild `routes.json.gz`. |
| `tools/solutions.json` | One solution plan per built-in level, plus gem plans. |
| `assets/` | Poppins fonts and their licence. |

---

## 4. How the game runs

`PhysicsGame.run()` loops at 60 frames per second:

```
handle_events()  ->  update()  ->  draw()  ->  display.flip()
```

`update()` calls `tick()` while playing. `tick()` does, in order:

1. If a death animation is running, count it down, then return to the checkpoint,
   respawn, or show "lost".
2. If watching a solution, show the next recorded frame and stop here.
3. If `ready` is true (waiting for the first move), stop here.
4. `events = world.step()`, then record the ghost and the run.
5. React to events: death, impacts, sounds, win, or checkpoint.

**Screens** are the string `self.state`: `MENU`, `SELECT`, `STATS`, `EDITOR`,
`PLAYING`, `PAUSED`, `WON`, `LOST`.

**Buttons** are immediate mode. `self.button(rect, label, action)` draws a button and
adds it to `self.hot` for this frame. A click runs the action of the last drawn button
under the pointer. If the action is a string (`"thicker"`, `"thinner"`), it repeats
while held. There are no widget objects to keep.

**Input.** The joystick (`STICK_CENTER`, `STICK_RADIUS`) calls `aim(angle)`. Arrow keys
do the same. Space releases without changing gravity, W and S change air, R restarts,
Esc pauses.

**Counting gravity changes** (`aim`): angles within 8 degrees of straight snap to
straight. One touch or key press counts once if it turns at least 20 degrees. A drag
counts again each time it swings a further 100 degrees.

---

## 5. Physics and units

**Screen.** The logical canvas is 1024 x 700, scaled to the device. The play field is
800 x 600 at canvas position (16, 80). **All level coordinates are field coordinates:**
(0, 0) is the top left of the field, x goes right, y goes down. A 10 px border wall
surrounds the field, so usable space is x 10 to 790 and y 10 to 590.

**Angles** are radians in code and degrees in level files. 0 points right and positive
turns clockwise on screen, so 90 degrees is down.

| Constant | Value | Meaning |
|---|---|---|
| `BALL_RADIUS` | 15 | A gap must be wider than 30 px. Use 50 px or more to be comfortable. |
| gravity | 900 px/s² | Fixed strength; only the direction changes. |
| `FPS` | 60 | One `world.step()` is 1/60 s. |
| `FAN_PUSH` / `FAN_FORCE` | 1500 / 15000 | A fan beats gravity on a normal ball (mass 10). |
| `PAD_SPEED` | 850 px/s | A bounce pad sends a ball off at least this fast. |
| `PORTAL_RADIUS` | 24 | |
| `GEM_RADIUS` | 14 | |
| `SAW_RADIUS` | 22 | A saw kills within 34 px of its centre. |
| `BOB_RADIUS` | 18 | A pendulum ball kills within 30 px. |
| `MAGNET_FORCE` | 24000 | At the centre, fading to zero at the edge. |

**Ball weights**

| Weight | Mass | Speed needed to break glass | Effect |
|---|---|---|---|
| `normal` | 10 | 500 px/s | |
| `heavy` | 30 | 300 px/s | Fans and magnets move it less. Sinks in water. |
| `light` | 3 | 800 px/s | Fans and magnets move it more. Floats. |

All weights fall at the same speed.

**Air thickness.** `damping_start` is pymunk's damping: the share of speed a ball keeps
after one second. **A lower number means thicker air.** 1.0 is no drag. 0.02 is the
thickest. The screen shows `air% = ln(damping) / ln(0.02)`, so 0.9 is about 3%, 0.4 is
about 23% and 0.1 is about 59%.

**Order inside `world.step()`:** zone, fan and magnet forces; glass breaking; water;
moving platforms; physics step; portals, pads and gems; death (hazard, saw, pendulum);
plates and doors; goals.

---

## 6. Level format

`levels.json` is a list. Each level is one object. A "rect" is `[x, y, width, height]`.
A "point" is `[x, y]`.

### Required keys

| Key | Type | Notes |
|---|---|---|
| `level_id` | integer | Unique. Not the same as the position in the list. |
| `name` | string | Shown at the top. Keep it short. |
| `difficulty` | string | `easy`, `medium`, `hard`, `insane`, `team`, `expert`, `physics`, `master` (`custom` in the editor). Sets the card colour. |
| `lives` | integer | Built-in levels use 3 to 5. |
| `start_pos` | point, or list of 1 to 3 points | Ball centres. |
| `gravity_start` | `[gx, gy]` | `[0, 900]` down, `[0, -900]` up, `[900, 0]` right, `[-900, 0]` left, `[0, 0]` none. Nothing moves until the player acts. |
| `damping_start` | number 0.02 to 1 | See air thickness above. |
| `goal_rect` | rect | The goal. A ball arrives when its **centre** is inside. |
| `walls` | list of rects | |

### Optional keys

| Key | Value | Behaviour |
|---|---|---|
| `par` | integer | Third star if the player uses this many gravity changes or fewer. |
| `hint` | string | Text shown before the first move. |
| `goals` | list of rects | One goal per ball, in ball order. Without it, all share `goal_rect`. Set `goal_rect` to the first one. |
| `together` | `true` | Every ball must be in its goal at the same moment. Without it, a ball stays in its goal once it arrives. |
| `hazards` | list of rects | Touching one costs a life. |
| `zones` | list of rects | No gravity inside, for balls and crates. |
| `switches` | `[{"plate": rect, "door": rect, "hold": bool}]` | A ball or crate on the plate opens the door. `hold: true` closes it again when the plate is empty and nothing is in the doorway. Up to 4 in the editor. |
| `fans` | `[{"rect": rect, "dir": [dx, dy]}]` | Wind. `dir` is a unit vector, such as `[0, -1]` for up. Acts on balls and crates. |
| `pads` | `[{"rect": rect, "dir": [dx, dy]}]` | Bounce pad. Acts on balls. |
| `portals` | `[{"a": point, "b": point}]` | Two-way, keeps speed, balls only. |
| `gems` | list of points | Optional collectables. Built-in levels use 3. |
| `crates` | `[[cx, cy, size]]` | Loose box. **Centre** and side length, not a rect. |
| `glass` | list of rects | Breaks when hit fast enough (balls, crates, pendulums). |
| `movers` | `[{"rect": rect, "to": point, "period": s}]` | Platform sliding from the rect's **top left** to `to` and back, once per `period` seconds. |
| `saws` | `[{"a": point, "b": point, "period": s}]` | Blade moving between `a` and `b`. Use `a == b` for a still one. |
| `weights` | list of `"normal"`, `"heavy"`, `"light"` | One per ball, in order. |
| `magnets` | `[{"pos": point, "radius": r, "push": 1 or -1}]` | 1 pulls, -1 pushes. |
| `water` | list of rects | Drag and lift. |
| `bars` | `[{"kind": "seesaw" or "gate", "pivot": point, "length": n, "angle": deg, "swing": deg}]` | A seesaw is hinged in its middle, a gate at one end. `angle` is the rest angle, `swing` is how far it turns each way. Bars pass through fixed walls. |
| `pendulums` | `[{"pivot": point, "length": n, "angle": deg}]` | Spiked ball on a rod. `angle` defaults to 90 (hanging down). |
| `flags` | list of points | Player-placed checkpoints. **Editor levels only.** Built-in flags come from `routes.json.gz`. |
| `cleared` | string | Editor only: fingerprint of the layout you have beaten. |

A moving thing's position depends only on how many physics steps have run since release,
so timing is the same every attempt.

### A complete example

This level was checked and solved with the level tool.

```json
{"level_id": 9001, "name": "Around the Pillar", "difficulty": "medium", "lives": 3,
 "start_pos": [80, 80], "gravity_start": [0, 0], "damping_start": 0.4,
 "goal_rect": [670, 80, 90, 90],
 "walls": [[380, 10, 30, 430]],
 "hazards": [[180, 560, 120, 30]]}
```

The wall blocks the direct route, so the ball goes down, right and up. The solver finds
`[["D", 124], ["R", 164], ["U", 48]]`: three gravity changes.

---

## 7. Making levels

### In the editor (no code)

Draw the level, tap **Flag** to add up to 3 checkpoints, then **Test play**. Winning
without using a checkpoint records the Hint and Watch for that level. These levels
appear under **My levels**.

### In a text file, then into the built-in set

1. Write one level object to a file, such as `mylevel.json`.
2. `python3 tools/leveltool.py check mylevel.json` finds format mistakes.
3. `python3 tools/leveltool.py solve mylevel.json` proves it can be cleared.
4. Back up `levels.json` and `tools/solutions.json`.
5. `python3 tools/leveltool.py add mylevel.json` solves it again, sets `level_id` and
   `par`, appends it, and stores the solution.
6. Check the tab ranges (below).
7. `python3 tools/leveltool.py help` rebuilds Hint, Watch and checkpoints (about a minute).
8. `python3 tools/leveltool.py check`, then play it.

To promote a level made in the editor, use the same commands on `my_levels.json` with
`--slot N`. `add` drops its `flags`; new ones are chosen automatically if the solution
is long.

### Tabs

In `main.py`, `PAGES` maps tabs to **list positions** (start included, end excluded):

| Tab | Positions | Levels now |
|---|---|---|
| Levels | 0-49 | 50. These unlock in order (`CAMPAIGN = 50`). |
| Teamwork | 50-99 | 50 |
| Expert | 100-149 | 50 |
| Physics | 150-214 | 65 |
| Master | 215-249 | 15, with room for 20 more |

**Coins.** Each star and gem on a built-in level is one coin; coins are never spent.
`TAB_COST` in `main.py` sets what each tab needs (Teamwork 50, Expert 120, Physics
200, Master 300). A tab with a level already cleared stays open. Set
`UNLOCK_ALL = True` to try any level while designing, and set it back before sharing.

**Master levels 6-15** are solved with moves made from rest, so timing doesn't matter.
To make more like them, search over moves where you wait for everything to stop
before the next push, and keep layouts whose shortest solution is long.

`add` appends, so a new level lands in **Master**. To place it elsewhere, move it in the
list and update the `(name, first, end)` ranges so they still cover every level. A level
outside every range can't be chosen. Inserting into the first 50 also changes which
level a player has unlocked.

### Design advice

- Introduce one new element per level, on an easy layout, with a `hint`. Then combine it.
- Make the new element matter. Delete it and solve again: if the old solution still
  wins, it is decoration.
- Difficulty comes from **planning** (order of actions) more than from **timing**. The
  tool prints how often a solution still wins when presses are a few steps early or late.
  Below about 50%, expect players to find it unfair.
- Keep 50 px of space around starts, and don't put a hazard where the first obvious move
  leads.
- Set `par` one above the solver's number of changes.
- A shortcut often exists that you didn't see. Only playing finds it.

---

## 8. The level tool

`tools/leveltool.py` imports `world.py`, so it follows the real rules without a window.

| Command | What it does |
|---|---|
| `check` | Every built-in level: format, start positions, unique ids, the stored solution wins within par, gem solutions collect everything. |
| `check FILE` | Format and start positions of one level. |
| `solve FILE` | Searches for a solution. Options: `--time`, `--width`, `--seed`, `--slot`. |
| `add FILE` | Solve, then append to `levels.json`. Options: the above and `--name`. |
| `help` | Rebuilds `routes.json.gz` from `levels.json` and `tools/solutions.json`. |

From Python: `import leveltool; leveltool.main(["check"])`, with `tools/` on `sys.path`.

**Plans.** A solution is a list of `[direction, steps]`: hold that gravity for that many
physics steps. `direction` is `"U"`, `"D"`, `"L"`, `"R"` or `null` (leave gravity as it
is). `tools/solutions.json` maps `"<level_id>"` to a plan and `"g<level_id>"` to a plan
that also collects the gems.

**How the solver works.** It is a beam search. From each kept state it tries each of the
four directions, steps the world, groups similar states, scores them by walking distance
to the goal (with bonuses for docked balls, open doors and broken glass), and keeps the
best plus some random ones.

**What it can't do:** use diagonals, change air thickness, or aim for gems. So "no
solution found" does not mean impossible. Try more `--time`, a larger `--width`, another
`--seed`, or solve it by hand in the editor. A new level with gems needs its `g` plan
written by hand; until then `check` reports it.

---

## 9. Hint, Watch, checkpoints and ghost

**`routes.json.gz`** maps `"<level_id>"` to:

```
{"layout": "fingerprint",
 "moves":  [{"at": step, "dir": "R", "balls": [[x, y]]}],     used by Hint
 "flags":  [{"pos": [x, y], "open": [], "broken": [], "docked": [], "state": snapshot}],
 "frames": [...]}                                              used by Watch
```

One frame covers 2 physics steps: `[code, ball coords, docked bits, open bits, broken
bits, gem bits, crate x y angle..., bar angles..., pendulum x y...]`. `code` indexes
`[none, U, D, L, R]`.

**Watch** moves objects to recorded positions; it doesn't simulate. So it looks the same
on every device.

**Checkpoints** on built-in levels are only placed on solutions with 7 or more moves.
Each stores a `World.snapshot()` with all speeds set to zero, which the tool has proved
can still be finished. Losing a life restores it.

**Your own levels** record the winning run into `my_routes.json.gz` in the same format,
with `"angles": true`, where each frame's `code` is `[degrees, changes]`. Their flags
save the moment the ball touches them, if at least one straight direction doesn't kill
within a second. That doesn't prove the level can be finished from there.

**Ghost** is your fastest run, stored as ball positions every 2 steps.

**Fingerprint** (`PhysicsGame.layout_id`): a hash of the parts that affect play. If a
level changes, its old ghost and help are hidden. `name`, `hint`, `par` and `flags` are
not part of it.

---

## 10. Saved files

All sit beside `main.py`.

| File | Contents |
|---|---|
| `save_data.json` | `version`, `unlocked_levels`, `level_scores`, `level_stars`, `level_gems`, `total_time`, `total_deaths`, `muted`, `music`, `ghost_on`, `shake` |
| `my_levels.json` | `{"slots": {"1": level}}`. A slot's `level_id` is 1000 + slot. |
| `my_routes.json.gz` | Recorded wins of your levels. |
| `ghosts.json` | Ghost runs by `level_id`. |
| `problem_log.txt` | Errors, slow frames and freezes. Ask for this when debugging. |

**Scoring:** score = `max(100, 10000 - 2 * steps)`. Stars: one for winning, one for no
lives lost, one for finishing within par.

If you change the meaning of saved data, raise `SAVE_VERSION` and convert old data in
`load_save_data`.

---

## 11. The editor

`Editor` is a mixin. `self.draft` is the level being edited and `self.history` holds
copies for Undo. Every change goes through `change(key, value)` or `remember()` then
`autosave()`.

- `TOOLS` lists the buttons, 3 per row. `HELP` has the line shown under the field.
- A press starts in `editor_press`, moves in `editor_move`, ends in `editor_release`.
  Positions snap to a 10 px grid.
- `erase()` removes the topmost thing under the pointer.
- `problems(level)` blocks Test play for unplayable layouts.
- `blank_level()` lists every key; `tidy()` adds missing ones to old saves.

---

## 12. Changing the code

### Add a new element

Say you want a key called `wind_gates`. Work through this list:

1. **`world.py`**: read it with `level.get("wind_gates", [])` in `__init__`; apply it in
   `step()`. If it has state that changes, add it to `snapshot()` and `restore()`.
   Add it to the class docstring.
2. **`main.py`**: write `draw_wind_gates`, call it from `draw_field` and
   `draw_thumbnail`. Add the key to the list in `layout_id` (the second list, so old
   fingerprints stay valid). Add a sound in `tick()` if it has an event.
3. **`editor.py`**: add to `TOOLS`, `HELP`, `blank_level`, `editor_press` or
   `editor_release`, `erase`, `draw_editor_field`, and `problems` if a ball must not
   start in it.
4. **`assist.py`**: if it moves or changes state, record it in `record_step` and replay
   it in `watch_tick`. Also record it in `record()` in `tools/leveltool.py`.
5. **`tools/leveltool.py`**: add the key to `LISTS`; if the solver should tell its states
   apart, add it to `situation()`.
6. **Guide**: add it to the table in section 6.
7. Run `check`, add a level that needs the element, then `help` and `check` again.

Changing the number of values in a frame makes old recordings unreadable. Rebuild
`routes.json.gz`, and handle or discard old `my_routes.json.gz` entries.

The editor's tool grid is nearly full. More tools need smaller buttons or pages.

### Add a button or screen

For a button, call `self.button(...)` inside the draw method. For a screen, pick a state
name, add its draw method to the dictionary in `draw()`, and switch with `self.go(NAME)`.

### Add a sound

In `sound.py`, build samples with `tone()`, `hiss()` and `mix()`, add them to the
dictionary in `effects()` under a new name, and call `self.sounds.play("name")`.
Give each event its own character, and keep its main pitch above about 200 Hz so
tablet speakers can play it. The music is `SONG` and `music()` in the same file;
it loops on a reserved channel. The game must keep working if audio fails.

### Code style

Plain Python, four spaces, short docstrings that say why. Keep tunable numbers as named
constants at the top of the file.

### iPad and Juno

- Don't rely on hover. Make touch targets about 40 px.
- A new touch must end any older one, because release events sometimes don't arrive.
- A close event from the last run can arrive at start-up; the game ignores it for the
  first 30 frames.
- "no fast renderer available" is normal and is hidden.
- Avoid heavy work inside a frame.

---

## 13. Testing

| Change | Do this |
|---|---|
| A level | `check`, `help`, `check`, then play it |
| Physics or rules | `check` all levels, rebuild help |
| Drawing or menus | Open every screen; try touch and keys |
| Editor | Place, erase, undo, test play, restart the game and confirm it saved |
| Saving | Start with no save files, then with old ones |

To run without a window, for example to take screenshots:

```python
import os
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
import pygame, main
game = main.PhysicsGame()
game.load_level(0)
game.set_gravity("right")
for _ in range(60):
    game.tick()
game.draw()
pygame.image.save(game.screen, "shot.png")
```

This writes real save files beside `main.py`, so **run it in a copy of the folder**.

---

## 14. Known limits

- The solver uses four directions and fixed air. Diagonals and air changes may give
  players easier routes.
- Some built-in `level_id` values are above 1000, the range editor slots use. Ghosts
  share one table, so someone with 55 or more custom levels could overwrite or delete
  the ghost of a built-in level. Fix: give editor ghosts their own key prefix.
- Physics can differ slightly between pymunk versions or devices. Watch is unaffected;
  checkpoints and tight levels could be.
- Flags on your own levels are not proven winnable.
- Editor levels can't set `hint`, `par`, mover or saw periods, or magnet radius. Edit
  `my_levels.json` for those (`par` is taken from your best win).
