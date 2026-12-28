"""Small synthesized sounds, so the game needs no audio files. Silent if audio fails."""
import math
from array import array

import pygame

RATE = 22050


class Sounds:
    @staticmethod
    def prepare():
        try:
            pygame.mixer.pre_init(RATE, -16, 1, 512)
        except Exception:
            pass

    def __init__(self):
        self.muted = False
        self.bank = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            self.rate, _, self.channels = pygame.mixer.get_init()
            # One tone per direction: up is the highest, down the lowest.
            for step in range(8):
                height = -math.sin(step * math.pi / 4)
                pitch = 440 * 2 ** (height * 0.6)
                self.bank[f"g{step}"] = self.make([(pitch, pitch * 1.06, 0.09)])
            self.bank["goal"] = self.make([(523, 523, 0.09), (659, 659, 0.09),
                                           (784, 784, 0.09), (1047, 1047, 0.25)])
            self.bank["dock"] = self.make([(784, 784, 0.07), (1175, 1175, 0.14)])
            self.bank["switch"] = self.make([(220, 220, 0.05), (330, 330, 0.09)])
            self.bank["bounce"] = self.make([(180, 620, 0.14)])
            self.bank["portal"] = self.make([(900, 300, 0.1), (300, 900, 0.1)])
            self.bank["gem"] = self.make([(1319, 1319, 0.05), (1760, 1760, 0.12)])
            self.bank["death"] = self.make([(330, 70, 0.4)])
        except Exception:
            self.bank = {}

    def make(self, notes, volume=0.3):
        samples = array("h")
        for start, end, seconds in notes:
            count, phase = int(self.rate * seconds), 0.0
            for i in range(count):
                phase += math.tau * (start + (end - start) * i / count) / self.rate
                fade = min(1.0, i / 80) * (1 - i / count)
                value = int(32767 * volume * fade * math.sin(phase))
                samples.extend([value] * self.channels)
        return pygame.mixer.Sound(buffer=samples.tobytes())

    def play(self, name):
        if not self.muted and name in self.bank:
            self.bank[name].play()

    def gravity(self, angle):
        self.play(f"g{round(angle / (math.pi / 4)) % 8}")
