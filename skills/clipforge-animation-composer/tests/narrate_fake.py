"""The answers of the production and animation routes that `composer.py narrate` calls, for the FakeApi of conftest.py."""
import json

PROJECT = "aaaaaaaa-0000-4000-8000-000000000001"
PROD = f"/api/production-projects/{PROJECT}"
NARRATION = f"{PROD}/narration"
VOICE = {"modelId": "voxcpm2-design", "voice": "voxcpm2:designed-ptbr"}
CATALOG = [{"id": VOICE["modelId"], "voices": [VOICE["voice"]], "languages": ["pt-br"], "supportsStyle": True}]


def heard(texts):
    return {"words": [{"index": i, "text": t, "startSeconds": i * 0.4, "endSeconds": (i + 1) * 0.4} for i, t in enumerate(texts)],
            "durationMilliseconds": len(texts) * 400, "model": "large-v3-turbo"}


def answer(fake, words=("Oi.",), states=()):
    """`states` are answered in order by GET …/narration before the finished one."""
    done = {"jobs": [{"id": "job-1", "status": "completed"}],
            "currentRevision": {"id": "narration-1", "transcript": {"status": "completed", "transcriptRevisionId": "transcript-1"}}}
    queue = [*states]
    route = fake.routes
    route[("GET", "/api/narration-models")] = lambda p, b: (200, CATALOG)
    route[("POST", "/api/production-projects")] = lambda p, b: (201, {"id": PROJECT, "currentRevisionId": "brief-1"})
    route[("POST", f"{PROD}/revisions/brief-1/review")] = lambda p, b: (200, {})
    route[("POST", f"{PROD}/research/imports")] = lambda p, b: (201, {"currentRevisionId": "research-1"})
    route[("POST", f"{PROD}/research/revisions/research-1/review")] = lambda p, b: (200, {})
    route[("POST", f"{PROD}/script/imports/apply")] = lambda p, b: (201, {"revision": {"id": "script-1"}})
    route[("POST", f"{PROD}/script/revisions/script-1/review")] = lambda p, b: (200, {})
    route[("POST", f"{NARRATION}/profiles")] = lambda p, b: (201, {"id": "profile-1"})
    route[("POST", f"{NARRATION}/jobs")] = lambda p, b: (202, {"id": "job-1"})
    route[("GET", NARRATION)] = lambda p, b: (200, queue.pop(0) if queue else done)
    route[("GET", f"{NARRATION}/revisions/narration-1/transcript")] = lambda p, b: (200, heard(list(words)))
    route[("GET", f"{NARRATION}/revisions/narration-1/audio")] = lambda p, b: (200, b"RIFF")
    route[("POST", "/api/animation/projects")] = lambda p, b: (201, {"id": "animation-1"})
    route[("POST", "/api/animation/projects/animation-1/package")] = lambda p, b: (200, {"basis": {"narration": {
        "narrationRevisionId": "narration-1", "transcriptRevisionId": "transcript-1", "transcriptContentHash": "c", "language": "pt-BR"}}})


def sent(fake):
    """[[route, body]] of what was written to the API, as it was sent."""
    return [[path, body.decode("utf-8")] for method, path, body in fake.calls if method == "POST"]


def body(fake, route):
    return next(json.loads(data) for method, path, data in fake.calls if method == "POST" and path.endswith(route))
