"""module_home.renderer_ready: a git worktree without the renderer's node_modules uses the main checkout's copy
(NODE_PATH), only when both package-lock.json files are identical."""
import os
from pathlib import Path

import module_home
from media import checkout


def _layout(tmp_path: Path, lock_main: bytes = b"lock", lock_wt: bytes = b"lock", modules: bool = True):
    main = tmp_path / "main"
    (main / ".git" / "worktrees" / "wt").mkdir(parents=True)
    (main / ".git" / "worktrees" / "wt" / "commondir").write_text("../..\n", encoding="utf-8")
    main_r = main / "skills" / "ad" / "renderer"
    main_r.mkdir(parents=True)
    (main_r / "package-lock.json").write_bytes(lock_main)
    if modules:
        (main_r / "node_modules" / "puppeteer-core").mkdir(parents=True)
    wt = main / ".claude" / "worktrees" / "wt"
    wt.mkdir(parents=True)
    (wt / ".git").write_text(f"gitdir: {main / '.git' / 'worktrees' / 'wt'}\n", encoding="utf-8")
    wt_r = wt / "skills" / "ad" / "renderer"
    wt_r.mkdir(parents=True)
    (wt_r / "package-lock.json").write_bytes(lock_wt)
    return main, main_r, wt_r


def test_a_worktree_uses_the_main_checkouts_modules_through_node_path(tmp_path, monkeypatch):
    monkeypatch.delenv("NODE_PATH", raising=False)
    main, main_r, wt_r = _layout(tmp_path)
    assert checkout.main_checkout(wt_r) == main.resolve()
    assert module_home.renderer_ready(wt_r)
    assert os.environ["NODE_PATH"].split(os.pathsep)[0] == str((main_r / "node_modules").resolve())
    assert module_home.renderer_ready(wt_r)                  # idempotent: not added twice
    assert os.environ["NODE_PATH"].count(str((main_r / "node_modules").resolve())) == 1


def test_a_main_checkout_on_the_old_layout_still_serves_a_worktree(tmp_path, monkeypatch):
    monkeypatch.delenv("NODE_PATH", raising=False)
    main, main_r, wt_r = _layout(tmp_path)
    old = main / "skills" / "clipforge-vertical-ad" / "renderer"
    old.parent.mkdir(parents=True)
    main_r.rename(old)
    assert module_home.renderer_ready(wt_r)
    assert os.environ["NODE_PATH"].split(os.pathsep)[0] == str((old / "node_modules").resolve())


def test_a_different_lock_or_no_modules_in_the_main_checkout_is_not_ready(tmp_path, monkeypatch):
    monkeypatch.delenv("NODE_PATH", raising=False)
    _, _, wt_r = _layout(tmp_path / "a", lock_wt=b"other version")
    assert not module_home.renderer_ready(wt_r)
    _, _, wt_r = _layout(tmp_path / "b", modules=False)
    assert not module_home.renderer_ready(wt_r)
    assert "NODE_PATH" not in os.environ
    message = module_home.renderer_missing(wt_r)             # why, and the command that needs the user's OK
    assert "worktree" in message and f'npm install --prefix "{wt_r}"' in message


def test_the_main_checkout_and_its_own_modules(tmp_path, monkeypatch):
    monkeypatch.delenv("NODE_PATH", raising=False)
    _, main_r, _ = _layout(tmp_path)
    assert checkout.main_checkout(main_r) is None
    assert module_home.renderer_ready(main_r)               # its own node_modules
    assert "NODE_PATH" not in os.environ
