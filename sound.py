"""Sounds and music made in code, so the game needs no audio files. Silent if audio fails.

Each effect is a list of samples from -1 to 1, built from three ingredients:
tone() for pitched sounds, hiss() for noise, and mix() to layer them in time.
Keep the main pitch of an effect above about 200 Hz: tablet speakers can barely
play anything lower.
"""
import math
import random
from array import array

import pygame

RATE = 22050
MUSIC_VOLUME = 0.55
BEAT = 60 / 84          # seconds per beat of the background music


def tone(start, end, seconds, volume, attack=0.004, decay=3.0, partials=((1, 1.0),)):
    """A pitched note gliding from start to end Hz. partials are (multiple, strength)."""
    count = int(RATE * seconds)
    rise = max(1, int(RATE * attack))
    total = sum(strength for _, strength in partials)
    out, phase = [0.0] * count, 0.0
    for i in range(count):
        t = i / count
        phase += math.tau * (start + (end - start) * t) / RATE
        # A quick rise, a natural fall, and silence by the very end (no click).
        level = min(1.0, i / rise) * math.exp(-decay * t) * min(1.0, (1 - t) * 8)
        value = sum(s * math.sin(phase * m) for m, s in partials)
        out[i] = value / total * level * volume
    return out


def hiss(seconds, volume, low=0, high=RATE, attack=0.002, decay=4.0, seed=1):
    """Noise kept between two frequencies (roughly), with the same shape as tone()."""
    rng = random.Random(seed)
    count = int(RATE * seconds)
    rise = max(1, int(RATE * attack))
    soften = 1 - math.exp(-math.tau * min(high, RATE / 2) / RATE)
    rumble = 1 - math.exp(-math.tau * low / RATE)
    out, smooth, slow = [0.0] * count, 0.0, 0.0
    for i in range(count):
        t = i / count
        smooth += soften * (rng.uniform(-1, 1) - smooth)    # removes the highs
        slow += rumble * (smooth - slow)                    # what is left below `low`
        level = min(1.0, i / rise) * math.exp(-decay * t) * min(1.0, (1 - t) * 8)
        out[i] = (smooth - slow) * level * volume
    return out


def mix(*layers):
    """Add sounds together. Each layer is (start time in seconds, samples)."""
    out = [0.0] * max(int(RATE * at) + len(s) for at, s in layers)
    for at, samples in layers:
        offset = int(RATE * at)
        for i, value in enumerate(samples):
            out[offset + i] += value
    return out


# --- Effects -------------------------------------------------------------------
BELL = ((1, 1.0), (2.0, 0.35), (3.0, 0.12), (4.2, 0.08))


def gravity_tone(step):
    """One soft chime per direction: up is the highest, down the lowest."""
    height = -math.sin(step * math.pi / 4)
    pitch = 520 * 2 ** (height * 0.5)
    return tone(pitch * 0.94, pitch, 0.13, 0.24, attack=0.008, partials=((1, 1.0), (2, 0.18)))


def knock(hard):
    """A ball hitting something: a woody tap, with more snap when hit hard."""
    return mix((0, tone(430 if hard else 360, 210, 0.11, 0.55 if hard else 0.4,
                        attack=0.001, decay=5, partials=((1, 1.0), (2.4, 0.45)))),
               (0, hiss(0.03 if hard else 0.018, 0.6 if hard else 0.35,
                        low=900, high=4500, attack=0.0005)))


def glass_break():
    """A sharp crack, then shards tinkling down."""
    rng = random.Random(7)
    layers = [(0, hiss(0.09, 0.95, low=2500, attack=0.0005, decay=5, seed=3))]
    for n in range(22):
        pitch = rng.uniform(2300, 6800)
        at = 0.01 + rng.random() ** 1.6 * 0.38
        layers.append((at, tone(pitch, pitch * 0.985, rng.uniform(0.05, 0.16), 0.2 * (1 - at),
                                attack=0.0005, decay=5, partials=((1, 1.0), (1.51, 0.4)))))
    return mix(*layers)


