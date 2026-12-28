# 🌌 Gravity Puzzle - Second-Order Mechanics Game

A physics-based puzzle game where you don't control the character—you control the laws of physics themselves. Manipulate gravity direction and air density to guide a ball through increasingly challenging levels filled with hazards and obstacles.

![Game Genre](https://img.shields.io/badge/Genre-Physics%20Puzzle-blue)
![Python Version](https://img.shields.io/badge/Python-3.8%2B-green)
![License](https://img.shields.io/badge/License-Proprietary-red)

## 🎮 Game Concept

**Second-Order Mechanics** - Instead of directly controlling the player ball, you manipulate the environment's physics constants:
- **Gravity Direction**: Point gravity in any direction
- **Air Density**: Adjust drag/damping to control ball momentum

This creates a unique puzzle experience where planning and physics understanding are key to success.

## ✨ Features

### Core Gameplay
- 🎯 **170 Levels**: 50 in order, 50 teamwork, 50 expert and 20 physics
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

The **Physics** tab has 20 levels using these.

| Level key | Effect |
|------|------|
| `fans` `{rect, dir}` | Wind that pushes a ball, stronger than gravity |
| `pads` `{rect, dir}` | Launches a ball in the arrow's direction |
| `portals` `{a, b}` | Two-way teleport that keeps the ball's speed |
| `gems` `[x, y]` | Optional collectibles; best count is saved |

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
| Erase | Tap an item to remove it |
| Goals / Win / Plate / Start pull / Air / Lives | Level rules |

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
