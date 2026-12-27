"""The build takes the render slot per heavy stage (render_lock.BuildTurns, scheduler/tests/test_render_queue.py)."""
import os

import adlib
import render_lock
import speech


def test_words_that_came_from_the_cache_say_so_and_the_ones_whisper_heard_do_not(monkeypatch):
    for model, reused in ((None, True), (object(), False)):
        monkeypatch.setattr(speech, "_model", model)
        with render_lock.render_turn("palavras", poll=0.05) as turn:
            speech.words_came_ready()
            assert turn.reused is reused


def test_build_main_takes_the_slot_per_stage_under_the_workspace_lock(tmp_path, monkeypatch, capsys):
    import build
    import build_stages
    from build_cache import _try_lock, _unlock
    seen = []

    def fake_run_build(main_ed, root, versions, stages, args, turns):
        for st in stages:
            turns.begin(st, render=st in build_stages.RENDER_STAGES)
            tickets = list(render_lock.queue_path().glob("*.ticket"))
            with (root / ".build.lock").open("a+b") as fh:
                free = _try_lock(fh)
                if free:
                    _unlock(fh)
            seen.append((st, len(tickets), free))
            turns.end()

    class Edit:
        hook_ids = []

    monkeypatch.setattr(build, "run_build", fake_run_build)
    monkeypatch.setattr(adlib, "load_edit", lambda *a, **k: Edit())
    monkeypatch.setattr("sys.argv", ["build.py", "edit.json", "--work", str(tmp_path / "w"),
                                     "--stages", "words,base,audio,frames"])
    build.main()
    # a ticket only around render stages (plus the seat during audio); the workspace stays locked
    assert [(st, n) for st, n, _ in seen] == [("words", 0), ("base", 1), ("audio", 1), ("frames", 1)]
    if os.name == "nt":   # msvcrt locks are per handle, so this process can probe its own lock
        assert not any(free for *_, free in seen)
    assert not list(render_lock.queue_path().glob("*.ticket"))
    assert "tempos: fila 0 s · words 0 s · base 0 s · audio 0 s · frames 0 s" in capsys.readouterr().out
