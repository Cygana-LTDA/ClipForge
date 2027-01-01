"""The cut-out of the person for the colour masks (docs/index.html#cor-mascaras). The network is a fake one: its weights are not in the repository."""
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "worker" / "matting"))
import person  # noqa: E402


class Fake:
    """Answers with the picture itself in grey, and writes down what was asked."""

    def __init__(self):
        self.calls = []

    def reset(self):
        self.calls.append("reset")

    def step(self, rgb, passes=1):
        self.calls.append(int(rgb.mean()))
        return None, rgb[:, :, 0].copy()


def picture(value: int) -> np.ndarray:
    return np.full((4, 6, 3), value, np.uint8)


def test_the_network_starts_again_at_a_cut_and_does_not_move_on_a_repeated_frame(tmp_path):
    network, raw = Fake(), tmp_path / "m.gray"
    seen = [(0, False, picture(10)), (3, False, picture(20)), (6, False, picture(20)), (10, True, picture(90)), (12, False, picture(95))]
    assert person.cut_out(network, iter(seen), 6, raw) == [6, 10, 12]
    assert network.calls == ["reset", 10, 20, "reset", 90, 95]
    # The frames before the stretch only warm the network up.
    assert list(raw.read_bytes()[::24]) == [20, 90, 95]


@pytest.mark.parametrize("times", [[7], [0, 3, 6, 9], [5, 8, 12, 15, 18, 25, 26], list(range(0, 900, 3)) + [901, 907]])
def test_the_time_of_every_frame_is_written_as_it_is(times):
    text = person.when(times)
    code = re.sub(r"if\(", "pick(", text)
    assert [eval(code, {"pick": lambda test, one, other: one if test else other, "lt": lambda a, b: a < b, "N": index}) for index in range(len(times))] == times


def test_the_mask_has_the_times_of_a_recording_with_uneven_frames(tmp_path):
    source, out = tmp_path / "gravacao.mkv", tmp_path / "pessoa.nut"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=64x48:r=30:d=2", "-vf", "select='not(eq(mod(n,7),3))'", "-fps_mode", "passthrough", "-c:v", "ffv1", str(source)], check=True)
    found = list(person.frames(str(source), 0, "1/1000", 700, 1300, (32, 24), 0))
    whole = [float(packet["pts_time"]) for packet in json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "packet=pts_time", "-of", "json", str(source)],
                                                                              check=True, capture_output=True).stdout)["packets"]]
    times = [time for time, _, _ in found]
    assert times == [round(time * 1000) for time in whole if .7 <= time < 1.3]
    raw = tmp_path / "m.gray"
    raw.write_bytes(b"".join(rgb[:, :, 0].tobytes() for _, _, rgb in found))
    # It reads the times back and refuses a file that has others.
    person.write(raw, out, times, "1/1000", (32, 24))
    assert out.stat().st_size > 0
    assert not list(tmp_path.glob("*.ffgraph"))


def test_a_frame_that_stays_on_the_screen_has_its_mask_in_the_block_that_begins_under_it(tmp_path):
    """A recording of a screen holds a frame for seconds, and a segment opens only the block where it begins."""
    source = tmp_path / "parada.mkv"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=64x48:r=10:d=6,geq=lum='20+3*N':cb=128:cr=128", "-vf", "select='lt(t,1)+between(t,4,4.5)'",
                    "-fps_mode", "passthrough", "-c:v", "ffv1", str(source)], check=True)

    def times(start, end):
        seen = person.frames(str(source), 0, "1/1000", start - 1000, end, (32, 24), 0)
        return person.cut_out(Fake(), seen, start, tmp_path / "m.gray", late=1000)
    assert times(2500, 5000) == [900, 4000, 4100, 4200, 4300, 4400, 4500]
    # The frame may also be one that warmed the network up, and the block may have none of its own.
    assert times(1500, 5000)[:2] == [900, 4000]
    assert times(2000, 3500) == [900]
    # Up to a second late, the block before is opened too and already has it.
    assert times(3500, 4200) == [4000, 4100]
    assert times(0, 300) == [0, 100, 200]


def test_other_weights_are_refused_and_nothing_is_downloaded(tmp_path, monkeypatch):
    wrong = tmp_path / "rvm.onnx"
    wrong.write_bytes(b"other")
    monkeypatch.setattr(person.matte, "find_model", lambda: wrong)
    with pytest.raises(SystemExit) as refused:
        person.weights()
    assert refused.value.code == person.NO_WEIGHTS

    def missing():
        raise person.matte.ModelMissing("x")
    monkeypatch.setattr(person.matte, "find_model", missing)
    with pytest.raises(SystemExit) as refused:
        person.weights()
    assert refused.value.code == person.NO_WEIGHTS


def test_the_application_names_its_masks_by_the_weights_the_program_runs():
    code = (ROOT / "backend/src/ClipForge.Api/Services/Editing/Color/SequencePerson.cs").read_text(encoding="utf-8")
    assert re.search(r'WeightsSha256 = "(\w+)"', code)[1] == person.matte.MODEL_SHA256


def test_the_application_carries_every_file_the_program_loads(tmp_path):
    """PersonCutter.Files and the copies of the project file: a missing one only fails on a computer that has no repository."""
    loaded = subprocess.run([sys.executable, "-c", "import sys; sys.path[:0] = sys.argv[1:]; import person, shots; "
                             "print('\\n'.join(str(m.__file__) for m in sys.modules.values() if getattr(m, '__file__', None)))", str(ROOT / "worker" / "matting"), str(ROOT / "worker" / "reframing")],
                            check=True, capture_output=True, text=True, cwd=tmp_path).stdout.splitlines()
    ours = {Path(name).resolve().relative_to(ROOT).as_posix() for name in loaded if Path(name).resolve().is_relative_to(ROOT) and ".venv" not in name}
    code = (ROOT / "backend/src/ClipForge.Api/Services/Editing/Color/SequencePerson.cs").read_text(encoding="utf-8")
    listed = set(re.findall(r'"([\w/-]+\.(?:py|json))"', code.split("string[] Files =")[1].split(";")[0]))
    assert ours <= listed
    project = (ROOT / "backend/src/ClipForge.Api/ClipForge.Api.csproj").read_text(encoding="utf-8")
    copied = set()
    for include, link in re.findall(r'<None Include="([^"]+)"\s+Link="person/([^"%]+)', project):
        for name in include.split(";"):
            assert name.removeprefix("../../../").startswith(link)
            copied.add(name.removeprefix("../../../"))
    assert copied == listed
