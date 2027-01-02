# Gravity Puzzle developer guide

Everything needed to pick this project up, for a person or an AI assistant: how the
game works, how to add levels, how to change the code and how to test it.

**If you are an AI assistant, read sections 1 to 3 before you do anything.**

**Contents**
1. [The project in one page](#1-the-project-in-one-page)
2. [Quick start](#2-quick-start)
3. [Rules for whoever changes this](#3-rules-for-whoever-changes-this)
4. [Files](#4-files)
5. [How the code works](#5-how-the-code-works)
6. [Physics and units](#6-physics-and-units)
7. [Level format](#7-level-format)
8. [Making levels](#8-making-levels)
9. [Tabs, coins, stars and saves](#9-tabs-coins-stars-and-saves)
10. [Tools](#10-tools)
11. [Hint, Watch, checkpoints and ghost](#11-hint-watch-checkpoints-and-ghost)
12. [Dark and mirror levels](#12-dark-and-mirror-levels)
13. [The editor](#13-the-editor)
14. [Interface, sound and music](#14-interface-sound-and-music)
15. [Changing the code](#15-changing-the-code)
16. [Testing and releasing](#16-testing-and-releasing)
17. [iPad, Juno and troubleshooting](#17-ipad-juno-and-troubleshooting)
18. [Known limits](#18-known-limits)
19. [Ideas not built yet](#19-ideas-not-built-yet)

If this guide and the code disagree, **the code is right**. Fix the guide. Some lower
sections of `README.md` are older than this guide.

---

## 1. The project in one page

- A touch-first physics puzzle in Python, using **pygame-ce** (drawing, input, sound)
  and **pymunk** (physics).
- The player never moves the ball. They turn **gravity** with a joystick, and change
  **air thickness**, until every ball reaches a goal.
- The owner plays it on an **iPad in the Juno app**.
- 280 built-in levels in seven tabs, plus any number of the player's own levels made in
  the built-in editor.
- Every built-in level has a stored solution that is proven to win.
- One file of physics (`world.py`) is shared by the game and the tools, so what a tool
  proves is what the player gets.

---

## 2. Quick start

```bash
pip install pygame-ce pymunk
python3 main.py                      # play
python3 tools/leveltool.py check     # prove every built-in level can be cleared
python3 tools/playtest.py            # play them all in the real game, and random taps
```

Developed with Python 3.13, pygame-ce 2.5.7 and pymunk 7.4.0 on Linux. On iPad, open
`main.py` in Juno and run it. The tools are meant for a computer with a terminal.

To try any level without unlocking it, set `UNLOCK_ALL = True` near the top of
`main.py`. Set it back before sharing.

---

## 3. Rules for whoever changes this

1. **Read before changing.** `world.py` defines what happens. The other files draw it
   or edit it.
2. **A level is not done until a solution replays to "won".** Looking correct is not
   enough. Run `python3 tools/leveltool.py check`.
3. **Never draw or make sound inside `world.py`.** The game, the solver and the
   generator all share it. It reports events and the game reacts.
4. **Any physics change can break any level.** Run `check` after it, then rebuild help
   with `help`.
5. **Keep `level_id` values.** Saved stars, scores, ghosts and help are stored under them.
6. **Never ship or overwrite the player's files:** `save_data.json`, `my_levels.json`,
   `my_routes.json.gz`, `ghosts.json`, `custom_level.json`, `problem_log.txt`.
7. **Touch first.** Every action needs an on-screen control. Keys are extras.
8. **Keep the in-game controls where they are.** The owner placed the joystick at the
   bottom right, with air thickness above it.
9. **Say what you could not test**, such as real touch, sound by ear, or iPad speed.
10. A solver proves a level *can* be cleared, not that it is *fun*. Ask the owner to play.

**A good first message to an AI:** "This is my game. Read `DEVELOPER_GUIDE.md` first,
then `world.py`. I want to ... . Run `tools/leveltool.py check` and
`tools/playtest.py` before you say it works."

---

## 4. Files

| File | What is in it |
|---|---|
| `world.py` | Physics and rules only. Class `World` is one attempt at a level. |
| `main.py` | Class `PhysicsGame`: screens, input, drawing, scoring, saving. Start here. |
| `editor.py` | Class `Editor`, mixed into the game: level editor, `problems()` checks. |
| `assist.py` | Class `Assist`, mixed in: Hint, Watch, checkpoints, recording your own wins. |
| `dark.py` | Class `Dark`, mixed in: darkness, preview and lamps. Drawing only. |
| `dev.py` | Class `Developer`, mixed in: edit built-in levels inside the game. |
| `skins.py` | Ball skins: the drawings, unlock costs and the Ball skins screen. |
| `sound.py` | All sounds and music, made in code. There are no audio files. |
| `levels.json` | The built-in levels, as one JSON list. |
| `levels_previous.json` | An older level set, kept as a backup. The game doesn't load it. |
| `routes.json.gz` | Recorded solutions and checkpoints for built-in levels. Generated. |
| `tools/leveltool.py` | Check, solve and add levels, and rebuild `routes.json.gz`. |
| `tools/generate.py` | Make new solvable levels automatically. |
| `tools/playtest.py` | Play the real game without a window: levels, random taps, screenshots. |
| `tools/solutions.json` | One solution per built-in level, plus gem solutions. |
| `assets/` | Poppins fonts and their licence (`OFL.txt`). |
| `README.md` | Player-facing description. |

---

## 5. How the code works

### The loop

`PhysicsGame.run()` runs at 60 frames per second:

```
handle_events()  ->  update()  ->  draw()  ->  display.flip()
```

It also logs errors and slow frames to `problem_log.txt`, and always calls
`pygame.quit()` on the way out.

`update()` updates the music, timers and held buttons, and calls `tick()` while playing.
`tick()` does, in order:

1. If a death animation is running, count it down, then return to the checkpoint,
   respawn, or show "lost".
2. If watching a solution, show the next recorded frame and stop.
3. Count down a dark level's preview.
4. If `ready` is true (waiting for the first move), stop.
5. `events = world.step()`, then record the ghost and the run, and light lamps.
6. React to events: death, impacts, glass shards, sounds, win or checkpoint.

### Screens and main state

`self.state` is `MENU`, `SELECT`, `STATS`, `EDITOR`, `PLAYING`, `PAUSED`, `WON` or `LOST`.
Change it with `self.go(name)`.

| Attribute | Meaning |
|---|---|
| `levels` | The built-in list from `levels.json` |
| `level`, `level_index` | The level being played; index -1 means one of the player's own |
| `world`, `space`, `balls` | The current `World` and its pymunk objects |
| `ready` | Waiting for the first move |
| `lives`, `changes`, `level_time`, `deaths_here` | This attempt |
| `save_data`, `ghosts`, `my_levels` | Saved data |
| `page`, `sub` | Which level tab and which screen of 20 |
| `watch`, `checkpoint`, `lit`, `preview_left` | Watch, flag, lamps, dark preview |

### World

```python
world = World(level)                 # builds the pymunk space
world.space.gravity = (900, 0)       # push right
events = world.step()                # one frame
snap = world.snapshot(); world.restore(snap)
```

`step()` returns a list of events: `"dead"`, `"won"`, `"dock"`, `"switch"`, `"break"`,
`"splash"`, `"bounce"`, `"portal"`, `"gem"`. Useful fields: `balls`, `active()` (balls
not yet docked), `docked`, `open` (doors), `broken` (glass), `collected` (gems),
`crates`, `loose` (other moving bodies), `ticks`.

If you add anything that changes during play, include it in `snapshot()` and
`restore()`, or checkpoints and the tools will go wrong.

### Where to look

| To change | Look in |
|---|---|
| How a level starts | `load_level`, `spawn` |
| Gravity input and the change counter | `aim`, `aim_stick`, `press_arrow`, `set_gravity` |
| Winning, stars, coins, unlocking | `win`, `coins`, `tab_open`, `is_open` |
| Dying and lives | `die`, `tick` |
| Drawing the room | `draw_field` and the `draw_*` functions it calls |
| The bar and panel around it | `draw_playing`, `draw_stick` |
| Menus | `draw_menu`, `draw_select`, `draw_stats`, `draw_overlay` |
| Touch and keys | `handle_events`, `handle_key` |
| Level fingerprint | `layout_id` |

### Buttons and input

Buttons are immediate mode: `self.button(rect, label, action)` draws one and adds it to
`self.hot` for this frame. A tap runs the action of the last drawn button under the
pointer. A string action (`"thicker"`, `"thinner"`) repeats while held. There are no
widget objects.

The joystick (`STICK_CENTER`, `STICK_RADIUS`) calls `aim(angle)`, as do arrow keys.
Space releases without changing gravity, W and S change air, R restarts, Esc pauses.

**Counting gravity changes** (`aim`): angles within 8 degrees of straight snap to
straight. One touch or key press counts once if it turns at least 20 degrees. A drag
counts again each time it swings a further 100 degrees.

---

## 6. Physics and units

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

**More constants in `world.py`:** `CRATE_MASS` 6, `CRATE_BREAK` 420 (speed a crate needs to
break glass), `BOB_MASS` 8, `BAR_WIDTH` 14, `WATER_DRAG` 3.0, and `BUOYANCY`
(normal 0.75, heavy 0.3, light 1.6, crate 1.6; above 1 floats).

---

## 7. Level format

`levels.json` is a list. Each level is one object. A "rect" is `[x, y, width, height]`.
A "point" is `[x, y]`.

### Required keys

| Key | Type | Notes |
|---|---|---|
| `level_id` | integer | Unique. Not the same as the position in the list. |
| `name` | string | Shown at the top. Keep it short. |
| `difficulty` | string | `easy`, `medium`, `hard`, `insane`, `team`, `expert`, `physics`, `master`, `mirror`, `dark` (`custom` in the editor). Sets the card colour. |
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
| `gems` | list of points | Optional collectables. Every built-in level has 3; give new ones 3 too. |
| `crates` | `[[cx, cy, size]]` | Loose box. **Centre** and side length, not a rect. |
| `glass` | list of rects | Breaks when hit fast enough (balls, crates, pendulums). |
| `movers` | `[{"rect": rect, "to": point, "period": s}]` | Platform sliding from the rect's **top left** to `to` and back, once per `period` seconds. |
| `saws` | `[{"a": point, "b": point, "period": s}]` | Blade moving between `a` and `b`. Use `a == b` for a still one. |
| `weights` | list of `"normal"`, `"heavy"`, `"light"` | One per ball, in order. |
| `mirrored` | list of `true`/`false` | One per ball. A mirrored ball is pulled the opposite way to the joystick. Fans, magnets and pads act on it as usual. |
| `magnets` | `[{"pos": point, "radius": r, "push": 1 or -1}]` | 1 pulls, -1 pushes. |
| `water` | list of rects | Drag and lift. |
| `bars` | `[{"kind": "seesaw" or "gate", "pivot": point, "length": n, "angle": deg, "swing": deg}]` | A seesaw is hinged in its middle, a gate at one end. `angle` is the rest angle, `swing` is how far it turns each way. Bars pass through fixed walls. |
| `pendulums` | `[{"pivot": point, "length": n, "angle": deg}]` | Spiked ball on a rod. `angle` defaults to 90 (hanging down). |
| `dark` | `true` | Black except around balls and lit lamps. Nothing else glows. The room lights up for Watch and when the level ends. |
| `preview` | seconds, 0 to 10 | How long a dark level stays lit before the first move. Moving ends it. |
| `lamps` | list of points | A ball within 30 px lights the lamp for the rest of the attempt. Up to 6 in the editor. |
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

## 8. Making levels

There are three ways to make new ones, and developer mode for changing built-in ones.

### Editing a built-in level in the game (developer mode)

1. Set `DEVELOPER_MODE = True` near the top of `main.py` and start the game. All levels
   are open while it is on.
2. Open a level, tap **Pause**, then **Edit level**.
3. Change it. **Level rules** also has **Par**. Nothing is written yet.
4. Tap **Test play** and win without using a checkpoint. That run becomes the level's
   new Hint and Watch.
5. **Back to editor**, then **Save to game**. Saving an unproven level needs a second tap.
6. **Close** returns to the level. Set the flag back to `False` when you finish.

The first save keeps copies of the originals as `levels.before_edits.json` and
`routes.before_edits.json.gz`. An edited layout loses its automatic checkpoints, and
old ghosts are hidden. Gems are not proven: check you can collect them.

`leveltool.py check` accepts such a level because of the recorded win, and
`leveltool.py help` keeps that recording. `tools/solutions.json` is not updated.
Name and hint can't be typed in the editor; change them in `levels.json`.

**Copying a new release over your game replaces `levels.json` and `routes.json.gz`.
Keep your own copies of both if you have edited levels.**

### A. In the game's editor (no code, works on iPad)

1. Main menu, **Level editor**, then **New**.
2. Choose **Wall** or **Hazard** and drag. Choose **Ball** and drag the ball to its
   start. Choose **Goal** and drag out the goal.
3. Add other elements. The line under the room explains each tool.
4. Open **Level rules** for shared or separate goals, arriving together, plate type,
   starting pull, mirrored balls, Dark, Preview, air and lives.
5. Optionally tap **Flag** to place up to 3 checkpoints.
6. Tap **Test play**. Winning marks the level cleared and sets its par.
7. Win once **without using a checkpoint** and Hint and Watch appear for that level.

**Undo** reverses a change and **Erase** removes what you tap. Changes save by
themselves. The level appears under **All levels, My levels**.

### B. By hand in a text file, then into the built-in set

1. Write one level object (section 7) to a file such as `mylevel.json`.
2. `python3 tools/leveltool.py check mylevel.json` finds format mistakes.
3. `python3 tools/leveltool.py solve mylevel.json` proves it can be cleared.
4. Back up `levels.json` and `tools/solutions.json`.
5. `python3 tools/leveltool.py add mylevel.json` solves it again, sets `level_id` and
   `par`, appends it and stores the solution.
6. Check the tab ranges (section 9).
7. `python3 tools/leveltool.py help` rebuilds Hint, Watch and checkpoints (a minute or two).
8. `python3 tools/leveltool.py check`, then play it.

To promote a level made in the editor, use the same commands on `my_levels.json` with
`--slot N`. `add` drops its `flags`; new ones are chosen automatically for long solutions.

### C. Generated automatically

```bash
python3 tools/generate.py --kind dark --with portal glass --count 3
python3 tools/generate.py --kind mirror --with saw --moves 6 10 --name "Twin" --add
```

Without `--add`, files go to `generated/` so you can look first (copy one into a slot
of `my_levels.json` to play it). With `--add`, levels are appended to `levels.json`;
then fix `PAGES`, run `leveltool.py help` and `check`. See section 10 for options.

**How it works.** It lays walls and hazards on a 6 by 5 grid, places the features, and
searches breadth first over "push, wait until everything stops" moves for the shortest
solution. It changes one wall or hazard at a time to make that solution longer. It keeps
a layout only if at least one chosen feature matters (removing it breaks the solution),
mirroring matters for mirror levels, and the solution still wins when every press is
late. So generated levels never need quick reactions.

### Design advice

- Introduce one new element per level, on an easy layout, with a `hint`. Then combine it.
- Make the new element matter. Delete it and solve again: if the old solution still
  wins, it is decoration.
- Difficulty should come from **planning** more than **timing**. `leveltool.py solve`
  prints how often a solution still wins when presses are a few steps early or late.
  Below about 50%, expect players to find it unfair.
- Keep 50 px of space around starts, and don't put a hazard where the first obvious
  move leads.
- Set `par` one or two above the solution's number of moves.
- Generated levels can look alike. A few hand-tuned levels with one clever idea each are
  worth more than many generated ones.

---

## 9. Tabs, coins, stars and saves

### Tabs

In `main.py`, `PAGES` maps tabs to **list positions** (start included, end excluded):

| Tab | Positions | Notes |
|---|---|---|
| Levels | 0-49 | Unlock one by one (`CAMPAIGN = 50`). Introduces one element at a time. |
| Teamwork | 50-99 | Several balls |
| Expert | 100-149 | |
| Physics | 150-214 | Fans, pads, portals, glass, crates, movers, saws, weights, and so on |
| Master | 215-229 | 1 to 5 need very precise timing; 6 to 15 are push-and-wait |
| Mirror | 230-254 | Open without coins |
| Dark | 255-279 | Open without coins |

Each tab shows 20 levels at a time. A level outside every range can't be chosen, so when
you add or move levels, update the ranges to cover the whole list. `generate.py --add`
and `leveltool.py add` put a level at the **end** of the list, which is the Dark tab:
move it to where it belongs. Inserting into the first 50 also changes which level a
player has unlocked.

### Stars, score and coins

- Stars: one for winning, one for losing no life, one for finishing within par.
- Score: `max(100, 10000 - 2 * steps)`.
- Coins: every star and gem on a built-in level is one coin. Coins are never spent.
- `TAB_COST` sets what a tab needs (Teamwork 50, Expert 120, Physics 200, Master 300).
  A tab with any level already cleared stays open.

### Saved files

All sit beside `main.py`.

| File | Contents |
|---|---|
| `save_data.json` | `version`, `unlocked_levels`, `level_scores`, `level_stars`, `level_gems`, `total_time`, `total_deaths`, `muted`, `music`, `ghost_on`, `shake`, `skin` |
| `my_levels.json` | `{"slots": {"1": level}}`. A slot's `level_id` is 1000 + slot. |
| `my_routes.json.gz` | Recorded wins of your levels |
| `ghosts.json` | Ghost runs by `level_id` |
| `custom_level.json` | The old one-level editor format, read once and moved into slot 1 |
| `problem_log.txt` | Errors, slow frames and freezes. Ask for this when debugging. |

### Ball skins

`SKINS` in `skins.py` lists them in unlock order. The first `FREE` (3) cost nothing, then
one more opens every `STARS_PER_SKIN` (50) stars. Stars are the rating stars, the sum of
`level_stars` (diamonds don't count), and are never spent. The eight locked skins open at
50 to 400 stars. 280 levels hold 840 stars, so there is room for more skins.

A skin shows on the ball in one-ball levels, and on the lives, joystick and menu. Levels
with more balls keep the plain colours so each ball still matches its goal.
`UNLOCK_ALL` and `DEVELOPER_MODE` open every skin.

To add one: add a row to `SKINS`, and a branch in `pattern()` if it needs a design.

If you change the meaning of saved data, raise `SAVE_VERSION` and convert old data in
`load_save_data`.

---

## 10. Tools

### leveltool.py

| Command | What it does |
|---|---|
| `check` | Every built-in level: format, starts, unique ids, the stored solution wins within par, gem solutions collect everything |
| `check FILE` | Format and start positions of one level |
| `solve FILE` | Searches for a solution. Options: `--time`, `--width`, `--seed`, `--slot` |
| `add FILE` | Solve, then append to `levels.json`. The same options and `--name` |
| `help` | Rebuilds `routes.json.gz` from `levels.json` and `tools/solutions.json` |

**Solutions** are lists of `[direction, steps]`: hold that gravity for that many physics
steps. `direction` is `"U"`, `"D"`, `"L"`, `"R"` or `null` (leave gravity as it is).
`tools/solutions.json` maps `"<level_id>"` to a solution and `"g<level_id>"` to one that
also collects the gems.

The solver is a beam search over the four directions. It handles moves made while
things are still moving, which `generate.py` does not. It can't use diagonals, change
air or aim for gems, so "no solution found" does not mean impossible. Try more `--time`,
a larger `--width`, another `--seed`, or solve it by hand in the editor. A hand-made
level with gems needs its `g` solution written by hand.

### generate.py

| Option | Meaning |
|---|---|
| `--kind` | `plain`, `mirror` or `dark` |
| `--with` | Features: `portal door crate glass gate seesaw magnet zone water pad fan saw mover pendulum heavy light` |
| `--count` | How many levels |
| `--moves MIN TARGET` | Shortest solution length to accept, and to aim for (default 4 8) |
| `--balls`, `--together` | 1 to 3 balls; whether they must arrive at once |
| `--lamps`, `--preview` | For dark levels |
| `--time`, `--seed` | Search time per level; change the seed for different results |
| `--name`, `--difficulty`, `--out`, `--add` | Naming, card colour, output folder, append to the game |

Each level takes from half a minute to a few minutes, and gets three gems on the
solution's path. If nothing is found, use fewer features or fewer moves.

### playtest.py

It copies the game to a temporary folder, so your saves are never touched.

| Command | What it does |
|---|---|
| (none) | All three below |
| `levels` | Plays every stored solution in the real game and runs Watch |
| `taps` | Thousands of random taps and keys, looking for crashes |
| `shots DIR` | Saves screenshots of the main screens |

---

## 11. Hint, Watch, checkpoints and ghost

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

## 12. Dark and mirror levels

**Dark** (`dark: true`). The room is pure black except around balls and lit lamps.
Goals, gems and walls don't glow. `preview` shows the whole room first, and moving ends
the preview. Lamps stay lit for the rest of the attempt. The room also lights up during
Watch and when the level ends. The level cards show only the ball and goal.

It is drawing only, so it never changes whether a level can be solved. To show more or
less, change `BALL_LIGHT` and `LAMP_LIGHT` in `dark.py` (bigger is more), or `NIGHT`
for the colour outside the light.

**Mirror** (`mirrored: [false, true]`). A mirrored ball is pulled the opposite way to the
joystick, so one push moves both balls differently. The core trick is to rest one ball
against a wall while moving the other. A mirrored ball is drawn with a ring.

---

## 13. The editor

`Editor` is a mixin. `self.draft` is the level being edited and `self.history` holds
copies for Undo. Every change goes through `change(key, value)`, or `remember()` then
`autosave()`.

- `TOOLS` lists the buttons, 3 per row. `HELP` has the line shown under the room.
- **Level rules** holds level-wide settings (`toggle_*`, `next_*`, `step_*`).
- A press starts in `editor_press`, moves in `editor_move`, ends in `editor_release`.
  Positions snap to a 10 px grid.
- `erase()` removes the topmost thing under the pointer.
- `problems(level)` blocks Test play for unplayable layouts.
- `blank_level()` lists every key; `tidy()` adds missing ones to old saves.
- Limits are constants at the top: balls 3, doors 4, gems 3, flags 3, lamps 6, and so on.

The tool grid is nearly full. More tools need smaller buttons or pages.

---

## 14. Interface, sound and music

**Layout** (logical canvas 1024 x 700, scaled to the device)

| Area | Position |
|---|---|
| Title, gems, lives, counters | Top, above the room |
| Room | `FIELD` = (16, 80, 800, 600) |
| Pause, Restart, Sound, Ghost | Right column from x 840, top |
| Hint, Watch | Right column, under Sound and Ghost |
| Air thickness | Right column, just above the joystick |
| Joystick | `STICK_CENTER` (928, 514), radius 86 |

**Look.** Colours are named constants in `main.py` (`INK` background, `PANEL` surfaces,
`AMBER` primary action, `MINT` success, `CORAL` danger). `TIERS` colours level cards by
`difficulty`. Text uses Poppins through `self.text(...)`. Use these, not new values.

**Feedback.** Buttons press in and click when tapped (`self.pressed`). Hover highlight is
off for touch (`self.touching`). Winning pops the stars in with confetti (`win_frame`,
`confetti`). Screens fade briefly (`fade`). Hard hits squash the ball, raise dust and
shake the room (`HIT_SOFT`, `HIT_DUST`, `HIT_SHAKE`). `self.toast(text)` shows a short
message.

**Sound** (`sound.py`). `effects()` builds the named sounds: `thud`, `bang`, `break`,
`splash`, `bounce`, `portal`, `switch`, `tap`, `gem`, `dock`, `checkpoint`, `goal`,
`death` and `g0` to `g7` (gravity directions). Build new ones from `tone()`, `hiss()` and
`mix()`, then call `self.sounds.play("name")`. Keep the main pitch above about 200 Hz so
tablet speakers can play it. Music is `SONG` and `music()`, looping on its own channel;
`MUSIC_VOLUME` sets its level. The game must keep working if audio fails.

---

## 15. Changing the code

### Add a new element

Say you want a key called `wind_gates`:

1. **`world.py`**: read it with `level.get("wind_gates", [])` in `__init__`; apply it in
   `step()` and report any event. Add changing state to `snapshot()` and `restore()`.
   Document it in the class docstring.
2. **`main.py`**: write `draw_wind_gates`, call it from `draw_field` and
   `draw_thumbnail`. Add the key to the second list in `layout_id`, so old fingerprints
   stay valid. Add its event to the sound list in `tick()`, and its shapes to the
   `important` list in `draw_playing` so the start message doesn't cover them.
3. **`editor.py`**: `TOOLS`, `HELP`, `blank_level`, `editor_press` or `editor_release`,
   `erase`, `draw_editor_field`, and `problems` if a ball must not start in it.
4. **`assist.py`**: if it moves or changes state, record it in `record_step` and replay
   it in `watch_tick`. Do the same in `record()` in `tools/leveltool.py`.
5. **`tools/leveltool.py`**: add the key to `LISTS`; add it to `situation()` if the
   solver should tell its states apart.
6. **`tools/generate.py`**: add it to `FEATURES`, `EMPTY` and `add_feature`.
7. **This guide**: section 7.
8. Run `check`, add a level that needs it, then `help`, `check` and `playtest.py`.

Changing the number of values in a recorded frame makes old recordings unreadable.
Rebuild `routes.json.gz`, and handle or discard old `my_routes.json.gz` entries.

### Add a button, screen or tab

- **Button:** call `self.button(...)` inside a draw method.
- **Screen:** pick a state name, add its draw method to the dictionary in `draw()`, and
  switch with `self.go(NAME)`.
- **Tab:** add `(name, first, end)` to `PAGES` (and `TAB_COST` if locked), a colour to
  `TIERS`, and the difficulty to `DIFFICULTIES` in `leveltool.py`. Check the tab buttons
  still fit; there are eight across now.

### Code style

Plain Python, four spaces, short docstrings that say why. Keep tunable numbers as named
constants at the top of the file.

---

## 16. Testing and releasing

| Change | Do this |
|---|---|
| A level | `check`, `help`, `check`, `playtest.py levels`, then play it |
| Physics or rules | `check` all levels, rebuild help, `playtest.py` |
| Drawing or menus | `playtest.py shots DIR` and look; try touch and keys |
| Editor | Place, erase, undo, test play, restart the game and confirm it saved |
| Saving | Start with no save files, then with old ones |

To script the game yourself:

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

**Releasing to the iPad:** copy the changed files over the old ones, close Juno fully and
reopen it. Send a zip without the player's files, `__pycache__` or `generated/`.

---

## 17. iPad, Juno and troubleshooting

**Juno facts**
- Don't rely on hover. Make touch targets about 40 px.
- A release event sometimes doesn't arrive, so a new touch must end any older one.
- A close event left over from the last run can arrive at start-up; the game ignores it
  for the first 30 frames.
- "no fast renderer available" is normal (no graphics acceleration) and is hidden.
- Juno's own buttons can cover the screen's top corners.
- Avoid heavy work inside a frame.

| Problem | Look at |
|---|---|
| Won't start, or closes at once | `problem_log.txt`; close Juno fully and reopen |
| Touch stops responding | Is the background dust still moving? If yes, input; if no, the game is stuck. Read the log. |
| No sound | The Sound button, Music setting and iPad volume |
| A tab is locked | Coins (section 9), or `UNLOCK_ALL` while testing |
| A level can't be cleared | `leveltool.py check`; then **Watch** in the game |
| Hint and Watch missing | Run `leveltool.py help`; for your own level, win it again |
| New level doesn't show | `PAGES` doesn't cover its position |

---

## 18. Known limits

- The tools use four directions and fixed air. Diagonals and air changes may give
  players easier routes.
- Some built-in `level_id` values are above 1000, the range editor slots use. Ghosts
  share one table, so someone with 55 or more custom levels could overwrite or delete
  the ghost of a built-in level. Fix: give editor ghosts their own key prefix.
- Physics can differ slightly between pymunk versions or devices. Watch is unaffected;
  checkpoints and tight levels could be.
- Flags on your own levels are not proven winnable.
- Editor levels can't set `hint`, `par`, mover or saw periods, or magnet radius. Edit
  `my_levels.json` for those (`par` is taken from your best win).
- Many built-in levels were generated and have not been played by hand.

---

## 19. Ideas not built yet

Discussed with the owner, roughly in order of promise. None is started.

- **Rewind:** hold a button to run time back a few seconds (`snapshot`/`restore` exist).
- **Hunter ball:** a spiked ball that falls the way you do; trap it with walls.
- **Echo ball:** your own moves repeat a few seconds later.
- Place-your-own-pieces puzzles, limited-moves mode, sticky and ice surfaces, bombs,
  lasers, size-change rings, rising water, daily challenge, level share codes.