def splash():
    """A soft wash of water with a few bubbles. No sharp edges, unlike glass."""
    rng = random.Random(11)
    layers = [(0, hiss(0.42, 0.85, low=250, high=1500, attack=0.035, decay=3.5, seed=5)),
              (0, tone(330, 150, 0.14, 0.25, attack=0.01))]
    for n in range(6):
        pitch = rng.uniform(320, 650)
        layers.append((0.08 + n * 0.045 + rng.random() * 0.02,
                       tone(pitch, pitch * 2.1, 0.055, 0.22, attack=0.008, decay=2)))
    return mix(*layers)


def effects():
    bank = {f"g{step}": gravity_tone(step) for step in range(8)}
    bank.update({
        "thud": knock(False),
        "bang": knock(True),
        "break": glass_break(),
        "splash": splash(),
        # A spring: two quick upward swoops.
        "bounce": mix((0, tone(220, 760, 0.16, 0.42, decay=2, partials=((1, 1.0), (2, 0.25)))),
                      (0.05, tone(330, 990, 0.12, 0.18, decay=3))),
        # Down through the floor, up out of the ceiling, with a shimmer.
        "portal": mix((0, tone(1100, 280, 0.16, 0.3, attack=0.02, decay=1.5)),
                      (0.09, tone(280, 1300, 0.2, 0.3, attack=0.02, decay=2)),
                      (0.09, tone(290, 1345, 0.2, 0.2, attack=0.02, decay=2))),
        # A latch: click, then clunk.
        "switch": mix((0, hiss(0.015, 0.6, low=1500, high=5000)),
                      (0.07, hiss(0.02, 0.5, low=600, high=2500, seed=2)),
                      (0.07, tone(330, 260, 0.09, 0.35, decay=5, partials=((1, 1.0), (3, 0.3))))),
        "tap": tone(620, 480, 0.05, 0.16, decay=7),
        "gem": mix((0, tone(1319, 1319, 0.12, 0.25, partials=BELL)),
                   (0.06, tone(1976, 1976, 0.28, 0.25, partials=BELL))),
        "dock": mix((0, tone(784, 784, 0.16, 0.3, partials=BELL)),
                    (0.1, tone(1175, 1175, 0.32, 0.3, partials=BELL))),
        "checkpoint": mix((0, tone(587, 587, 0.14, 0.28, partials=BELL)),
                          (0.09, tone(880, 880, 0.14, 0.28, partials=BELL)),
                          (0.18, tone(1175, 1175, 0.3, 0.25, partials=BELL))),
        # A rising chord that rings on.
        "goal": mix(*[(n * 0.1, tone(f, f, 0.34, 0.24, partials=BELL))
                      for n, f in enumerate((523, 659, 784))],
                    *[(0.32, tone(f, f, 0.8, 0.15, decay=2.5, partials=BELL))
                      for f in (1047, 1319, 1568)]),
        # A burst, then a falling "oh".
        "death": mix((0, hiss(0.16, 0.6, low=300, high=2600, seed=9)),
                     (0.03, tone(520, 150, 0.5, 0.38, attack=0.01, decay=1.6,
                                 partials=((1, 1.0), (2, 0.4), (3, 0.25))))),
    })
    return bank


# --- Music ---------------------------------------------------------------------
def note(semitones):
    """Frequency this many semitones above (or below) the A at 440 Hz."""
    return 440 * 2 ** (semitones / 12)


# Each bar: bass note, three chord notes, then the melody as (beat, note, beats).
SONG = [
    (-24, (-12, -9, -5), [(0, 7, 1.5), (2, 3, 1), (3, 5, 1)]),       # A minor
    (-28, (-16, -12, -9), [(0, 3, 2), (2.5, 0, 1.5)]),               # F
    (-21, (-9, -5, -2), [(0, 3, 1), (1, 5, 1), (2, 7, 2)]),          # C
    (-26, (-14, -10, -7), [(0, 5, 3)]),                              # G
    (-24, (-12, -9, -5), [(0, 12, 1.5), (2, 10, 1), (3, 7, 1)]),
    (-28, (-16, -12, -9), [(0, 8, 2), (2, 7, 1), (3, 3, 1)]),
    (-31, (-19, -16, -12), [(0, 5, 1.5), (2, 8, 2)]),                # D minor
    (-29, (-17, -13, -10), [(0, 7, 2), (2, 2, 2)]),                  # E, leading home
]


