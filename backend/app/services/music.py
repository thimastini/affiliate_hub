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
                  ("casa", "cozinha", "decor", "organiz", "lar", "jardim", "livro", "papelaria", "banho", "eletrodom",
                   "cama", "moveis", "utilidade")),
    "synthwave": Style("Synthwave", (100, 135), _synthwave,
                       ("tech", "eletr", "celular", "dispositiv", "comput", "informat", "gadget", "camera", "drone",
                        "smart", "audio", "fone")),
    "chiptune": Style("8-bit", (125, 165), _chiptune, ("jogo", "game", "gamer", "console", "videogame", "geek")),
    "rock": Style("Rock", (105, 145), _rock, ("carro", "auto", "veicul", "moto", "peca", "ferrament", "pneu")),
    "house": Style("House", (115, 130), _house, ("esporte", "fitness", "academia", "treino", "suplement", "bike")),
    "bossa": Style("Bossa nova", (100, 140), _bossa, ("viage", "bagage", "mala", "praia", "verao", "turism")),
    "playful": Style("Divertido", (100, 130), _playful,
                     ("pet", "animai", "cachorro", "gato", "infantil", "bebe", "brinquedo", "hobb", "colec", "festa",
                      "crianc")),
    "elegant": Style("Elegante", (68, 100), _elegant, ("relogio", "joia", "semijoia", "luxo", "vinho", "oculo")),
    "zen": Style("Zen", (60, 82), _zen, ("saude", "massag", "yoga", "spa", "sono", "medit", "relax", "aromat")),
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


def render(seconds: float, style: str, seed: int, out: Path) -> float:
    """Write a WAV of exactly `seconds` (48 kHz stereo) that loops cleanly; returns its BPM."""
    rng = random.Random(seed)
    bars, bpm = tempo(seconds, style, rng)
    beats = bars * 4
    loop = STYLES[style].compose(rng, beats)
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
