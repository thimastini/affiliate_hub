"""The "Elaborada" arrangement of every mood: one shared composer, a table of choices per mood.

The simple arrangements in music.py play one chord a bar in a fixed pattern. Here a seed also picks how long each
chord lasts, the mode, a progression from a bigger pool, how the chords are played, a bass line, a drum groove,
whether a tune and a pad come in, a drum fill into the loop point, a sparser first half, the swing, and small
timing and loudness differences, so two seeds of the same mood sound like different songs. Everything still
repeats exactly once per loop, so it loops as cleanly as the simple ones.
"""

import random
from dataclasses import dataclass, field

from app.services.music import DRUMS, Loop

SCALES = {
    "major": [0, 2, 4, 5, 7, 9, 11], "minor": [0, 2, 3, 5, 7, 8, 10], "dorian": [0, 2, 3, 5, 7, 9, 10],
    "mixolydian": [0, 2, 4, 5, 7, 9, 10], "phrygian": [0, 1, 3, 5, 7, 8, 10],
    "penta": [0, 2, 4, 7, 9], "minor_penta": [0, 3, 5, 7, 10],
}
# One-bar tune rhythms (beats where a note starts).
RHYTHMS = [[0, 1, 1.5, 2, 3], [0, 0.5, 1.5, 2.5, 3], [0.5, 1, 2, 2.5, 3.5], [0, 1.5, 2, 3, 3.5], [0, 0.75, 1.5, 2, 3],
           [0, 2, 2.5], [1, 1.5, 2, 3.5], [0, 0.5, 1, 2, 3, 3.5]]
SPARSE = [[0, 2.5], [0, 1.5, 3], [1, 3.5], [0], [0, 3]]  # for the calm moods' tunes
VELOCITY = {35: 95, 36: 95, 37: 65, 38: 82, 39: 85, 40: 85, 41: 80, 42: 45, 44: 45, 45: 85, 46: 55, 47: 82, 48: 80,
            49: 70, 50: 80, 51: 55, 54: 45, 56: 50, 70: 35, 75: 55}
EIGHTHS = [x / 2 for x in range(8)]
SIXTEENTHS = [x / 4 for x in range(16)]
TOMS = [[50, 48, 47, 45], [50, 50, 47, 45], [48, 47, 45, 41]]
SNARES = [[38, 38, 38, 38], [38, 45, 38, 41]]

Bass = list[tuple[float, float, int]]  # (beat, length, semitones above the chord's root)
ROOT_PUSH: Bass = [(0, 1.2, 0), (1.5, 0.4, 0)]
ROOT_HOLD: Bass = [(0, 3.6, 0)]
ROOT_FIFTH: Bass = [(0, 0.8, 0), (1, 0.8, 7), (2, 0.8, 0), (3, 0.8, 7)]
QUARTERS: Bass = [(q, 0.8, 0) for q in range(4)]
EIGHTH_ROOTS: Bass = [(e / 2, 0.4, 0) for e in range(8)]
OCTAVES: Bass = [(e / 2, 0.4, 12 if e % 2 else 0) for e in range(8)]
OFFBEATS: Bass = [(q + 0.5, 0.4, 0) for q in range(4)]


@dataclass(frozen=True)
class Mood:
    modes: list[str]
    progs: list[list[int]]  # scale degrees, 0 = the key's own chord
    keys: list[int]  # GM programs that play the chords
    bass: list[int]
    tune: list[int]
    comps: list[str]  # how the chords are played (see _comp)
    bass_lines: list[Bass]
    drums: list[dict[int, list[float]]]  # one bar each: drum -> beats; {} = no drums
    reverb: dict[int, int]
    pad: list[int] = field(default_factory=list)
    sizes: list[int] = field(default_factory=lambda: [2, 4, 4, 8])  # chord lengths in beats
    notes: int = 3  # notes per chord
    swing: tuple[float, float] = (0.5, 0.5)
    stabs: list[list[float]] = field(default_factory=lambda: [[0, 1.5, 2.5]])
    tune_chance: float = 0.75
    pad_chance: float = 0.5
    fill_chance: float = 0.0
    fills: list[list[int]] = field(default_factory=lambda: TOMS)
    rhythms: list[list[float]] = field(default_factory=lambda: RHYTHMS)
    tune_octave: int = 0
    loudness: float = 1.0  # scales every velocity


DRUMLESS: list[dict[int, list[float]]] = [{}]