def music():
    """A calm loop of about 23 seconds. Notes that ring past the end wrap round."""
    length = int(RATE * BEAT * 4 * len(SONG))
    out, made = [0.0] * length, {}

    def add(beat, semitones, beats, volume, attack, decay, partials):
        key = (semitones, beats, volume, attack, decay, partials)
        if key not in made:             # the same note is only worked out once
            made[key] = tone(note(semitones), note(semitones), beats * BEAT, volume,
                             attack, decay, partials)
        start = int(RATE * BEAT * beat)
        for i, value in enumerate(made[key]):
            out[(start + i) % length] += value

    for bar, (bass, chord, melody) in enumerate(SONG):
        first = bar * 4
        for semitones in chord:                                   # soft pad
            add(first, semitones, 4.4, 0.085, 0.5, 0.8, ((1, 1.0), (2, 0.2)))
        for beat in (0, 2):                                       # bass
            add(first + beat, bass + 12, 1.8, 0.16, 0.02, 2.5, ((1, 1.0), (2, 0.35)))
        for step, index in enumerate((0, 1, 2, 1, 0, 1, 2, 1)):   # plucked pattern
            add(first + step / 2, chord[index] + 12, 0.9, 0.07, 0.004, 4.0,
                ((1, 1.0), (2, 0.3), (3, 0.1)))
        for beat, semitones, beats in melody:
            add(first + beat, semitones, beats + 0.4, 0.15, 0.03, 2.0, ((1, 1.0), (2, 0.22)))
    return out


class Sounds:
    @staticmethod
    def prepare():
        try:
            pygame.mixer.pre_init(RATE, -16, 1, 1024)
        except Exception:
            pass

    def __init__(self):
        self.muted = False          # silences everything
        self.music_on = True
        self.bank = {}
        self.song = self.song_channel = None
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            self.rate, _, self.channels = pygame.mixer.get_init()
            pygame.mixer.set_num_channels(16)
            pygame.mixer.set_reserved(1)            # channel 0 belongs to the music
            self.bank = {name: self.make(samples) for name, samples in effects().items()}
        except Exception:
            self.bank = {}

    def make(self, samples):
        """Turn samples into a pygame sound that matches the device's format."""
        if self.rate != RATE:                       # the device chose another rate
            step = RATE / self.rate
            samples = [samples[int(i * step)] for i in range(int(len(samples) / step))]
        data = array("h", [int(32767 * max(-1.0, min(1.0, v))) for v in samples])
        if self.channels > 1:
            wide = array("h", bytes(len(data) * 2 * self.channels))
            for c in range(self.channels):
                wide[c::self.channels] = data
            data = wide
        return pygame.mixer.Sound(buffer=data.tobytes())

    def update_music(self):
        """Start or stop the music to match the settings. Call once per frame."""
        if not self.bank:
            return
        wanted = self.music_on and not self.muted
        try:
            if wanted and self.song_channel is None:
                if self.song is None:
                    self.song = self.make(music())
                    self.song.set_volume(MUSIC_VOLUME)
                self.song_channel = pygame.mixer.Channel(0)
                self.song_channel.play(self.song, loops=-1, fade_ms=1200)
            elif not wanted and self.song_channel is not None:
                self.song_channel.stop()
                self.song_channel = None
        except Exception:
            self.music_on = False                   # no music is better than a crash

    def play(self, name):
        if not self.muted and name in self.bank:
            self.bank[name].play()

    def thud(self, strength):
        """A bump that is louder the harder the hit (strength 0 to 1)."""
        name = "bang" if strength > 0.55 else "thud"
        if name in self.bank:
            self.bank[name].set_volume(0.4 + 0.6 * strength)
            self.play(name)

    def gravity(self, angle):
        self.play(f"g{round(angle / (math.pi / 4)) % 8}")
