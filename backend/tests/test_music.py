"""Background music for the product videos (services/music.py)."""

import array
import random
import shutil
import subprocess
import wave

import pytest

from app.services import elaborate, music

needs_synth = pytest.mark.skipif(shutil.which("fluidsynth") is None or shutil.which("ffmpeg") is None,
                                 reason="FluidSynth and ffmpeg are in the Docker image")


@pytest.mark.parametrize(("niche", "style"), [  # the default niche table, then a few others
    ("Acessórios de Moda", "pop"), ("Animais Domésticos", "playful"), ("Beleza", "pop"),
    ("Casa e Decoração", "lofi"), ("Celulares e Dispositivos", "synthwave"), ("Computadores e Acessórios", "synthwave"),
    ("Câmeras e Drones", "synthwave"), ("Eletrodomésticos", "lofi"), ("Esportes e Atividades ao Ar Livre", "house"),
    ("Hobbies e Coleções", "playful"), ("Jogos e Consoles", "chiptune"), ("Papelaria", "lofi"),
    ("Peças e Acessórios para Veículos", "rock"), ("Automóveis", "rock"), ("Relógios", "elegant"), ("Saúde", "zen"),
    ("Viagens e Bagagens", "bossa"), ("Cozinha", "lofi"), ("Eletrônicos", "synthwave"), ("Outros", "lofi"),
    (None, "lofi"), ("Moda Íntima", "funk"), ("Agro e Pesca", "sertanejo"), ("Tênis e Streetwear", "trap"),
    ("Cafés e Bebidas", "jazz"), ("Surf e Piscina", "reggae"), ("Festas e Fantasias", "disco"),
    ("TVs e Projetores", "cinematic"), ("Bebês e Brinquedos", "kids"), ("Bonecas", "kids"), ("Natal", "christmas"),
    ("Livros", "piano")])
def test_each_niche_has_its_own_style(niche, style):
    assert music.style_for(niche) == style


@pytest.mark.parametrize("style", list(music.STYLES))
@pytest.mark.parametrize("seconds", [6.0, 7.5, 30.0])
def test_a_whole_number_of_bars_fills_the_video_at_the_styles_tempo(style, seconds):
    bars, bpm = music.tempo(seconds, style, random.Random(1))
    assert bars * 4 * 60 / bpm == pytest.approx(seconds)
    lo, hi = music.STYLES[style].tempo
    assert lo <= bpm <= hi or seconds == 30.0  # very long videos may fall outside


def test_seeds_change_the_notes_but_keep_the_style():
    a = music._pop(random.Random(1), 16).notes
    b = music._pop(random.Random(2), 16).notes
    assert a != b and music._pop(random.Random(1), 16).notes == a


def test_every_mood_has_an_elaborate_arrangement():
    assert set(elaborate.MOODS) == set(music.STYLES)


ARRANGEMENTS = [(s, e) for s in music.STYLES for e in (False, True)]


@pytest.mark.parametrize("style", list(music.STYLES))
@pytest.mark.parametrize("beats", [8, 12, 16, 24, 32])
def test_the_elaborate_arrangement_fills_the_loop_and_varies_with_the_seed(style, beats):
    make = music.composer(style, elaborate=True)
    loops = [make(random.Random(seed), beats) for seed in range(6)]
    for loop in loops:
        assert loop.notes and all(0 <= beat < beats and 0 <= pitch <= 127 for _, pitch, beat, _, _ in loop.notes)
        assert all(ch in loop.programs for ch, *_ in loop.notes if ch != music.DRUMS)
    assert len({tuple(loop.notes) for loop in loops}) == 6
    assert make(random.Random(3), beats).notes == loops[3].notes


def _samples(path):
    with wave.open(str(path)) as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (48_000, 2, 2)
        return array.array("h", w.readframes(w.getnframes()))[::2]  # left channel


@needs_synth
@pytest.mark.parametrize(("style", "rich"), ARRANGEMENTS)
def test_the_music_is_exactly_as_long_as_the_video_and_loops_without_a_jump(tmp_path, style, rich):
    out = tmp_path / "m.wav"
    music.render(7.5, style, seed=3, out=out, elaborate=rich)
    left = _samples(out)
    assert len(left) == 7.5 * 48_000
    assert abs(left[0] - left[-1]) <= max(abs(left[i + 1] - left[i]) for i in range(len(left) - 1))
    assert not list(tmp_path.glob("*.mid")) and not list(tmp_path.glob("*.raw.wav"))


@needs_synth
@pytest.mark.parametrize(("style", "rich"), ARRANGEMENTS)
def test_the_kept_copy_is_followed_by_an_identical_one_so_the_loop_point_is_seamless(tmp_path, style, rich):
    """render() keeps the 2nd of 3 copies: the 3rd must sound the same, tail of the one before included."""
    rng = random.Random(4)
    bars, bpm = music.tempo(7.5, style, rng)
    raw = tmp_path / "raw.wav"
    music.synth(music.composer(style, rich)(rng, bars * 4), bpm, bars * 4, 4, raw)
    left, n = _samples(raw), 360_000
    second, third = left[n:2 * n], left[2 * n:3 * n]
    diff = sum((a - b) ** 2 for a, b in zip(second, third)) / n
    level = sum(a * a for a in second) / n
    assert diff < level * 0.0001  # nothing runs on its own clock: the copies match (rounding aside)


@needs_synth
def test_the_music_plays_at_the_platforms_loudness(tmp_path):
    out = tmp_path / "m.wav"
    music.render(6.0, "synthwave", seed=5, out=out)
    report = subprocess.run(["ffmpeg", "-nostats", "-i", str(out), "-af", "ebur128", "-f", "null", "-"],
                            capture_output=True, text=True).stderr
    loudness = float(report.split("I:")[-1].split("LUFS")[0])
    assert abs(loudness - music.LOUDNESS) < 1.5