MOODS = {
    "lofi": Mood(
        modes=["major", "major", "dorian", "minor"], notes=4, swing=(0.52, 0.66),
        progs=[[3, 2, 1, 0], [1, 4, 0, 5], [5, 1, 4, 0], [0, 5, 1, 4], [3, 4, 2, 5], [1, 4, 2, 5], [3, 2, 1, 4],
               [0, 3, 1, 4], [5, 3, 0, 4]],
        keys=[4, 5, 0, 11, 26], bass=[33, 32, 34], tune=[11, 73, 26, 4], pad=[89, 92, 52, 48],
        comps=["block", "stabs", "broken"], stabs=[[0, 1.5, 2.5], [0.5, 2, 3], [0, 1.75, 3]],
        bass_lines=[ROOT_PUSH, [(0, 1.5, 0), (2.5, 0.5, 7), (3, 0.8, 0)], ROOT_HOLD,
                    [(0, 0.9, 0), (1, 0.4, 0), (2, 1.2, 7), (3.5, 0.4, 0)]],
        drums=[{36: [0, 2.5], 37: [1, 3], 42: EIGHTHS}, {36: [0, 1.75, 2.5], 38: [1, 3], 42: EIGHTHS},
               {36: [0, 2.5, 3.25], 37: [1, 3], 42: [0, 1, 2, 3], 46: [3.5]}, {36: [0, 0.75, 2.5], 38: [1, 3], 42: EIGHTHS},
               {36: [0, 2], 38: [3], 42: EIGHTHS}],
        reverb={0: 70, 1: 20, 2: 50, 3: 80}, fill_chance=0.4, fills=SNARES),
    "synthwave": Mood(
        modes=["minor", "minor", "major"], sizes=[4, 4, 8],
        progs=[[0, 5, 2, 6], [0, 4, 5, 6], [5, 6, 4, 0], [0, 6, 5, 6], [5, 3, 0, 4], [0, 2, 5, 6]],
        keys=[89, 88, 95, 81], bass=[38, 39, 87], tune=[81, 80, 62], pad=[89, 90, 95],
        comps=["arp", "arp", "block", "eighths"],
        bass_lines=[OCTAVES, EIGHTH_ROOTS, [(x / 4, 0.2, 0) for x in range(16)]],
        drums=[{36: [0, 1, 2, 3], 40: [1, 3], 42: [0.5, 1.5, 2.5, 3.5]}, {36: [0, 1, 2, 3], 40: [1, 3], 42: SIXTEENTHS},
               {36: [0, 2.5], 40: [2], 42: EIGHTHS}, {36: [0, 1.5, 2], 40: [1, 3], 46: [0.5, 1.5, 2.5, 3.5]}],
        reverb={0: 90, 1: 15, 2: 60, 3: 90}, tune_chance=0.6, pad_chance=0.6, fill_chance=0.5),
    "chiptune": Mood(
        modes=["major", "minor"], sizes=[2, 4, 4],
        progs=[[0, 5, 3, 4], [5, 3, 4, 2], [0, 3, 4, 0], [0, 4, 5, 3], [5, 4, 3, 4], [0, 2, 3, 4]],
        keys=[80, 81], bass=[80, 81, 38], tune=[80, 81, 82], pad=[80],
        comps=["arp", "arp", "eighths"], bass_lines=[OCTAVES, EIGHTH_ROOTS, ROOT_FIFTH],
        drums=[{36: [0, 2], 40: [1, 3], 42: [0.5, 1.5, 2.5, 3.5]}, {36: [0, 1.5, 2], 40: [1, 3], 42: SIXTEENTHS},
               {36: [0, 1, 2, 3], 40: [1, 3], 42: EIGHTHS}],
        reverb={0: 10, 1: 0, 2: 10, 3: 10}, tune_chance=0.85, pad_chance=0.2, fill_chance=0.5,
        fills=[[50, 48, 47, 45], [40, 40, 40, 40]], tune_octave=12),
    "rock": Mood(
        modes=["minor", "mixolydian", "major"], sizes=[4, 4, 8, 2],
        progs=[[0, 5, 2, 6], [0, 6, 5, 6], [0, 3, 4, 3], [5, 3, 0, 4], [0, 6, 3, 0], [0, 2, 3, 4]],
        keys=[29, 30], bass=[34, 33], tune=[30, 29, 81], pad=[48, 19],
        comps=["power"], bass_lines=[EIGHTH_ROOTS, QUARTERS, [(0, 0.4, 0), (0.5, 0.4, 0), (1, 0.4, 0), (1.5, 0.4, 0),
                                                              (2, 0.4, 0), (2.5, 0.4, 7), (3, 0.4, 0), (3.5, 0.4, 12)]],
        drums=[{36: [0, 2, 2.5], 38: [1, 3], 42: EIGHTHS}, {36: [0, 0.5, 2, 2.5], 38: [1, 3], 51: EIGHTHS},
               {36: [0, 1.5, 2.5], 38: [1, 3], 42: EIGHTHS}, {36: [0, 1, 2, 3], 38: [1, 3], 46: EIGHTHS}],
        reverb={0: 25, 1: 10, 2: 40, 3: 50}, tune_chance=0.5, pad_chance=0.3, fill_chance=0.7),
    "house": Mood(
        modes=["minor", "dorian", "major"], sizes=[4, 8], notes=4,
        progs=[[0, 3, 6, 2], [0, 5, 6, 4], [5, 6, 0, 0], [3, 4, 5, 5], [0, 6, 5, 6]],
        keys=[0, 1, 4, 81], bass=[38, 39], tune=[80, 81, 4], pad=[89, 91],
        comps=["stabs", "stabs", "offbeat"], stabs=[[0.5, 1.5, 2.5, 3.5], [0.5, 1.75, 2.5, 3.25], [0.75, 2.75]],
        bass_lines=[OFFBEATS, OCTAVES, [(0.5, 0.4, 0), (1.5, 0.4, 0), (2.5, 0.4, 12), (3.5, 0.4, 0)]],
        drums=[{36: [0, 1, 2, 3], 39: [1, 3], 46: [0.5, 1.5, 2.5, 3.5]},
               {36: [0, 1, 2, 3], 39: [1, 3], 46: [0.5, 1.5, 2.5, 3.5], 42: SIXTEENTHS},
               {36: [0, 1, 2, 3], 39: [1, 3], 42: EIGHTHS, 54: [0.5, 1.5, 2.5, 3.5]}],
        reverb={0: 50, 1: 10, 2: 40, 3: 80}, tune_chance=0.5, fill_chance=0.3, fills=SNARES),
    "bossa": Mood(
        modes=["major", "dorian"], notes=4, sizes=[2, 4, 4],
        progs=[[1, 4, 0, 5], [0, 5, 1, 4], [3, 4, 2, 5], [0, 3, 1, 4], [2, 5, 1, 4]],
        keys=[24, 25], bass=[32, 33], tune=[73, 65, 11, 24], pad=[48, 52],
        comps=["stabs"], stabs=[[0, 1.5, 2.5], [0, 1, 2.5], [0.5, 1.5, 3], [0, 0.75, 2, 3.25]],
        bass_lines=[[(0, 0.9, 0), (1.5, 0.5, 7), (2, 0.9, 7), (3.5, 0.5, 0)], [(0, 1.4, 0), (1.5, 0.5, 7), (2, 1.4, 0)],
                    [(0, 0.9, 0), (1, 0.4, 7), (2, 0.9, 0), (3, 0.9, 7)]],
        drums=[{37: [0, 0.75, 1.5, 2.5, 3.25], 70: SIXTEENTHS}, {75: [0, 0.75, 1.5, 2.5, 3.25], 70: EIGHTHS},
               {36: [0, 1.5, 2, 3.5], 37: [0.75, 2.5], 70: SIXTEENTHS}],
        reverb={0: 45, 1: 15, 2: 50, 3: 70}, pad_chance=0.3),
    "playful": Mood(
        modes=["major"], sizes=[2, 4, 4],
        progs=[[0, 3, 4, 0], [0, 5, 3, 4], [3, 4, 0, 5], [0, 4, 3, 4], [0, 1, 4, 0]],
        keys=[9, 13, 12, 11], bass=[33, 32, 58], tune=[73, 9, 13, 71], pad=[24],
        comps=["broken", "offbeat", "stabs"], stabs=[[0, 1.5, 2.5], [0.5, 1.5, 2.5, 3.5]],
        bass_lines=[ROOT_FIFTH, [(0, 0.4, 0), (1, 0.4, 7), (1.5, 0.4, 7), (2, 0.4, 0), (3, 0.4, 7)], QUARTERS],
        drums=[{36: [0, 2], 39: [1, 3], 37: [0.5, 1.5, 2.5, 3.5]}, {36: [0, 2], 39: [1, 3], 56: [0, 1, 2, 3]},
               {36: [0, 1.5, 2], 39: [1, 3], 42: EIGHTHS}],
        reverb={0: 40, 1: 10, 2: 30, 3: 30}, tune_chance=0.8, pad_chance=0.2, fill_chance=0.4),
    "elegant": Mood(
        modes=["major", "major", "minor"], notes=4, sizes=[4, 8],
        progs=[[0, 5, 3, 4], [1, 4, 0, 5], [3, 2, 1, 4], [0, 3, 1, 4], [5, 3, 1, 4]],
        keys=[0, 46], bass=[42, 32], tune=[40, 73, 71], pad=[48, 49],
        comps=["broken", "broken", "block"], bass_lines=[ROOT_HOLD, [(0, 1.8, 0), (2, 1.8, 7)]],
        drums=DRUMLESS, reverb={0: 60, 1: 60, 2: 70, 3: 80}, tune_chance=0.6, pad_chance=0.8,
        rhythms=[[0, 1.5, 2, 3], [0, 2, 3], [0, 1, 2, 3], [0.5, 1, 2, 3.5]], loudness=0.9),
    "zen": Mood(
        modes=["penta", "minor_penta"], sizes=[4, 8],
        progs=[[0, 3, 1, 4], [0, 2, 3, 1], [3, 1, 0, 4], [0, 4, 3, 1]],
        keys=[89, 94, 91, 92], bass=[89, 95], tune=[108, 8, 14, 79, 77], pad=[52, 91],
        comps=["block"], bass_lines=[ROOT_HOLD], drums=DRUMLESS, reverb={0: 100, 1: 80, 2: 90, 3: 100},
        tune_chance=0.9, pad_chance=0.4, rhythms=SPARSE, tune_octave=12, loudness=0.8),
    "funk": Mood(
        modes=["minor", "dorian"], sizes=[4, 8], swing=(0.5, 0.54),
        progs=[[0, 0, 5, 6], [0, 5, 2, 6], [0, 3, 0, 4], [0, 6, 5, 6]],
        keys=[61, 62, 63, 81], bass=[38, 39], tune=[81, 80, 56],
        comps=["stabs"], stabs=[[1.5, 3.5], [0.75, 2.5], [1.5, 2.75, 3.5], [0.5, 2.25, 3.5]],
        bass_lines=[[(0, 0.7, 0), (1.5, 0.4, 0)], [(0, 0.4, 0), (0.75, 0.4, 0), (2, 0.5, 0), (2.75, 0.4, 12)],
                    [(0, 0.7, 0), (1.5, 0.4, 0), (2.75, 0.4, 7)]],
        drums=[{36: [0, 2], 45: [0.75, 2.75], 50: [1.5, 3.5], 39: [1, 3]},
               {36: [0, 2], 45: [0.75, 2.75], 50: [1.5, 3.5], 39: [1, 3], 70: SIXTEENTHS},
               {36: [0, 0.75, 2], 37: [1.5, 3.5], 39: [1, 3], 42: EIGHTHS}],
        reverb={0: 30, 1: 0, 2: 40}, tune_chance=0.5, pad_chance=0, fill_chance=0.3, fills=[[45, 45, 50, 50]]),
    "sertanejo": Mood(
        modes=["major"], sizes=[4, 8, 4],
        progs=[[0, 4, 5, 3], [0, 3, 4, 0], [5, 3, 0, 4], [0, 5, 3, 4], [0, 4, 3, 4]],
        keys=[25, 24], bass=[32, 33], tune=[21, 22, 40, 25], pad=[21, 19],
        comps=["strum"], bass_lines=[ROOT_FIFTH, [(0, 0.8, 0), (1, 0.4, 7), (1.5, 0.4, 7), (2, 0.8, 0), (3, 0.8, 7)]],
        drums=[{36: [0, 2], 37: [1, 3], 70: [0.5, 1.5, 2.5, 3.5]}, {36: [0, 2], 37: [1, 3], 42: EIGHTHS},
               {36: [0, 1.5, 2], 38: [1, 3], 70: SIXTEENTHS}],
        reverb={0: 35, 1: 10, 2: 40, 3: 40}, pad_chance=0.4, fill_chance=0.3, fills=SNARES),
    "trap": Mood(
        modes=["minor", "phrygian"], sizes=[4, 8],
        progs=[[0, 5, 6, 4], [0, 0, 5, 6], [0, 3, 5, 4], [0, 1, 0, 6]],
        keys=[90, 95, 89, 48], bass=[38], tune=[11, 14, 9, 79],
        comps=["block"], bass_lines=[[(0, 2.8, 0)], [(0, 1.4, 0), (1.75, 1.2, 0)], [(0, 0.9, 0), (2.5, 1.2, 0)]],
        drums=[{36: [0, 2.5], 39: [2], 42: EIGHTHS},
               {36: [0, 0.75, 2.5], 39: [2], 42: [0, 0.5, 1, 1.5, 2, 2.5, 3, 3.25, 3.5, 3.75]},
               {36: [0, 1.75, 2.5, 3.25], 39: [2], 42: [0, 0.5, 1, 1.5, 2, 2.5, 3, 3.167, 3.333, 3.5, 3.667, 3.833]}],
        reverb={0: 70, 1: 0, 2: 60}, tune_chance=0.7, pad_chance=0, rhythms=SPARSE + RHYTHMS[:3], tune_octave=12),
    "jazz": Mood(
        modes=["major", "dorian"], notes=4, sizes=[4, 4, 8, 2], swing=(0.62, 0.67),
        progs=[[1, 4, 0, 5], [0, 5, 1, 4], [2, 5, 1, 4], [0, 3, 1, 4], [3, 6, 2, 5]],
        keys=[0, 4, 11], bass=[32], tune=[65, 66, 59, 11], pad=[48],
        comps=["stabs"], stabs=[[0.67, 2.67], [1.67, 3], [0, 1.67, 3.67], [0.5, 2]],
        bass_lines=[[(0, 0.9, 0), (1, 0.9, 4), (2, 0.9, 7), (3, 0.9, 9)], [(0, 0.9, 0), (1, 0.9, 2), (2, 0.9, 4), (3, 0.9, 5)],
                    [(0, 0.9, 0), (1, 0.9, 7), (2, 0.9, 12), (3, 0.9, 10)]],
        drums=[{51: [0, 1, 1.67, 2, 3, 3.67], 44: [1, 3]}, {51: [0, 1, 1.67, 2, 3, 3.67], 44: [1, 3], 38: [1.67, 3.67]},
               {51: [0, 1, 2, 3], 44: [1, 3], 36: [0]}],
        reverb={0: 45, 1: 15, 2: 50, 3: 60}, pad_chance=0.2),
    "reggae": Mood(
        modes=["major", "minor"], sizes=[4, 8], swing=(0.5, 0.58),
        progs=[[0, 3, 4, 3], [0, 5, 3, 4], [0, 6, 0, 6], [0, 3, 0, 4]],
        keys=[16, 27, 17, 18], bass=[33, 34], tune=[56, 22, 73], pad=[16],
        comps=["offbeat"], bass_lines=[[(0, 0.5, 0), (1.5, 0.5, 7), (2, 0.5, 12), (3, 0.5, 10)],
                                       [(0, 0.5, 0), (0.5, 0.4, 0), (2, 0.5, 7), (3.5, 0.4, 5)], [(0, 1.4, 0), (2, 1.4, 7)]],
        drums=[{36: [2], 37: [2], 42: EIGHTHS}, {36: [0, 1, 2, 3], 37: [2], 42: EIGHTHS}, {36: [0, 2], 38: [2], 42: EIGHTHS}],
        reverb={0: 40, 1: 10, 2: 40, 3: 40}, tune_chance=0.5, pad_chance=0.3, fill_chance=0.2, fills=SNARES),
    "disco": Mood(
        modes=["minor", "major", "dorian"], sizes=[4, 8],
        progs=[[0, 3, 6, 2], [0, 5, 3, 4], [1, 4, 0, 5], [0, 6, 5, 6]],
        keys=[48, 49, 28, 4], bass=[38, 33, 36], tune=[48, 61, 81], pad=[48, 49],
        comps=["stabs", "offbeat", "eighths"], stabs=[[0, 1.5], [1.5, 3.5], [0, 2.5]],
        bass_lines=[OCTAVES, [(0, 0.4, 0), (0.5, 0.4, 12), (1.5, 0.4, 12), (2, 0.4, 0), (2.5, 0.4, 12), (3.5, 0.4, 7)]],
        drums=[{36: [0, 1, 2, 3], 46: [0.5, 1.5, 2.5, 3.5], 39: [1, 3]},
               {36: [0, 1, 2, 3], 42: SIXTEENTHS, 39: [1, 3], 54: [0.5, 1.5, 2.5, 3.5]}],
        reverb={0: 60, 1: 10, 2: 50, 3: 70}, tune_chance=0.6, fill_chance=0.4),
    "cinematic": Mood(
        modes=["minor", "minor", "major"], sizes=[4, 8],
        progs=[[0, 5, 2, 6], [0, 3, 5, 4], [0, 5, 3, 4], [5, 6, 0, 0], [0, 6, 5, 4]],
        keys=[48, 49, 45, 46], bass=[47, 43, 48], tune=[60, 56, 57, 73, 40], pad=[48, 49, 52],
        comps=["block", "broken", "arp"], bass_lines=[[(0, 1, 0)], [(0, 1, 0), (3.5, 0.5, 0)], ROOT_HOLD],
        drums=[{}, {35: [0, 2.5]}, {35: [0], 47: [1.5, 3.5]}],
        reverb={0: 90, 1: 60, 2: 80, 3: 90}, tune_chance=0.6, pad_chance=0.8, fill_chance=0.3,
        rhythms=[[0, 2, 3], [0, 1.5, 2], [0, 3], [0, 1, 2, 3]]),
    "kids": Mood(
        modes=["major"], sizes=[2, 4, 4],
        progs=[[0, 3, 4, 0], [0, 5, 3, 4], [0, 4, 5, 3], [3, 4, 0, 0]],
        keys=[10, 13, 9, 12], bass=[45, 32, 58], tune=[10, 13, 79, 71], pad=[24],
        comps=["broken", "stabs", "offbeat"], stabs=[[0, 1, 2, 3], [0.5, 1.5, 2.5, 3.5]],
        bass_lines=[ROOT_FIFTH, QUARTERS],
        drums=[{36: [0, 2], 39: [1, 3], 70: [0.5, 1.5, 2.5, 3.5]}, {36: [0, 2], 39: [1, 3], 56: [0, 1, 2, 3]}],
        reverb={0: 50, 1: 20, 2: 40, 3: 30}, tune_chance=0.85, pad_chance=0.2, fill_chance=0.3),
    "christmas": Mood(
        modes=["major"], sizes=[4, 4, 8], swing=(0.5, 0.58),
        progs=[[0, 3, 4, 0], [0, 5, 1, 4], [0, 3, 0, 4], [3, 4, 2, 5], [0, 2, 3, 4]],
        keys=[8, 9, 10, 46], bass=[45, 32, 33], tune=[10, 8, 73, 71], pad=[48, 49, 52],
        comps=["broken", "arp", "block"], bass_lines=[QUARTERS, ROOT_FIFTH, ROOT_HOLD],
        drums=[{54: EIGHTHS, 36: [0, 2]}, {54: SIXTEENTHS, 36: [0, 2]}, {54: EIGHTHS, 36: [0, 2], 39: [1, 3]}],
        reverb={0: 60, 1: 20, 2: 60, 3: 80}, tune_chance=0.8, pad_chance=0.6, fill_chance=0.2),
    "piano": Mood(
        modes=["major", "major", "minor"], notes=4, sizes=[4, 8],
        progs=[[0, 5, 3, 4], [3, 0, 5, 4], [0, 3, 1, 4], [5, 3, 0, 4], [3, 4, 2, 5]],
        keys=[0, 1], bass=[0], tune=[0], pad=[89, 88, 48],
        comps=["broken", "arp", "block"],
        bass_lines=[ROOT_HOLD, [(0, 1.8, 0), (2, 1.8, 7)], [(0, 1, 0), (1, 1, 7), (2, 1, 12), (3, 1, 7)]],
        drums=DRUMLESS, reverb={0: 70, 1: 60, 2: 70, 3: 90}, tune_chance=0.7, pad_chance=0.4,
        rhythms=[[0, 1.5, 2, 3], [0, 2, 3], [0, 1, 2, 3], [0.5, 1, 2, 3.5]], tune_octave=12, loudness=0.85),
    "pop": Mood(
        modes=["major", "major", "minor"], sizes=[2, 4, 4, 8], swing=(0.5, 0.56),
        progs=[[0, 4, 5, 3], [3, 0, 4, 5], [0, 5, 3, 4], [5, 3, 0, 4], [0, 3, 5, 4], [0, 4, 3, 4], [1, 4, 0, 5],
               [0, 2, 3, 4], [3, 4, 5, 5]],
        keys=[12, 0, 24, 4, 46], bass=[34, 33, 38], tune=[80, 12, 81, 9, 73], pad=[89, 90, 50],
        comps=["eighths", "offbeat", "arp"], bass_lines=[QUARTERS, EIGHTH_ROOTS, OCTAVES],
        drums=[{36: [0, 2], 39: [1, 3], 70: SIXTEENTHS}, {36: [0, 1, 2, 3], 39: [1, 3], 42: [0.5, 1.5, 2.5, 3.5]},
               {36: [0, 1.5, 2.5], 39: [1, 3], 54: EIGHTHS}, {36: [0, 0.75, 2], 39: [1, 3], 70: SIXTEENTHS},
               {36: [0, 2.5], 39: [2], 42: SIXTEENTHS}],
        reverb={0: 50, 1: 15, 2: 40, 3: 70}, fill_chance=0.6),
}


