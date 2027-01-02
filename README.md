# 🌌 Gravity Puzzle - Second-Order Mechanics Game

A physics-based puzzle game where you don't control the character—you control the laws of physics themselves. Manipulate gravity direction and air density to guide a ball through increasingly challenging levels filled with hazards and obstacles.

![Game Genre](https://img.shields.io/badge/Genre-Physics%20Puzzle-blue)
![Python Version](https://img.shields.io/badge/Python-3.8%2B-green)
![License](https://img.shields.io/badge/License-Proprietary-red)

To add levels or change the code, read [DEVELOPER_GUIDE.md](DEVELOPER_GUIDE.md).

## Coins

Every star and gem is one coin. Teamwork opens at 50 coins, Expert at 120, Physics
at 200 and Master at 300. Coins are never spent.

## Ball skins

Tap **Ball skins** on the main menu. Sunny, Coral and Mint are free. One more unlocks
for every 50 stars you earn, up to Galaxy at 400. These are the three rating stars on each
level, not diamonds, and they aren't used up.

## Mirror ball

The **Mirror** tab has two balls: the ringed one is pulled the opposite way. A ball
resting against a wall stays still while you move the other. In the editor, add a
second ball, then use **Level rules** to make it mirrored.

## Dark levels

The **Dark** tab is black except around your ball and any lamp you've lit. Most levels
show the room for a few seconds first, so study it. In the editor, turn on **Dark** and
set **Preview** under **Level rules**, and place lamps with the **Lamp** tool.

## Help when you're stuck

- **Hint** marks the next move of one solution on the level. Tap again for the
  move after. Other routes may work too.
- **Watch** plays the whole solution, then hands the level back. If you have
  already moved, tap twice, because it restarts the level.
- **Checkpoints** are flags. Touch one and a lost life returns you there.
  Restarting the level clears it.

Built-in solutions and flags are stored in `routes.json.gz`. If a level in
`levels.json` is changed, its help is hidden.

## Making your own level with help in it

1. Open the editor, tap **New**, and draw the walls, ball, goal and elements.
2. Tap **Flag**, then tap open space where the ball will pass. Up to 3 flags.
   **Erase** removes one.
3. Tap **Test play** and win without using a checkpoint. That run becomes the
   level's **Hint** and **Watch**. If you win again with fewer gravity changes,
   the shorter run replaces it.
4. Play it again: **Hint** and **Watch** are now beside the air buttons.
5. Test each flag: touch it, lose a life on purpose, then finish from there.

Changing the layout hides Hint and Watch until you win again. Moving or adding
flags does not. Your solutions are kept in `my_routes.json.gz`.

## Impact effects

Balls squash and throw up dust when they hit something, hard hits shake the
field, and a bump sounds louder the harder the hit. Screen shake can be turned
off from the pause menu.

## 🎮 Game Concept

**Second-Order Mechanics** - Instead of directly controlling the player ball, you manipulate the environment's physics constants:
- **Gravity Direction**: Point gravity in any direction
- **Air Density**: Adjust drag/damping to control ball momentum

This creates a unique puzzle experience where planning and physics understanding are key to success.

## ✨ Features

### Core Gameplay
- 🎯 **220 Levels**: 50 in order, 50 teamwork, 50 expert, 65 physics and 5 master
- 🔊 **Synthesized sound** (mute button in game)
- 👻 **Ghost replay** of your fastest run on each level
- 💀 **Lives System** with hazard-based respawning
- ⏱️ **Time-Based Scoring** - faster completions earn higher scores
- 🎨 **Dynamic Particle Effects** - visualize air density and physics
- 💾 **Auto-Save Progress** - never lose your achievements

### Menu System
- **Main Menu** - Clean, modern interface
- **Level Select** - Visual grid showing all levels with unlock status
- **Statistics** - Track total playtime, deaths, and completion
- **Pause Menu** - Resume, restart, or quit mid-level

### Visual Polish
- Animated pulsing hazards and goals
- Particle trail system (color-coded to air density)
- Explosion effects on death
- Victory particle bursts
- Decorative spike elements on hazards

## 🕹️ Controls

Every control also has an on-screen button for touch.

| Key | Action |
|-----|--------|
| **Joystick** | Drag to point gravity in any direction |
| **Arrow Keys** | Change gravity direction; hold two for a diagonal |
| **Space** | Release the ball without changing gravity |
| **W / S** | Thicker / thinner air |
| **R** | Restart level |
| **ESC** | Pause / resume |

Each level waits until you choose a direction, so you can plan first.

## 📊 Level Sets

- **Levels** (50): unlock in order. 1-4 easy, 5-8 medium, then hard and insane
- **Teamwork** (50): several balls, plates and zones; play in any order
- **Expert** (50): long routes and combined mechanics; play in any order

## 🧪 Physics Elements

The **Physics** tab has 65 levels using these.

The **Master** tab has 5 very hard levels, each mixing almost every element.

### How the Levels tab teaches
Levels 1 to 4 cover gravity and air. From level 5, each element arrives in pairs
of levels, an introduction and then practice: red blocks (5), portals (7), bounce
pads (9), fans (11), doors (13), zero gravity (15), glass (17), crates (19),
moving platforms (21), saws (23), magnets (25), water (27), seesaws (29), gates
(31), pendulums (33), ball weights (35) and two balls (37). Levels 39 to 50 mix
them. Teamwork and Expert add these elements from their level 6.

`levels_previous.json` holds the level set from before this redesign. To go back,
rename it to `levels.json`.

The **Master** tab has 5 very hard levels, each mixing almost every element.

### How the Levels tab teaches
Levels 1 to 4 cover gravity and air. From level 5, each element arrives in pairs
of levels, an introduction and then practice: red blocks (5), portals (7), bounce
pads (9), fans (11), doors (13), zero gravity (15), glass (17), crates (19),
moving platforms (21), saws (23), magnets (25), water (27), seesaws (29), gates
(31), pendulums (33), ball weights (35) and two balls (37). Levels 39 to 50 mix
them. Teamwork and Expert add these elements from their level 6.

`levels_previous.json` holds the level set from before this redesign. To go back,
rename it to `levels.json`.

| Level key | Effect |
|------|------|
| `fans` `{rect, dir}` | Wind that pushes a ball, stronger than gravity |
| `pads` `{rect, dir}` | Launches a ball in the arrow's direction |
| `portals` `{a, b}` | Two-way teleport that keeps the ball's speed |
| `gems` `[x, y]` | Optional collectibles; best count is saved |
| `crates` `[x, y, size]` | Fall with gravity, press plates, block doors |
| `glass` `[x, y, width, height]` | Breaks when hit fast enough |
| `movers` `{rect, to, period}` | Platform that slides back and forth |
| `saws` `{a, b, period}` | Deadly blade that slides between two points |
| `weights` one per ball | `normal`, `heavy` or `light`; heavy resists wind and breaks glass at a lower speed |
| `bars` `{kind, pivot, length, angle, swing}` | A `seesaw` (hinged in the middle) or `gate` (hinged at one end) |
| `pendulums` `{pivot, length, angle}` | Spiked ball that swings with gravity and smashes glass |
| `magnets` `{pos, radius, push}` | `push` 1 pulls, -1 pushes |
| `water` `[x, y, width, height]` | Slows things; light balls and crates float |

## 🧩 Teamwork Mechanics

| Level key | Effect |
|-----------|--------|
| `start_pos` as a list | Several balls share one gravity |
| `goals` | One colored goal per ball; a ball stays once it arrives |
| `goal_rect` only | Every ball goes into the same goal |
| `together: true` | All balls must be in the goal at the same moment |
| `switches` | `plate` opens `door`; with `hold` the door stays open only while pressed |
| `zones` | No gravity inside; a ball keeps drifting |
| `hint` | Message shown before the level starts |

`level_id` is a permanent name used by save data. The number shown in game is the position in the file, so you can reorder levels freely.

## ✏️ Level Editor

Make as many levels as you like with **New**, move between them with **< >**, and remove one with **Delete** (tap twice). Pick a tool and draw. Changes save by themselves to `my_levels.json`.

| Tool or setting | What it does |
|------|------|
| Wall, Hazard, Zone | Drag a rectangle (zones have no gravity) |
| Ball | Tap to add (up to 3), drag to move |
| Goal | Drag to place; with "one each", pick the ball first |
| Door | Drag the door, then drag the plate that opens it |
| Fan, Pad | Drag a rectangle; tap the tool again to turn it |
| Portal | Tap one end, then the other |
| Gem | Tap to place, up to 3 |
| Crate | Tap to place |
| Glass | Drag a rectangle |
| Mover | Drag the platform, then tap where it travels to |
| Saw | Tap one end, then the other |
| Ball weight | With Ball chosen, tap a ball to cycle normal, heavy, light |
| Magnet | Tap to place; tap the tool again to swap pull and push |
| Water | Drag a rectangle |
| Seesaw, Gate | Drag along the plank, or from the gate's hinge to its tip |
| Pendulum | Drag from the hook to the spiked ball |
| Erase | Tap an item to remove it |
| Level rules button | Goals, win condition, plate type, start pull, air and lives |

**Test play** tries the level. Winning marks it *Cleared* and sets par. Saved levels appear under **All levels → My levels**.

## 🛠️ Technical Details

### Built With
- **Python 3.8+**
- **Pygame** - Graphics and game loop
- **Pymunk** - 2D physics engine
- **JSON** - Level data and save system

### Project Structure
```
gravity-puzzle/
├── main.py           # Screens, input and drawing
├── world.py          # Physics rules
├── sound.py          # Synthesized sounds
├── editor.py         # Level editor
├── my_levels.json    # Your levels (auto-generated)
├── ghosts.json       # Best runs (auto-generated)
├── levels.json       # Level definitions
├── assets/           # Poppins font (SIL Open Font License)
├── save_data.json    # Player progress (auto-generated)
└── README.md         # This file
```

### Level Data Format
Each level in `levels.json` contains:
```json
{
    "level_id": 1,
    "name": "Tutorial",
    "difficulty": "easy",
    "lives": 5,
    "start_pos": [100, 300],
    "gravity_start": [0, 900],
    "damping_start": 0.9,
    "par": 1,
    "goal_rect": [700, 250, 50, 100],
    "walls": [[x, y, width, height], ...],
    "hazards": [[x, y, width, height], ...]
}
```

## 🚀 Installation & Running

### Prerequisites
```bash
pip install pygame pymunk
```

### Run the Game
```bash
python main.py
```

### System Requirements
- Python 3.8 or higher
- 2GB RAM minimum
- Works on Windows, macOS, and Linux

## 🎯 Game Mechanics Deep Dive

### Gravity Control
- Gravity applies constant force in chosen direction (900 units by default)
- Instant switching allows for mid-air direction changes
- Strategic gravity flips are essential for complex levels

### Air Thickness
- Shown as 0-100%. Thicker air slows the ball and makes it easier to steer
- `damping_start` in the level file is Pymunk damping: the share of speed kept each second, so a **lower** number means **thicker** air
- Drifting dust shows the gravity direction and the air thickness

### Hazards
- Coral striped blocks; touching one costs a life
- Losing all lives restarts the level with full lives

### Scoring
- `Score = 10,000 - (frames × 2)`, never below 100
- Stars: one for clearing, one for losing no life, one for staying within par gravity changes

## 🏆 Progression System

- Levels unlock sequentially
- Must complete Level N to unlock Level N+1
- Progress auto-saves after each completion
- Statistics track overall performance
- Level select allows replaying any unlocked level

## 📝 Save Data

Game automatically saves to `save_data.json`:
```json
{
    "version": 2,
    "unlocked_levels": 5,
    "level_stars": {"1": 3, "2": 2},
    "level_scores": {
        "1": 9850,
        "2": 9200
    },
    "total_time": 324.5,
    "total_deaths": 12
}
```

## 🎨 Design Philosophy

This game explores **second-order game mechanics** where player agency is one step removed from direct control. Rather than moving the character, you reshape the world's rules. This creates:

1. **Puzzle-like thinking** - Planning required before acting
2. **Physics intuition** - Understanding momentum and forces
3. **Creative solutions** - Multiple ways to solve levels
4. **Skill progression** - Mastery through physics understanding

## 🐛 Known Issues

- None currently reported

## 🔮 Future Enhancements (Potential)

- Level editor for custom levels
- Online leaderboards
- More physics variables (elasticity, friction)
- Replay system
- Additional particle effects

## 📜 License & Usage Rights

**© 2024 - All Rights Reserved**

This project is **proprietary software**. 

### ⚠️ Usage Restrictions

**NO PERMISSION IS GRANTED** for any of the following without explicit written authorization:

- ❌ Copying, forking, or cloning this repository
- ❌ Using any code, assets, or concepts in other projects
- ❌ Distributing or sharing the game or its source code
- ❌ Creating derivative works or modifications
- ❌ Commercial or non-commercial use
- ❌ Public display or performance

**This code is provided for portfolio/demonstration purposes only.**

### 📧 Contact for Permissions

If you wish to use any part of this project, you **must** obtain written permission first.

**Unauthorized use, reproduction, or distribution is strictly prohibited and may result in legal action.**

---

## 👨‍💻 Developer

Created as a personal project exploring second-order game mechanics and physics-based puzzle design.

**This is proprietary software - all rights reserved.**

---

### 🎮 Game Philosophy

*"The best puzzle games don't give you direct control—they give you the rules and ask you to think."*

This game represents an exploration of indirect control schemes and emergent gameplay through physics manipulation. Every level is solvable, but the path requires understanding momentum, timing, and strategic use of environmental forces.

---

**Repository Status**: Private / Portfolio Demonstration  
**Playability**: Fully functional game with 20 complete levels  
