"""Background music for the product videos, composed here so it fits the video exactly and loops cleanly.

Each niche has its own style (lo-fi for the home, synthwave for tech, pop for beauty...); a random seed varies
the key, chords, instruments and patterns, so every video gets a different track. The notes are written as
MIDI (mido) and played by FluidSynth with the FluidR3 General MIDI sound font, both installed in the image.

Seamless loop: the tempo is set so a whole number of bars fills the video, the loop is rendered three times
and the middle copy is kept. It starts with the previous copy's reverb tail already sounding and ends right
where the next copy begins, so the end flows into the start with no cut. Nothing in the sound runs on a clock of
its own (see synth()), so every copy is identical.
"""

import random
import re
import subprocess
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import mido

FLUIDSYNTH = "fluidsynth"
FFMPEG = "ffmpeg"
SOUND_FONT = "/usr/share/sounds/sf2/FluidR3_GM.sf2"
RATE = 48_000  # what Meta and YouTube recommend
LOUDNESS = -16.0  # LUFS, about where the platforms play music
PEAK = -1.0  # dBFS ceiling
TPB = 480
DRUMS = 9
# The room: two seconds of decaying stereo noise, the same every time (an impulse response for afir).
ROOM = ("anoisesrc=r=48000:d=2:c=pink:seed=1[rl];anoisesrc=r=48000:d=2:c=pink:seed=2[rr];"
        "[rl][rr]amerge=inputs=2,lowpass=f=5000,afade=t=out:st=0:d=2:curve=exp")
WET = 0.0045  # the room's level next to the dry sound: about what FluidSynth's own reverb gave


class MusicError(Exception):
    """The music couldn't be made."""


@dataclass
class Loop:
    """One loop's notes: (channel, pitch, beat, length in beats, velocity)."""

    programs: dict[int, int] = field(default_factory=dict)
    reverb: dict[int, int] = field(default_factory=dict)
    notes: list[tuple[int, int, float, float, int]] = field(default_factory=list)

    def note(self, ch: int, pitch: int, beat: float, dur: float, vel: float) -> None:
        self.notes.append((ch, pitch, beat, dur, max(1, min(127, int(vel)))))


Chord = tuple[int, list[int]]  # bass root, voicing