def _pitch(base: int, scale: list[int], degree: int) -> int:
    n = len(scale)
    return base + scale[degree % n] + 12 * (degree // n)


def _pacing(rng: random.Random, beats: int, sizes: list[int]) -> list[int]:
    """Chord lengths in beats that fill the loop exactly, at least two chords."""
    while True:
        lengths, total = [], 0
        while total < beats:
            d = rng.choice([s for s in sizes if total + s <= beats] or [beats - total])
            lengths.append(d)
            total += d
        if len(lengths) >= 2:
            return lengths


def _swing(beat: float, amount: float) -> float:
    return int(beat) + amount if abs(beat % 1 - 0.5) < 1e-6 else beat


def compose(style: str):
    """The style's elaborate composer: (rng, beats) -> Loop, like the simple ones."""
    mood = MOODS[style]

    def make(rng: random.Random, beats: int) -> Loop:
        key = rng.randint(-5, 6)
        scale = SCALES[rng.choice(mood.modes)]
        n = len(scale)
        prog = rng.choice(mood.progs)
        lengths = _pacing(rng, beats, mood.sizes)
        sw = rng.uniform(*mood.swing)
        comp = rng.choice(mood.comps)
        bass_line = rng.choice(mood.bass_lines)
        stabs = rng.choice(mood.stabs)
        arp = rng.choice(["up", "down", "updown"])
        ups = rng.choice([[0.5, 1.5, 2.5, 3.5], [1.5, 3.5], [0.5, 1.5, 3.5]])
        chug = rng.random() < 0.5
        tune_on = rng.random() < mood.tune_chance
        pad_on = bool(mood.pad) and rng.random() < mood.pad_chance
        loop = Loop(programs={0: rng.choice(mood.keys), 1: rng.choice(mood.bass), 2: rng.choice(mood.tune)},
                    reverb=dict(mood.reverb))
        if pad_on:
            loop.programs[3] = rng.choice(mood.pad)

        def at(beat: float) -> float:  # a touch off the grid, like a player
            return max(0.0, beat + rng.uniform(-0.015, 0.015))

        def vel(v: float) -> int:
            return round((v + rng.randint(-10, 10)) * mood.loudness)

        chords = []
        b = 0
        for i, d in enumerate(lengths):
            deg = prog[i % len(prog)]
            low = deg + n if deg < 3 else deg  # keeps the chords around the middle of the keyboard
            voicing = [_pitch(48 + key, scale, low + 2 * k) for k in range(mood.notes)]
            root = _pitch(36 + key, scale, deg)
            chords.append((b, deg))
            _comp(comp, loop, b, d, voicing, root, at, vel, sw, stabs, arp, ups, chug)
            if pad_on:
                for p in voicing[:3]:
                    loop.note(3, p - 12, b, d - 0.05, vel(40))
            for bar in range(0, d, 4):
                for x, length, step in bass_line:
                    if bar + x < d:
                        loop.note(1, root + step, at(b + bar + x), length, vel(82))
            b += d
        if tune_on:
            _tune(loop, rng, beats, chords, scale, key + mood.tune_octave, rng.choice(mood.rhythms), sw, at, vel)
        _drums(loop, rng, beats, mood, sw, at, vel)
        return loop

    return make


def _comp(kind, loop, b, d, voicing, root, at, vel, sw, stabs, arp, ups, chug) -> None:
    """One chord, `d` beats from beat `b`, played as `kind`."""
    tones = voicing + [voicing[0] + 12]
    if kind == "block":
        for k, p in enumerate(voicing):
            loop.note(0, p, b + k * 0.03, d - 0.1, vel(52))
    elif kind == "stabs":
        for bar in range(0, d, 4):
            for x in stabs:
                if bar + x < d:
                    start = at(b + bar + _swing(x, sw))
                    for k, p in enumerate(voicing):
                        loop.note(0, p, start + k * 0.015, 0.5, vel(62))
    elif kind == "broken":
        for e in range(d * 2):
            loop.note(0, voicing[[0, 2, 1, 3, 2, 1][e % 6] % len(voicing)], at(b + _swing(e / 2, sw)), 0.9, vel(50))
    elif kind == "eighths":
        for e in range(d * 2):
            loop.note(0, tones[[0, 2, 1, 2, 0, 2, 1, 3][e % 8]] + 12, at(b + _swing(e / 2, sw)), 0.45, vel(68))
    elif kind == "offbeat":
        for q in range(d):
            for p in voicing:
                loop.note(0, p + 12, at(b + q + _swing(0.5, sw)), 0.3, vel(60))
    elif kind == "arp":
        order = {"up": tones, "down": tones[::-1], "updown": tones + tones[-2:0:-1]}[arp]
        for e in range(d * 4):
            loop.note(0, order[e % len(order)] + 12, at(b + e / 4), 0.2, vel(52 + (12 if e % 4 == 0 else 0)))
    elif kind == "strum":
        for q in range(d):
            for k, p in enumerate(tones):
                loop.note(0, p, at(b + q) + k * 0.015, 0.45, vel(68))
            if q % 4 + 0.5 in ups:
                for k, p in enumerate(reversed(voicing)):
                    loop.note(0, p + 12, at(b + q + _swing(0.5, sw)) + k * 0.012, 0.3, vel(48))
    elif kind == "power":
        for e in range(d * 2):
            if chug or e % 2 == 0:
                for p in (root + 12, root + 19, root + 24):  # root, fifth, octave
                    loop.note(0, p, at(b + e / 2), 0.45, vel(80 if e % 2 == 0 else 65))


def _tune(loop, rng, beats, chords, scale, key, rhythm, sw, at, vel) -> None:
    """A one-bar tune moved onto each bar's chord; its last note leads back into the first."""
    n = len(scale)
    steps = [rng.choice([-2, -1, -1, 1, 1, 2, 0]) for _ in rhythm]
    bars = beats // 4
    first = None
    for bar in range(bars):
        start = bar * 4
        deg = next(d for b, d in reversed(chords) if b <= start) + n + rng.choice([0, 2])
        notes = []
        for x, s in zip(rhythm, steps):
            deg += s
            notes.append((x, deg))
        if bar % 2 == 1 and rng.random() < 0.5:  # a small change on the repeat
            j = rng.randrange(len(notes))
            notes[j] = (notes[j][0], notes[j][1] + rng.choice([-1, 1]))
        if first is None:
            first = notes[0][1]
        if bar == bars - 1 and len(notes) > 1:
            notes[-1] = (notes[-1][0], first + rng.choice([-1, 1]))
        for j, (x, d) in enumerate(notes):
            end = notes[j + 1][0] if j + 1 < len(notes) else 4
            loop.note(2, _pitch(60 + key, scale, d), at(start + _swing(x, sw)), max(0.2, end - x - 0.05), vel(72))


def _drums(loop, rng, beats, mood, sw, at, vel) -> None:
    pattern = rng.choice(mood.drums)
    if not pattern:
        return
    bars = beats // 4
    fill = rng.random() < mood.fill_chance
    sparse = bars >= 4 and rng.random() < 0.4  # the first half without kick and snare, the second half lands
    for bar in range(bars):
        for drum, hits in pattern.items():
            if sparse and bar < bars // 2 and drum in (35, 36, 38, 39, 40):
                continue
            for x in hits:
                if fill and bar == bars - 1 and x >= 3:
                    continue
                loop.note(DRUMS, drum, at(bar * 4 + _swing(x, sw)), 0.2, vel(VELOCITY.get(drum, 60)))
    if fill:
        for k, drum in enumerate(rng.choice(mood.fills)):
            loop.note(DRUMS, drum, (bars - 1) * 4 + 3 + k / 4, 0.2, vel(70 + k * 8))
        loop.note(DRUMS, 49, 0, 1.5, vel(70))  # the crash the fill lands on
