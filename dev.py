"""Developer mode: open any built-in level in the editor and save it back into the game.

Turn it on with DEVELOPER_MODE = True near the top of main.py. Nothing is written until
you tap "Save to game". A winning test play becomes the level's new Hint and Watch.
"""
import copy
import gzip
import json
import os
import shutil

from editor import blank_level, problems
from world import as_balls


class Developer:
    """Mixed into the game, next to the editor."""

    def dev_init(self, level_file, routes_file):
        self.level_file = level_file
        self.routes_file = routes_file
        self.dev_index = None          # the built-in level being edited, if any
        self.dev_opened = None         # the draft as first opened, to see what changed
        self.dev_run = None            # the last winning test play
        self.dev_confirm = None        # "save" or "close", waiting for a second tap

    def dev_open(self):
        """Edit the built-in level being played."""
        index = self.level_index
        draft = {**blank_level(0), **copy.deepcopy(self.levels[index])}
        draft["start_pos"] = [list(p) for p in as_balls(draft["start_pos"])]
        draft.setdefault("par", 3)
        self.dev_index, self.dev_run, self.dev_confirm = index, None, None
        self.draft, self.dev_opened = draft, copy.deepcopy(draft)
        self.history = []
        self.show_rules = False
        self.tool = "Wall"
        self.cancel_drawing()
        self.go("EDITOR")

    def dev_result(self):
        """The level as it would be saved. Untouched settings stay exactly as they were."""
        result = copy.deepcopy(self.levels[self.dev_index])
        for key in set(self.draft) | set(self.dev_opened):
            if self.draft.get(key) == self.dev_opened.get(key):
                continue
            if key not in self.draft:
                result.pop(key, None)
            else:
                value = copy.deepcopy(self.draft[key])
                if key == "start_pos" and len(value) == 1:
                    value = value[0]
                result[key] = value
        return result

    def dev_changed(self):
        return self.dev_result() != self.levels[self.dev_index]

    def dev_proven(self, level):
        """True if the stored help, or your last test win, still fits this layout."""
        layout = self.layout_id(level)
        stored = self.routes.get(str(level["level_id"]))
        return bool((self.dev_run and self.dev_run["layout"] == layout)
                    or (stored and stored["layout"] == layout))

    def dev_keep_run(self):
        """Called when a test play is won."""
        record = self.recording
        if record["whole"]:
            self.dev_run = {"layout": self.layout_id(self.level), "changes": self.changes,
                            "angles": True, "moves": copy.deepcopy(record["moves"]),
                            "frames": record["frames"], "flags": []}

    def dev_save(self):
        level = self.dev_result()
        trouble = problems(self.draft)
        if trouble:
            self.toast(trouble)
            return
        if not self.dev_changed() and not self.dev_run:
            self.toast("Nothing has changed")
            return
        proven = self.dev_proven(level)
        if not proven and self.dev_confirm != "save":
            self.dev_confirm = "save"
            self.toast("Not proven. Tap again to save anyway")
            return
        key = str(level["level_id"])
        run = self.dev_run if self.dev_run and self.dev_run["layout"] == self.layout_id(level) else None
        if run and level.get("par", 0) < run["changes"]:
            level["par"] = self.draft["par"] = run["changes"]
        try:
            for path in (self.level_file, self.routes_file):     # keep the originals once
                backup = path.replace(".json", ".before_edits.json")
                if os.path.exists(path) and not os.path.exists(backup):
                    shutil.copyfile(path, backup)
            levels = list(self.levels)
            levels[self.dev_index] = level
            with open(self.level_file + ".new", "w") as f:
                json.dump(levels, f, separators=(",", ":"))
            os.replace(self.level_file + ".new", self.level_file)
            self.levels = levels
            if run:
                self.routes[key] = run
                with gzip.open(self.routes_file + ".new", "wt") as f:
                    json.dump(self.routes, f, separators=(",", ":"))
                os.replace(self.routes_file + ".new", self.routes_file)
        except OSError:
            self.toast("Couldn't save the level")
            return
        self.dev_opened = copy.deepcopy(self.draft)
        self.dev_confirm = None
        self.toast("Saved to the game" if proven else "Saved, without Hint or Watch")

    def dev_close(self):
        """Leave, asking first if there are unsaved changes."""
        if self.dev_changed() and self.dev_confirm != "close":
            self.dev_confirm = "close"
            self.toast("Tap again to discard your changes")
            return
        index, self.dev_index = self.dev_index, None
        self.open_slot(self.slot)              # back to your own levels
        self.load_level(index)

    def draw_dev_bar(self):
        tab, number = self.place(self.dev_index)
        name = f"{self.page_name(tab)} {number}. {self.draft['name']}"
        self.text(name, 17, weight="Bold", midleft=(16, 40))
        self.button((440, 20, 82, 40), "Undo", self.undo, size=15)
        self.button((532, 20, 150, 40), "Save to game", self.dev_save, size=14,
                    active=self.dev_changed())
        self.button((692, 20, 124, 40), "Close", self.dev_close, size=15)
        self.button((840, 18, 168, 44), "Test play",
                    lambda: self.play_mine(self.slot, "EDITOR"), primary=True)

    def step_par(self, amount):
        self.change("par", min(40, max(1, self.draft["par"] + amount)))
