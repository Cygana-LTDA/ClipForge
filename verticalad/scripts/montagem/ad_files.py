"""The raw file each take comes from, and the small file moves every stage shares: link or copy, temp name beside the
destination, frame count.
"""
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import adlib
import media_cache
import media_tools
import module_home

REPO = module_home.MODULE_DIR.parent

# Shared-cache key generation (media_cache); bump to orphan every shared entry of one kind.
SHARED_KEY = "shared-v1"


def adopt_old_video(video: Path, *beside: str) -> None:
    """A site or room video is looked for only under media_cache.root() (its path is also where the
    build writes it), but it may still be in the old cache folder of a checkout. Link it, and the files
    `beside` it (suffixes that replace .mp4), into the current root, so a site is not recorded again
    from a page that may have changed since. The old folder is never written: every writer of these
    files renames a new file over the link."""
    if media_cache.has_file(video):
        return
    names = [video.name, *(video.stem + x for x in beside)]
    old = [media_cache.lookup(Path(video.parent.name) / n) for n in names]
    if all(media_cache.has_file(p) for p in old):
        for p, n in zip(reversed(old), reversed(names)):       # the video last: it is what marks the entry
            media_cache.adopt(p, video.with_name(n))


def take_source(k: adlib.Take) -> str:
    """Raw file of a take (v1: the single `source`; v2: sources[takes[].source].file)."""
    if k.source_path is None:
        raise ValueError(f"take {k.id}: edit.json has no source for it (v1 needs `source`)")
    return str(k.source_path)


def take_picture(k: adlib.Take) -> str:
    """Raw file the take's IMAGE is cut from: takes[].picture.source when the take is a cutaway,
    else the take's own source. Audio, words and captions always come from take_source()."""
    if k.picture:
        if k.video_path is None:
            raise ValueError(f"take {k.id}: picture source {k.picture['source']} has no file")
        return str(k.video_path)
    return take_source(k)


def link_or_copy(src: Path, dst: Path) -> None:
    if dst.exists():
        if src.samefile(dst):
            return
        dst.unlink()
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def count_frames(path: Path) -> int:
    r = media_tools.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets",
                         "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(path)])
    return media_tools.probe_count(r.stdout)


def temp_sibling(path: Path) -> Path:
    """Unique temp path in the same folder (same volume, so os.replace is atomic), keeping the
    extension FFmpeg uses to pick the muxer. The file is created empty; ffmpeg -y overwrites it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.stem}.", suffix=f".partial{path.suffix}", dir=str(path.parent))
    os.close(fd)
    return Path(tmp)
