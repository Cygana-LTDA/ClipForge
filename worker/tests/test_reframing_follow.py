"""Following the person someone pointed at: small synthetic pictures, no video and no face."""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "worker" / "reframing"))
import detect  # noqa: E402

W, H = 120, 68
rng = np.random.default_rng(7)
GROUND = np.repeat(np.repeat(rng.integers(90, 200, (17, 30, 3), np.uint8), 4, 0), 4, 1)
CHOSEN, OTHER = (np.repeat(np.repeat(np.random.default_rng(seed).integers(0, 255, (6, 4, 3), np.uint8), 5, 0), 4, 1) for seed in (1, 2))


def picture(chosen, other=None):
    frame = GROUND.copy()
    for person, x in ((OTHER, other), (CHOSEN, chosen)):
        if x is not None:
            frame[20:50, x:x + 16] = person
    return frame


def centre(result):
    region = result[0]
    return region and (region["x"] + region["width"] / 2) * W


REGION = dict(x=10 / W, y=20 / H, width=16 / W, height=30 / H)


def test_the_chosen_person_is_followed_past_somebody_else():
    path = [10 + 3 * index for index in range(25)]
    result = detect.track([picture(x, 50) for x in path], REGION)
    assert all(abs(centre(item) - (x + 8)) <= 3 for item, x in zip(result, path))


def test_somebody_else_never_takes_the_place_of_a_person_who_left():
    path = [10, 12, 14, 16] + [None] * 12 + [80, 82, 84]
    result = detect.track([picture(x, 50) for x in path], REGION)
    assert [centre(item) is None for item in result] == [x is None for x in path]
    assert abs(centre(result[-1]) - 92) <= 3


def test_a_person_marked_in_the_middle_is_followed_to_both_ends(tmp_path):
    path = [10 + 3 * index for index in range(20)]
    for index, x in enumerate(path):
        (tmp_path / f"scan-{index:03d}.ppm").write_bytes(f"P6\n{W} {H}\n255\n".encode() + picture(x, 90).tobytes())
    seen = detect.follow([[index] for index in range(20)], tmp_path, {**REGION, "x": path[8] / W}, 8)
    assert all(abs(centre((item["region"],)) - (x + 8)) <= 3 for item, x in zip(seen, path))


def test_a_person_cut_by_the_edge_of_the_picture_never_passes_it():
    start = 35 - 65 * 1.0447565625000002 / 2
    assert start / 68 + (68 - start) / 68 > 1
    first, length = detect.share(start, 68.0, 68)
    assert first + length == 1 and abs(length - (68 - start) / 68) < 1e-15
    assert detect.share(17.0, 34.0, 68) == (.25, .25)


def test_who_was_away_when_the_scan_began_is_not_taken_for_the_wall(tmp_path):
    """A long segment is scanned in stretches, and the person may leave in one and come back in the next."""
    def save(name, x):
        (tmp_path / name).write_bytes(f"P6\n{W} {H}\n255\n".encode() + picture(x).tobytes())
    save("seen.ppm", 10)
    path = [None] * 8 + [80, 82, 84, 86]
    for index, x in enumerate(path):
        save(f"scan-{index:03d}.ppm", x)
    seen = detect.follow([[index] for index in range(12)], tmp_path, REGION, before=tmp_path / "seen.ppm")
    assert [item["gap"] for item in seen] == ["subject-lost"] * 8 + [None] * 4
    assert abs(centre((seen[-1]["region"],)) - 94) <= 3


def test_the_command_reads_the_scan_and_reports_one_observation_per_burst(tmp_path, monkeypatch, capsys):
    for index, x in enumerate([10, 13, 16, None, None, None]):
        header = f"P6\n{W} {H}\n255\n".encode()
        (tmp_path / f"scan-{index:03d}.ppm").write_bytes(header + picture(x, 50).tobytes())
    (tmp_path / "bursts.json").write_text("[[0,1,2],[3,4,5]]", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["detect.py", str(tmp_path / "bursts.json"), "--follow", *(repr(value) for value in REGION.values())])
    detect.main()
    seen, gone = json.loads(capsys.readouterr().out)
    assert seen["gap"] is None and seen["region"]["x"] == pytest.approx(13 / W, abs=.02)
    assert gone["region"] is None and gone["gap"] == "subject-lost"


def test_the_program_finds_the_face_from_any_folder(tmp_path):
    """The application runs it from the folder of the job, where the repository is not on the path."""
    asked = tmp_path / "bursts.json"
    asked.write_text("[]", encoding="utf-8")
    done = subprocess.run([sys.executable, str(ROOT / "worker" / "reframing" / "detect.py"), str(asked)], cwd=tmp_path, capture_output=True, text=True)
    assert (done.returncode, done.stdout.strip()) == (0, "[]"), done.stderr
