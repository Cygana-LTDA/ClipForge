import json
from pathlib import Path

import pytest

import bench_common as common
import corpus
import normalize_audio

SOURCE = json.loads((Path(corpus.__file__).parent / "corpus_sentences.json").read_text(encoding="utf-8"))
CATALOG = common.load_catalog()
VOICES = {voice["id"]: voice for voice in CATALOG["voices"]}
CONTEXT = {"attention": "sdpa", "max_new_tokens": 2048, "voxcpm_dtype": "float16"}
REFERENCE = {"wavSha256": "a" * 64, "text": "olá"}


def test_catalog_has_candidates_and_anchors_for_both_languages():
    kinds = {(voice["lang"], voice["kind"]) for voice in CATALOG["voices"]}
    assert {("pt-BR", "clone"), ("pt-BR", "design"), ("pt-BR", "anchor"), ("en", "builtin"), ("en", "anchor")} <= kinds


def test_config_hash_changes_only_for_clones_when_reference_changes():
    other = {**REFERENCE, "wavSha256": "b" * 64}
    clone, builtin = VOICES["qwen-clone-pt"], VOICES["qwen-ryan"]
    assert common.config_hash(clone, CATALOG, CONTEXT, REFERENCE) != common.config_hash(clone, CATALOG, CONTEXT, other)
    assert common.config_hash(builtin, CATALOG, CONTEXT, REFERENCE) == common.config_hash(builtin, CATALOG, CONTEXT, other)
    with pytest.raises(ValueError, match="clone-ref"):
        common.config_hash(clone, CATALOG, CONTEXT, None)


def write_manifest(root: Path, voice: str, records: list[dict]) -> None:
    for record in records:
        common.append_jsonl(root / "manifests" / f"{voice}.jsonl", record)


def test_plan_is_resumable_and_skips_failures_unless_retried(tmp_path):
    built = corpus.build(SOURCE)
    voice = VOICES["kokoro-pm_alex"]
    hashes = {voice["id"]: common.config_hash(voice, CATALOG, CONTEXT, None)}
    full = common.plan_jobs([voice], built, tmp_path, hashes, common.SEEDS, None, False, True)
    assert len(full) == 30 * 3 + 3
    assert all(job["repeatOf"] for job in full[-3:]) and not any(job["repeatOf"] for job in full[:-3])
    assert len({Path(job["rawPath"]).name for job in full}) == len(full)

    done, hung = full[0], full[1]
    (tmp_path / "raw" / voice["id"]).mkdir(parents=True)
    (tmp_path / "raw" / voice["id"] / "x.wav").write_bytes(b"RIFF")
    base = {"configHash": hashes[voice["id"]], "corpusSha256": built["sha256"], "voice": voice["id"]}
    write_manifest(tmp_path, voice["id"], [
        {**base, "key": done["key"], "status": "ok", "rawFile": "x.wav"},
        {**base, "key": hung["key"], "status": "hang"},
        # Same key, stale configuration: must not count.
        {**base, "key": full[2]["key"], "status": "ok", "rawFile": "x.wav", "configHash": "stale"},
    ])
    resumed = common.plan_jobs([voice], built, tmp_path, hashes, common.SEEDS, None, False, True)
    keys = {job["key"] for job in resumed}
    assert done["key"] not in keys and hung["key"] not in keys and full[2]["key"] in keys
    retried = common.plan_jobs([voice], built, tmp_path, hashes, common.SEEDS, None, True, True)
    assert hung["key"] in {job["key"] for job in retried}


def test_plan_restricts_to_sentence_filter():
    built = corpus.build(SOURCE)
    voice = VOICES["qwen-ryan"]
    hashes = {voice["id"]: "h"}
    jobs = common.plan_jobs([voice], built, Path("unused"), hashes, (1,), {"en-x01", "pt-x01"}, False, False)
    assert [job["key"] for job in jobs] == ["qwen-ryan|en-x01|s1"]


def test_torn_manifest_line_is_ignored(tmp_path):
    path = tmp_path / "m.jsonl"
    path.write_text('{"key": "a", "status": "ok"}\n{"key": "b", "sta', encoding="utf-8")
    assert [record["key"] for record in common.read_jsonl(path)] == ["a"]


@pytest.mark.parametrize("lufs, peak, gain, limited", [
    (-23.0, -10.0, 7.0, False), (-16.0, -3.0, 0.0, False), (-20.0, -2.0, 4.0, True), (-10.0, -0.5, -6.0, False),
])
def test_loudness_gain_reaches_target_and_flags_the_limiter(lufs, peak, gain, limited):
    assert normalize_audio.gain_for(lufs, peak) == (pytest.approx(gain), limited)
    chain = normalize_audio.filter_chain(gain, limited)
    assert chain.startswith(f"volume={gain:.3f}dB") and ("alimiter" in chain) == limited
    assert "level=0" in chain or not limited


def test_loudness_rejects_silence():
    with pytest.raises(ValueError):
        normalize_audio.gain_for(float("-inf"), -90.0)