def _lofi(rng: random.Random, beats: int) -> Loop:
    progressions: list[list[Chord]] = [
        [(41, [53, 57, 60, 64]), (40, [52, 55, 59, 62]), (38, [50, 53, 57, 60]), (36, [48, 52, 55, 59])],
        [(38, [50, 53, 57, 60]), (43, [53, 55, 59, 62]), (36, [48, 52, 55, 59]), (45, [52, 55, 57, 60])],
        [(45, [52, 55, 57, 60]), (38, [50, 53, 57, 60]), (43, [53, 55, 59, 62]), (36, [48, 52, 55, 59])],
    ]
    key = rng.randint(-3, 3)
    loop = Loop(programs={0: rng.choice([4, 5, 0]), 1: rng.choice([33, 32])}, reverb={0: 70, 1: 20})
    kicks = rng.choice([[0, 2.5], [0, 1.75, 2.5], [0, 2.5, 3.25]])
    swing = rng.uniform(0.55, 0.62)
    snare = rng.choice([37, 38])
    slot = beats / 4
    for i, (root, voicing) in enumerate(rng.choice(progressions)):
        b = i * slot
        for k, p in enumerate(voicing):
            loop.note(0, p + key, b + k * 0.03, slot - 0.1, 52 + rng.randint(-6, 6))
        loop.note(1, root + key, b, 1.2, 80)
        loop.note(1, root + key, b + 1.5, 0.4, 62)
    for bar in range(beats // 4):
        for k in kicks:
            loop.note(DRUMS, 36, bar * 4 + k, 0.3, 90 if k == 0 else 70)
    for beat in range(beats):
        if beat % 2:
            loop.note(DRUMS, snare, beat, 0.3, 70)
        loop.note(DRUMS, 42, beat, 0.2, 45 + rng.randint(-8, 8))
        loop.note(DRUMS, 42, beat + swing, 0.2, 32 + rng.randint(-8, 8))
    return loop


def _synthwave(rng: random.Random, beats: int) -> Loop:
    progressions: list[list[Chord]] = [
        [(45, [57, 60, 64]), (41, [53, 57, 60]), (48, [55, 60, 64]), (43, [55, 59, 62])],
        [(45, [57, 60, 64]), (40, [55, 59, 64]), (41, [53, 57, 60]), (43, [55, 59, 62])],
        [(41, [53, 57, 60]), (43, [55, 59, 62]), (40, [55, 59, 64]), (45, [57, 60, 64])],
    ]
    key = rng.randint(-3, 3)
    loop = Loop(programs={0: rng.choice([89, 88, 95]), 1: rng.choice([38, 39]), 2: rng.choice([81, 80])},
                reverb={0: 90, 1: 15, 2: 60})
    arp = rng.choice(["up", "updown", "down"])
    hats16 = rng.random() < 0.5
    slot = beats / 4
    for i, (root, voicing) in enumerate(rng.choice(progressions)):
        b = i * slot
        for p in voicing:
            loop.note(0, p + key, b, slot - 0.05, 55)
        for e in range(int(slot * 2)):
            loop.note(1, root - 12 + key + (12 if e % 2 else 0), b + e / 2, 0.4, 85)
        tones = voicing + [voicing[0] + 12]
        order = {"up": tones, "down": tones[::-1], "updown": tones + tones[-2:0:-1]}[arp]
        for e in range(int(slot * 4)):
            loop.note(2, order[e % len(order)] + 12 + key, b + e / 4, 0.2, 40 + (12 if e % 4 == 0 else 0))
    for beat in range(beats):
        loop.note(DRUMS, 36, beat, 0.3, 100)
        if beat % 2:
            loop.note(DRUMS, 40, beat, 0.3, 85)
        for x in ([0.5] if not hats16 else [0.25, 0.5, 0.75]):
            loop.note(DRUMS, 42, beat + x, 0.2, 55 if x == 0.5 else 35)
    return loop


def _pop(rng: random.Random, beats: int) -> Loop:
    progressions: list[list[Chord]] = [
        [(48, [60, 64, 67]), (43, [55, 59, 62]), (45, [57, 60, 64]), (41, [53, 57, 60])],
        [(41, [53, 57, 60]), (48, [60, 64, 67]), (43, [55, 59, 62]), (45, [57, 60, 64])],
        [(48, [60, 64, 67]), (45, [57, 60, 64]), (41, [53, 57, 60]), (43, [55, 59, 62])],
    ]
    key = rng.randint(-3, 3)
    loop = Loop(programs={0: rng.choice([12, 11, 108]), 1: rng.choice([34, 33])}, reverb={0: 50, 1: 15})
    pattern = rng.choice([[0, 2, 1, 2, 0, 2, 1, 3], [0, 1, 2, 3, 2, 1, 0, 2], [0, 2, 3, 2, 1, 2, 3, 1]])
    slot = beats / 4
    for i, (root, voicing) in enumerate(rng.choice(progressions)):
        b = i * slot
        tones = voicing + [voicing[0] + 12]
        for e in range(int(slot * 2)):
            loop.note(0, tones[pattern[e % 8]] + 12 + key, b + e / 2, 0.45, 70 + rng.randint(-8, 8))
        for q in range(int(slot)):
            loop.note(1, root - 12 + key, b + q, 0.8, 85 if q == 0 else 70)
    for beat in range(beats):
        loop.note(DRUMS, 36 if beat % 2 == 0 else 39, beat, 0.3, 90 if beat % 2 == 0 else 80)  # kick, clap
        for x in range(4):
            loop.note(DRUMS, 70, beat + x / 4, 0.1, 30 + (15 if x == 2 else 0))  # shaker
    return loop


def _chiptune(rng: random.Random, beats: int) -> Loop:
    progressions: list[list[Chord]] = [
        [(45, [57, 60, 64]), (41, [53, 57, 60]), (43, [55, 59, 62]), (40, [52, 56, 59])],
        [(48, [60, 64, 67]), (45, [57, 60, 64]), (41, [53, 57, 60]), (43, [55, 59, 62])],
        [(45, [57, 60, 64]), (43, [55, 59, 62]), (41, [53, 57, 60]), (43, [55, 59, 62])],
    ]
    key = rng.randint(-3, 3)
    loop = Loop(programs={0: 80, 1: 80, 2: 81}, reverb={0: 10, 1: 0, 2: 10})  # square waves, a saw on top
    arp = rng.choice([[0, 1, 2, 3], [0, 2, 1, 3], [3, 2, 1, 0]])
    slot = beats / 4
    for i, (root, voicing) in enumerate(rng.choice(progressions)):
        b = i * slot
        tones = voicing + [voicing[0] + 12]
        for e in range(int(slot * 4)):
            loop.note(0, tones[arp[e % 4]] + 12 + key, b + e / 4, 0.2, 55)
        for e in range(int(slot * 2)):
            loop.note(1, root - 12 + key + (12 if e % 2 else 0), b + e / 2, 0.3, 75)
        loop.note(2, voicing[-1] + 24 + key, b, min(slot, 2) - 0.1, 45)
    for beat in range(beats):
        loop.note(DRUMS, 36 if beat % 2 == 0 else 40, beat, 0.2, 90)
        loop.note(DRUMS, 42, beat + 0.5, 0.1, 50)
    return loop


def _rock(rng: random.Random, beats: int) -> Loop:
    progressions: list[list[Chord]] = [
        [(40, []), (36, []), (43, []), (38, [])],
        [(45, []), (41, []), (36, []), (43, [])],
        [(40, []), (43, []), (45, []), (43, [])],
    ]
    key = rng.randint(-2, 2)
    loop = Loop(programs={0: rng.choice([29, 30]), 1: 34}, reverb={0: 25, 1: 10})
    chug = rng.random() < 0.5
    slot = beats / 4
    for i, (root, _) in enumerate(rng.choice(progressions)):
        b = i * slot
        power = [root + 12, root + 19, root + 24]  # root, fifth, octave
        for e in range(int(slot * 2)):
            if chug or e % 2 == 0:
                for p in power:
                    loop.note(0, p + key, b + e / 2, 0.45, 80 if e % 2 == 0 else 65)
            loop.note(1, root + key, b + e / 2, 0.45, 85)
    loop.note(DRUMS, 49, 0, 1, 80)  # crash on the loop's first beat
    for beat in range(beats):
        loop.note(DRUMS, 36 if beat % 2 == 0 else 38, beat, 0.3, 100 if beat % 2 == 0 else 95)
        if beat % 4 == 2:
            loop.note(DRUMS, 36, beat + 0.5, 0.3, 80)
        for x in (0, 0.5):
            loop.note(DRUMS, 42, beat + x, 0.2, 60)
    return loop


def _house(rng: random.Random, beats: int) -> Loop:
    progressions: list[list[Chord]] = [
        [(45, [57, 60, 64, 67]), (38, [53, 57, 60, 62]), (43, [53, 55, 59, 62]), (36, [52, 55, 59, 60])],
        [(41, [57, 60, 64, 65]), (43, [55, 59, 62, 65]), (45, [55, 57, 60, 64]), (45, [55, 57, 60, 64])],
        [(38, [53, 57, 60, 62]), (45, [55, 57, 60, 64]), (41, [57, 60, 64, 65]), (43, [55, 59, 62, 65])],
    ]
    key = rng.randint(-3, 3)
    loop = Loop(programs={0: rng.choice([0, 1, 4]), 1: rng.choice([38, 39])}, reverb={0: 50, 1: 10})
    stabs = rng.choice([[0.5, 1.5, 2.5, 3.5], [0.5, 1.75, 2.5, 3.25]])
    slot = beats / 4
    for i, (root, voicing) in enumerate(rng.choice(progressions)):
        b = i * slot
        for s in stabs:
            if s < slot:
                for p in voicing:
                    loop.note(0, p + key, b + s, 0.25, 70)
        for e in range(int(slot * 2)):
            if e % 2:
                loop.note(1, root - 12 + key, b + e / 2, 0.4, 90)
    for beat in range(beats):
        loop.note(DRUMS, 36, beat, 0.3, 105)
        if beat % 2:
            loop.note(DRUMS, 39, beat, 0.3, 80)
        loop.note(DRUMS, 46, beat + 0.5, 0.25, 55)  # open hat on the offbeat
    return loop


def _bossa(rng: random.Random, beats: int) -> Loop:
    progressions: list[list[Chord]] = [
        [(36, [52, 55, 59, 64]), (45, [55, 61, 64, 67]), (38, [53, 57, 60, 65]), (43, [53, 59, 62, 65])],
        [(41, [52, 57, 60, 64]), (38, [53, 57, 60, 65]), (43, [53, 59, 62, 65]), (36, [52, 55, 59, 64])],
        [(38, [53, 57, 60, 65]), (43, [53, 59, 62, 65]), (36, [52, 55, 59, 64]), (45, [55, 60, 64, 67])],
    ]
    key = rng.randint(-3, 3)
    loop = Loop(programs={0: 24, 1: 32}, reverb={0: 45, 1: 15})  # nylon guitar, acoustic bass
    comp = rng.choice([[0, 1.5, 2.5], [0, 1, 2.5], [0.5, 1.5, 3]])  # the guitar's syncopated strums
    slot = beats / 4
    for i, (root, voicing) in enumerate(rng.choice(progressions)):
        b = i * slot
        for c in comp:
            if c < slot:
                for k, p in enumerate(voicing):
                    loop.note(0, p + key, b + c + k * 0.02, 0.45, 62)
        loop.note(1, root + key, b, 0.9, 85)
        if slot >= 2:
            loop.note(1, root + 7 + key, b + 1.5, 0.5, 70)
    clave = [0, 0.75, 1.5, 2.5, 3.25]
    for bar in range(beats // 4):
        for c in clave:
            loop.note(DRUMS, 37, bar * 4 + c, 0.2, 55)
    for beat in range(beats):
        for x in range(4):
            loop.note(DRUMS, 70, beat + x / 4, 0.1, 28 + (14 if x == 2 else 0))
    return loop


def _playful(rng: random.Random, beats: int) -> Loop:
    progressions: list[list[Chord]] = [
        [(48, [60, 64, 67]), (41, [53, 57, 60]), (43, [55, 59, 62]), (48, [60, 64, 67])],
        [(48, [60, 64, 67]), (45, [57, 60, 64]), (41, [53, 57, 60]), (43, [55, 59, 62])],
        [(41, [53, 57, 60]), (43, [55, 59, 62]), (48, [60, 64, 67]), (45, [57, 60, 64])],
    ]
    key = rng.randint(-2, 4)
    loop = Loop(programs={0: rng.choice([9, 13]), 1: 24, 2: 33}, reverb={0: 40, 1: 20, 2: 10})
    hop = rng.choice([[0, 1, 2, 1], [0, 2, 1, 2], [2, 1, 0, 1]])
    slot = beats / 4
    for i, (root, voicing) in enumerate(rng.choice(progressions)):
        b = i * slot
        for e in range(int(slot * 2)):
            loop.note(0, voicing[hop[e % 4]] + 12 + key, b + e / 2, 0.3, 65)
            if e % 2:
                for p in voicing:
                    loop.note(1, p - 12 + key, b + e / 2, 0.2, 50)  # short offbeat strums
        for q in range(int(slot)):
            loop.note(2, root - 12 + key + (7 if q % 2 else 0), b + q, 0.4, 80)  # root and fifth, bouncing
    for beat in range(beats):
        loop.note(DRUMS, 36 if beat % 2 == 0 else 39, beat, 0.2, 80)
        loop.note(DRUMS, 37, beat + 0.5, 0.1, 40)
    return loop


def _elegant(rng: random.Random, beats: int) -> Loop:
    progressions: list[list[Chord]] = [
        [(36, [60, 64, 67, 71]), (45, [60, 64, 67, 69]), (41, [60, 64, 65, 69]), (43, [59, 62, 67, 71])],
        [(38, [60, 62, 65, 69]), (43, [59, 62, 65, 67]), (36, [59, 60, 64, 67]), (45, [60, 64, 67, 69])],
        [(41, [60, 64, 65, 69]), (40, [59, 62, 64, 67]), (38, [60, 62, 65, 69]), (43, [59, 62, 65, 67])],
    ]
    key = rng.randint(-3, 3)
    loop = Loop(programs={0: 0, 1: rng.choice([48, 49]), 2: 42}, reverb={0: 60, 1: 80, 2: 60})
    figure = rng.choice([[0, 2, 1, 3, 2, 1], [0, 1, 2, 3, 2, 1], [0, 2, 3, 1, 3, 2]])
    slot = beats / 4
    for i, (root, voicing) in enumerate(rng.choice(progressions)):
        b = i * slot
        for e in range(int(slot * 2)):
            loop.note(0, voicing[figure[e % 6]] + key, b + e / 2, 0.9, 58 + (8 if e == 0 else 0))
        for p in voicing[:3]:
            loop.note(1, p - 12 + key, b, slot - 0.1, 45)
        loop.note(2, root + key, b, slot - 0.1, 60)
    return loop


def _zen(rng: random.Random, beats: int) -> Loop:
    roots = rng.choice([[48, 45, 41, 43], [50, 48, 45, 43], [45, 41, 48, 43]])
    key = rng.randint(-3, 3)
    loop = Loop(programs={0: rng.choice([89, 94, 91]), 1: rng.choice([108, 8, 14])}, reverb={0: 100, 1: 90})
    pentatonic = [72, 74, 76, 79, 81, 84]
    slot = beats / 4
    for i, root in enumerate(roots):
        b = i * slot
        for p in (root, root + 7, root + 16):
            loop.note(0, p + key, b, slot - 0.05, 50)
    for _ in range(max(3, beats // 2)):  # a few bells at seeded moments
        loop.note(1, rng.choice(pentatonic) + key, rng.randrange(beats * 2) / 2, 1.5, rng.randint(45, 70))
    return loop


def _chords(rng: random.Random, progressions: list[list[Chord]], beats: int, key: int):
    """The chords of one progression in turn, each `beats / 4` long: yields (start beat, slot, root, voicing)."""
    slot = beats / 4
    for i, (root, voicing) in enumerate(rng.choice(progressions)):
        yield i * slot, slot, root + key, [p + key for p in voicing]


MINOR: list[list[Chord]] = [  # A minor and friends: i VI III VII, i iv VI V, i VII VI VII
    [(45, [57, 60, 64]), (41, [53, 57, 60]), (48, [55, 60, 64]), (43, [55, 59, 62])],
    [(45, [57, 60, 64]), (38, [57, 62, 65]), (41, [57, 60, 65]), (40, [56, 59, 64])],
    [(45, [57, 60, 64]), (43, [55, 59, 62]), (41, [53, 57, 60]), (43, [55, 59, 62])],
]
MAJOR: list[list[Chord]] = [  # C major: I V vi IV, I vi IV V, IV I V vi
    [(48, [60, 64, 67]), (43, [55, 59, 62]), (45, [57, 60, 64]), (41, [53, 57, 60])],
    [(48, [60, 64, 67]), (45, [57, 60, 64]), (41, [53, 57, 60]), (43, [55, 59, 62])],
    [(41, [53, 57, 60]), (48, [55, 60, 64]), (43, [55, 59, 62]), (45, [57, 60, 64])],
]


def _funk(rng: random.Random, beats: int) -> Loop:
    """Funk brasileiro: the tamborzão on toms and kick, a low synth bass, brass stabs."""
    key = rng.randint(-3, 3)
    loop = Loop(programs={0: rng.choice([61, 62]), 1: rng.choice([38, 39])}, reverb={0: 30, 1: 0})
    stabs = rng.choice([[1.5, 3.5], [0.75, 2.5], [1.5, 2.75, 3.5]])
    for b, slot, root, voicing in _chords(rng, MINOR, beats, key):
        for bar_beat in range(0, int(slot), 4):
            loop.note(1, root - 12, b + bar_beat, 0.7, 100)
            loop.note(1, root - 12, b + bar_beat + 1.5, 0.4, 90)
            for x in stabs:
                if bar_beat + x < slot:
                    for p in voicing:
                        loop.note(0, p + 12, b + bar_beat + x, 0.2, 75 + rng.randint(-6, 6))
    for bar in range(beats // 4):
        for x, drum, vel in ((0, 36, 110), (0.75, 45, 95), (1.5, 50, 90), (2, 36, 105), (2.75, 45, 95), (3.5, 50, 85)):
            loop.note(DRUMS, drum, bar * 4 + x, 0.25, vel + rng.randint(-5, 5))
        for x in (1, 3):
            loop.note(DRUMS, 39, bar * 4 + x, 0.2, 90)  # clap
    return loop


def _sertanejo(rng: random.Random, beats: int) -> Loop:
    """Sertanejo: strummed steel guitar, accordion, root-fifth acoustic bass."""
    key = rng.randint(-3, 3)
    loop = Loop(programs={0: 25, 1: 21, 2: 32}, reverb={0: 35, 1: 30, 2: 10})
    ups = rng.choice([[0.5, 1.5, 2.5, 3.5], [1.5, 3.5], [0.5, 1.5, 3.5]])
    for b, slot, root, voicing in _chords(rng, MAJOR, beats, key):
        for q in range(int(slot)):
            for k, p in enumerate(voicing + [voicing[0] + 12]):
                loop.note(0, p, b + q + k * 0.015, 0.45, 70 + rng.randint(-6, 6))  # down strum
            if q % 4 + 0.5 in ups:
                for k, p in enumerate(reversed(voicing)):
                    loop.note(0, p + 12, b + q + 0.5 + k * 0.012, 0.3, 50)  # up strum
            loop.note(2, root - 12 + (7 if q % 2 else 0), b + q, 0.8, 85)
        for p in voicing:
            loop.note(1, p, b, slot - 0.1, 48)
    for beat in range(beats):
        loop.note(DRUMS, 36 if beat % 2 == 0 else 37, beat, 0.3, 80 if beat % 2 == 0 else 65)
        loop.note(DRUMS, 70, beat + 0.5, 0.1, 45)
    return loop


def _trap(rng: random.Random, beats: int) -> Loop:
    """Trap: half-time clap, fast hi-hats with rolls, long 808 bass, a dark pad and a sparse bell line."""
    key = rng.randint(-3, 3)
    loop = Loop(programs={0: rng.choice([90, 95, 89]), 1: 38, 2: rng.choice([11, 14, 9])}, reverb={0: 70, 1: 0, 2: 60})
    for b, slot, root, voicing in _chords(rng, MINOR, beats, key):
        for p in voicing:
            loop.note(0, p, b, slot - 0.05, 45)
        loop.note(1, root - 12, b, min(slot, 3) - 0.2, 110)
        for e in range(0, int(slot * 2), 3):
            loop.note(2, rng.choice(voicing) + 12, b + e / 2, 0.4, 55 + rng.randint(-8, 8))
    roll = rng.randrange(beats // 4) * 4 + 3  # one bar ends in a hi-hat roll
    for bar in range(beats // 4):
        for x in rng.choice([[0, 2.5], [0, 0.75, 2.5], [0, 1.75, 2.5, 3.25]]):
            loop.note(DRUMS, 36, bar * 4 + x, 0.3, 105)
        loop.note(DRUMS, 39, bar * 4 + 2, 0.3, 100)  # half time: one clap a bar
    for beat in range(beats):
        steps = 6 if beat == roll else 2
        for x in range(steps):
            loop.note(DRUMS, 42, beat + x / steps, 0.08, 50 + (15 if x == 0 else 0) + rng.randint(-6, 6))
    return loop


def _jazz(rng: random.Random, beats: int) -> Loop:
    """Jazz lounge: swung ride, walking acoustic bass, piano comping seventh chords."""
    progressions: list[list[Chord]] = [  # ii V I vi, I vi ii V, iii vi ii V
        [(38, [53, 57, 60, 64]), (43, [53, 57, 59, 64]), (36, [52, 55, 59, 62]), (45, [52, 55, 60, 64])],
        [(36, [52, 55, 59, 62]), (45, [52, 55, 60, 64]), (38, [53, 57, 60, 64]), (43, [53, 57, 59, 64])],
        [(40, [50, 55, 59, 62]), (45, [52, 55, 60, 64]), (38, [53, 57, 60, 64]), (43, [53, 57, 59, 64])],
    ]
    key = rng.randint(-3, 3)
    loop = Loop(programs={0: rng.choice([0, 4]), 1: 32}, reverb={0: 45, 1: 15})
    comp = rng.choice([[0.67, 2.67], [1.67, 3], [0, 1.67, 3.67]])
    for b, slot, root, voicing in _chords(rng, progressions, beats, key):
        walk = [root, root + rng.choice([2, 4]), root + 7, root + rng.choice([9, 5, 11])]
        for q in range(int(slot)):
            loop.note(1, walk[q % 4] - 12, b + q, 0.9, 80 + rng.randint(-6, 6))
            if q % 4 in [int(c) for c in comp]:
                x = next(c for c in comp if int(c) == q % 4) - q % 4
                for p in voicing:
                    loop.note(0, p, b + q + x, 0.5, 55 + rng.randint(-6, 6))
    for beat in range(beats):
        loop.note(DRUMS, 51, beat, 0.3, 60 + (8 if beat % 2 else 0))  # ride
        if beat % 2:
            loop.note(DRUMS, 51, beat + 0.67, 0.2, 45)
            loop.note(DRUMS, 44, beat, 0.2, 55)  # hi-hat pedal
        loop.note(DRUMS, 38, beat + 0.67, 0.1, 18 + rng.randint(0, 10))  # brushes
    return loop


def _reggae(rng: random.Random, beats: int) -> Loop:
    """Reggae: one drop on beat three, organ and guitar skanking off the beat, a round bass."""
    key = rng.randint(-3, 3)
    loop = Loop(programs={0: 16, 1: 27, 2: rng.choice([33, 34])}, reverb={0: 40, 1: 30, 2: 10})
    for b, slot, root, voicing in _chords(rng, rng.choice([MAJOR, MINOR]), beats, key):
        for q in range(int(slot)):
            for p in voicing:
                loop.note(0, p, b + q + 0.5, 0.25, 55)  # bubble
                if q % 2:
                    loop.note(1, p + 12, b + q, 0.15, 70)  # skank
        line = rng.choice([[(0, 0), (1.5, 7), (2, 12), (3, 10)], [(0, 0), (0.5, 0), (2, 7), (3.5, 5)]])
        for start in range(0, int(slot), 4):
            for x, step in line:
                if start + x < slot:
                    loop.note(2, root - 12 + step, b + start + x, 0.45, 95)
    for bar in range(beats // 4):
        loop.note(DRUMS, 36, bar * 4 + 2, 0.3, 100)
        loop.note(DRUMS, 37, bar * 4 + 2, 0.3, 90)  # the one drop
        for e in range(8):
            loop.note(DRUMS, 42, bar * 4 + e / 2 + (0.08 if e % 2 else 0), 0.1, 50 if e % 2 == 0 else 35)
    return loop


def _disco(rng: random.Random, beats: int) -> Loop:
    """Disco: four on the floor, open hi-hats off the beat, octave bass, string stabs, muted guitar."""
    key = rng.randint(-3, 3)
    loop = Loop(programs={0: rng.choice([48, 49]), 1: rng.choice([38, 33]), 2: 28}, reverb={0: 60, 1: 10, 2: 20})
    for b, slot, root, voicing in _chords(rng, rng.choice([MINOR, MAJOR]), beats, key):
        for e in range(int(slot * 2)):
            loop.note(1, root - 12 + (12 if e % 2 else 0), b + e / 2, 0.4, 95)
        for x in rng.choice([[0, 1.5], [1.5, 3.5], [0, 2.5]]):
            if x < slot:
                for p in voicing:
                    loop.note(0, p + 12, b + x, 0.35, 70)
        for e in range(int(slot * 4)):
            if e % 4 != 0:
                loop.note(2, voicing[e % 3], b + e / 4, 0.1, 45 + rng.randint(-6, 6))
    for beat in range(beats):
        loop.note(DRUMS, 36, beat, 0.3, 105)
        loop.note(DRUMS, 46, beat + 0.5, 0.25, 65)
        if beat % 2:
            loop.note(DRUMS, 39, beat, 0.3, 85)
    return loop


def _cinematic(rng: random.Random, beats: int) -> Loop:
    """Cinematic: held strings, a pizzicato ostinato, horns on long notes, timpani on the downbeats."""
    key = rng.randint(-3, 3)
    loop = Loop(programs={0: rng.choice([48, 49]), 1: 45, 2: 60, 3: 47}, reverb={0: 90, 1: 40, 2: 80, 3: 60})
    for b, slot, root, voicing in _chords(rng, MINOR, beats, key):
        for p in [root - 12, *voicing]:
            loop.note(0, p, b, slot - 0.05, 60)
        for e in range(int(slot * 2)):
            loop.note(1, voicing[e % 3] - 12, b + e / 2, 0.3, 60 + (15 if e % 2 == 0 else 0))
        loop.note(2, rng.choice(voicing), b, slot - 0.2, 65)
        loop.note(3, root - 12, b, 1, 95)
        if slot >= 4:
            loop.note(3, root - 12, b + slot - 0.5, 0.5, 70)
    loop.note(DRUMS, 49, 0, 2, 70)  # one cymbal swell at the top
    return loop


def _kids(rng: random.Random, beats: int) -> Loop:
    """Infantil: a music-box tune, xylophone, pizzicato bass, light claps."""
    key = rng.randint(-3, 3)
    loop = Loop(programs={0: 10, 1: 13, 2: 45}, reverb={0: 50, 1: 30, 2: 20})
    for b, slot, root, voicing in _chords(rng, MAJOR, beats, key):
        tones = voicing + [voicing[0] + 12]
        for e in range(int(slot * 2)):
            loop.note(0, rng.choice(tones) + 12, b + e / 2, 0.45, 65 + rng.randint(-6, 6))
        for q in range(int(slot)):
            loop.note(1, voicing[q % 3], b + q + 0.5, 0.3, 55)
            loop.note(2, root - 12 + (7 if q % 2 else 0), b + q, 0.5, 80)
    for beat in range(beats):
        loop.note(DRUMS, 36 if beat % 2 == 0 else 39, beat, 0.2, 70)
        loop.note(DRUMS, 70, beat + 0.5, 0.1, 40)
    return loop


def _christmas(rng: random.Random, beats: int) -> Loop:
    """Natal: celesta, sleigh-bell eighths, tubular bells on the downbeats, warm strings."""
    key = rng.randint(-3, 3)
    loop = Loop(programs={0: 8, 1: 14, 2: 49, 3: 45}, reverb={0: 60, 1: 70, 2: 80, 3: 20})
    for b, slot, root, voicing in _chords(rng, MAJOR, beats, key):
        tones = voicing + [voicing[0] + 12]
        order = rng.choice([tones, tones[::-1], tones[:2] + tones[3:] + tones[2:3]])
        for e in range(int(slot * 2)):
            loop.note(0, order[e % 4] + 12, b + e / 2, 0.4, 60 + rng.randint(-6, 6))
        loop.note(1, voicing[0] + 12, b, 1.5, 55)
        for p in voicing:
            loop.note(2, p, b, slot - 0.05, 45)
        for q in range(int(slot)):
            loop.note(3, root - 12, b + q, 0.4, 75)
    for beat in range(beats):
        for x in (0, 0.5):
            loop.note(DRUMS, 54, beat + x, 0.1, 55 if x == 0 else 40)  # tambourine for sleigh bells
        if beat % 2 == 0:
            loop.note(DRUMS, 36, beat, 0.2, 60)
    return loop


def _piano(rng: random.Random, beats: int) -> Loop:
    """Piano: solo piano arpeggios over a soft pad, no drums."""
    progressions: list[list[Chord]] = [  # Imaj7 vi7 IVmaj7 V, IVmaj7 Imaj7 vi7 V
        [(36, [52, 55, 59, 64]), (45, [52, 55, 60, 64]), (41, [53, 57, 60, 64]), (43, [55, 59, 62, 67])],
        [(41, [53, 57, 60, 64]), (36, [52, 55, 59, 64]), (45, [52, 55, 60, 64]), (43, [55, 59, 62, 67])],
    ]
    key = rng.randint(-3, 3)
    loop = Loop(programs={0: 0, 1: rng.choice([89, 88])}, reverb={0: 70, 1: 90})
    shape = rng.choice([[0, 1, 2, 3, 2, 1, 2, 3], [0, 2, 1, 3, 2, 3, 1, 2], [0, 1, 2, 3, 3, 2, 1, 0]])
    for b, slot, root, voicing in _chords(rng, progressions, beats, key):
        loop.note(0, root - 12, b, slot - 0.1, 55)
        for e in range(int(slot * 2)):
            loop.note(0, voicing[shape[e % 8]], b + e / 2, 1.0, 45 + rng.randint(-6, 6))
        for p in voicing[:3]:
            loop.note(1, p - 12, b, slot - 0.05, 35)
    return loop


@dataclass(frozen=True)
class Style:
    name: str
    tempo: tuple[int, int]  # BPM range
    compose: object
    words: tuple[str, ...]  # starts of words in a niche's name that pick this style


# Checked in this order, by the start of each word in the niche's name: specific before generic
# ("eletrodom" is home before "eletr" is tech; "Computadores e Acessórios" is tech before "acessori" is pop).
STYLES = {
    "lofi": Style("Lo-fi", (60, 95), _lofi,
                  ("casa", "cozinha", "decor", "organiz", "lar", "jardim", "papelaria", "banho", "eletrodom",
                   "cama", "moveis", "utilidade")),
    "synthwave": Style("Synthwave", (100, 135), _synthwave,
                       ("tech", "eletr", "celular", "dispositiv", "comput", "informat", "gadget", "camera", "drone",
                        "smart", "audio", "fone")),
    "chiptune": Style("8-bit", (125, 165), _chiptune, ("jogo", "game", "gamer", "console", "videogame", "geek")),
    "rock": Style("Rock", (105, 145), _rock, ("carro", "auto", "veicul", "moto", "peca", "ferrament", "pneu")),
    "house": Style("House", (115, 130), _house, ("esporte", "fitness", "academia", "treino", "suplement", "bike")),
    "bossa": Style("Bossa nova", (100, 140), _bossa, ("viage", "bagage", "mala", "praia", "verao", "turism")),
    "playful": Style("Divertido", (100, 130), _playful,
                     ("pet", "animai", "cachorro", "gato", "hobb", "colec")),
    "elegant": Style("Elegante", (68, 100), _elegant, ("relogio", "joia", "semijoia", "luxo", "vinho", "oculo")),
    "zen": Style("Zen", (60, 82), _zen, ("saude", "massag", "yoga", "spa", "sono", "medit", "relax", "aromat")),
    "funk": Style("Funk", (120, 160), _funk, ("funk", "baile", "biquin", "lingerie", "intim")),
    "sertanejo": Style("Sertanejo", (80, 130), _sertanejo,
                       ("agro", "rural", "fazenda", "country", "pesca", "camping", "churrasc", "sertanej")),
    "trap": Style("Trap", (120, 160), _trap, ("tenis", "sneaker", "streetwear", "street", "skate")),
    "jazz": Style("Jazz", (90, 130), _jazz, ("cafe", "drink", "bebida", "gourmet", "chocolate", "adega")),
    "reggae": Style("Reggae", (64, 100), _reggae, ("surf", "piscina", "tropical", "reggae", "havaian")),
    "disco": Style("Disco", (110, 130), _disco, ("festa", "balada", "danca", "disco", "fantasia")),
    "cinematic": Style("Épico", (64, 100), _cinematic,
                       ("lancamento", "premium", "tv", "televis", "projetor", "theater")),
    "kids": Style("Infantil", (90, 130), _kids,
                  ("infantil", "bebe", "brinquedo", "crianc", "kids", "boneca", "maternid", "escolar")),
    "christmas": Style("Natal", (96, 130), _christmas, ("natal", "natalin", "presente", "panetone")),
    "piano": Style("Piano", (60, 82), _piano, ("livro", "leitura", "piano", "artesanat", "pintura")),
    "pop": Style("Pop", (105, 165), _pop,
                 ("beleza", "moda", "maquiagem", "skin", "cabelo", "perfum", "roupa", "calcad", "bolsa", "acessori")),
}
DEFAULT_STYLE = "lofi"


def style_for(niche_name: str | None) -> str:
    """The niche's default style, by the words in its name; calm lo-fi when nothing matches."""
    plain = unicodedata.normalize("NFKD", niche_name or "").encode("ascii", "ignore").decode().lower()
    words = re.findall(r"[a-z]+", plain)
    for key, style in STYLES.items():
        if any(word.startswith(w) for word in words for w in style.words):
            return key
    return DEFAULT_STYLE


def tempo(seconds: float, style: str, rng: random.Random) -> tuple[int, float]:
    """Bars and BPM so a whole number of bars fills the video exactly, within the style's range."""
    lo, hi = STYLES[style].tempo
    options = [(bars, bars * 4 * 60 / seconds) for bars in (2, 3, 4, 6, 8)]
    fitting = [o for o in options if lo <= o[1] <= hi]
    return rng.choice(fitting) if fitting else min(options, key=lambda o: abs(o[1] - (lo + hi) / 2))


def _midi(loop: Loop, bpm: float, beats: int, copies: int, path: Path, sends: bool = False) -> None:
    """The loop as MIDI; with `sends`, each channel plays only as loud as its reverb send (drums: none)."""
    events = []
    for ch, prog in loop.programs.items():
        events.append((0, mido.Message("program_change", channel=ch, program=prog)))
    if sends:
        for ch in {n[0] for n in loop.notes}:  # volume (CC7) is about squared, so its root gives a linear send
            value = round((loop.reverb.get(ch, 0) * 127) ** 0.5)
            events.append((0, mido.Message("control_change", channel=ch, control=7, value=value)))
    for k in range(copies):
        for ch, pitch, beat, dur, vel in loop.notes:
            start = (k * beats + beat) * TPB
            events.append((round(start), mido.Message("note_on", channel=ch, note=pitch, velocity=vel)))
            events.append((round(start + dur * TPB), mido.Message("note_off", channel=ch, note=pitch, velocity=0)))
    track = mido.MidiTrack([mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm))])
    last = 0
    for t, msg in sorted(events, key=lambda e: (e[0], e[1].type == "note_on")):  # offs before ons
        track.append(msg.copy(time=t - last))
        last = t
    track.append(mido.MetaMessage("end_of_track", time=round((copies + 1) * beats * TPB) - last))
    mid = mido.MidiFile(ticks_per_beat=TPB)
    mid.tracks.append(track)
    mid.save(path)


def synth(loop: Loop, bpm: float, beats: int, copies: int, out: Path) -> None:
    """Play `copies` loops in a row, plus a loop's length of silence for the last one's tail.

    FluidSynth's reverb (and chorus) modulate on clocks of their own, so the copies would differ and the loop
    point would jump: they are off, and the reverb sends are played on their own through a fixed room instead.
    """
    mid, dry, send = (out.with_suffix(s) for s in (".mid", ".dry.wav", ".send.wav"))
    try:
        for path, sends in ((dry, False), (send, True)):
            _midi(loop, bpm, beats, copies, mid, sends)
            _run([FLUIDSYNTH, "-ni", "-C", "0", "-R", "0", "-g", "0.8", "-r", str(RATE), "-F", str(path),
                  SOUND_FONT, str(mid)])
        _run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(dry), "-i", str(send),
              "-filter_complex", f"{ROOM}[ir];[1:a][ir]afir=gtype=none:irfmt=input[wet];"
              f"[0:a][wet]amix=inputs=2:duration=first:normalize=0:weights=1 {WET},volume=0.5",
              "-c:a", "pcm_s16le", str(out)])
    finally:
        for path in (mid, dry, send):
            path.unlink(missing_ok=True)


def _run(args: list[str]) -> str:
    try:
        done = subprocess.run(args, capture_output=True, text=True, timeout=120)
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        raise MusicError(f"{args[0]} unavailable: {exc}") from exc
    if done.returncode != 0:
        raise MusicError(f"{args[0]} failed: {done.stderr[-1000:]}")
    return done.stderr


def composer(style: str, elaborate: bool = False):
    """The style's composer, (rng, beats) -> Loop: its simple arrangement, or the elaborate one."""
    if elaborate:
        from app.services import elaborate as rich  # builds on this module's Loop, so imported here
        return rich.compose(style)
    return STYLES[style].compose


def render(seconds: float, style: str, seed: int, out: Path, elaborate: bool = False) -> float:
    """Write a WAV of exactly `seconds` (48 kHz stereo) that loops cleanly; returns its BPM."""
    rng = random.Random(seed)
    bars, bpm = tempo(seconds, style, rng)
    beats = bars * 4
    loop = composer(style, elaborate)(rng, beats)
    raw = out.with_suffix(".raw.wav")
    try:
        synth(loop, bpm, beats, 3, raw)
        n = round(seconds * RATE)
        middle = f"atrim=start_sample={n}:end_sample={2 * n},asetpts=PTS-STARTPTS"
        report = _run([FFMPEG, "-hide_banner", "-nostats", "-i", str(raw), "-af", f"{middle},ebur128=peak=sample",
                       "-f", "null", "-"])
        loudness = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", report)[-1])
        peak = float(re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", report)[-1].replace("-inf", "-99"))
        gain = min(LOUDNESS - loudness, PEAK - peak)  # one fixed gain: the loop's level never changes mid-way
        _run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(raw), "-af",
              f"{middle},volume={gain:.2f}dB", "-ar", str(RATE), "-ac", "2", "-c:a", "pcm_s16le", str(out)])
    except (IndexError, ValueError) as exc:
        raise MusicError("couldn't measure the music's loudness") from exc
    finally:
        raw.unlink(missing_ok=True)
    return bpm


def mix(video: Path, music: Path | None, volume: int, out: Path) -> None:
    """The video with the music at `volume` percent, or with its own silent track when there's no music."""
    if music is None:
        out.write_bytes(video.read_bytes())
        return
    _run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(video), "-i", str(music),
          "-filter_complex", f"[1:a]volume={volume / 100:.2f}[a]", "-map", "0:v", "-map", "[a]",
          "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-ar", str(RATE), "-shortest",
          "-movflags", "+faststart", str(out)])
