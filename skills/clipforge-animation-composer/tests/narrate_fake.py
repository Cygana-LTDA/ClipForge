"""The answers of the production and animation routes that `composer.py narrate` calls, for the FakeApi of conftest.py."""
import json

PROJECT = "aaaaaaaa-0000-4000-8000-000000000001"
PROD = f"/api/production-projects/{PROJECT}"
NARRATION = f"{PROD}/narration"
VOICE = {"modelId": "voxcpm2-design", "voice": "voxcpm2:designed-ptbr"}
CATALOG = [{"id": VOICE["modelId"], "voices": [VOICE["voice"]], "languages": ["pt-br"], "supportsStyle": True}]


NOTHING_TO_FIX = {"captionFixes": [], "left": [], "scriptWords": 1, "differentBefore": 0, "differentAfter": 0, "checked": True}


def heard(texts, spoken=None, unchecked=None):
    """`spoken`: what the pass without a hint heard, when it is not `texts`; `unchecked`: why there is no such pass."""
    words = [[{"index": i, "text": t, "startSeconds": i * 0.4, "endSeconds": (i + 1) * 0.4} for i, t in enumerate(own)] for own in (texts, spoken or texts)]
    check = {"status": "unchecked", "reason": unchecked} if unchecked else {"status": "checked", "model": "medium", "words": words[1]}
    return {"words": words[0], "durationMilliseconds": len(texts) * 400, "model": "large-v3-turbo", "speechCheck": check}


def answer(fake, words=("Oi.",), states=(), spelling=NOTHING_TO_FIX, refused=None, spoken=None, unchecked=None):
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
    route[("GET", f"{NARRATION}/revisions/narration-1/transcript")] = lambda p, b: (200, {**heard(list(words), spoken, unchecked), **({"refused": refused} if refused else {})})
    route[("GET", f"{NARRATION}/revisions/narration-1/spelling")] = lambda p, b: (200, spelling)
    route[("GET", f"{NARRATION}/revisions/narration-1/audio")] = lambda p, b: (200, b"RIFF")
    route[("POST", "/api/animation/projects")] = lambda p, b: (201, {"id": "animation-1"})
    route[("POST", "/api/animation/projects/animation-1/package")] = lambda p, b: (200, {"basis": {"narration": {
        "narrationRevisionId": "narration-1", "transcriptRevisionId": "transcript-1", "transcriptContentHash": "c", "language": "pt-BR"}}})


def answer_retake(fake, paragraphs, after, job="completed"):
    """The routes of `retake` over narration-1, which publishes narration-2. `paragraphs` and `after`: the takes of each."""
    first = {"id": "narration-1", "scriptRevisionId": "script-1", "profileId": "profile-1",
             "transcript": {"status": "completed", "transcriptRevisionId": "transcript-1"}}
    second = {**first, "id": "narration-2", "transcript": {"status": "completed", "transcriptRevisionId": "transcript-2"}}
    # The state still shows the old revision while the new one is made.
    states = [first, first] if job == "completed" else [first]
    jobs = [{"id": "job-2", "status": "running" if job == "completed" else job, "errorMessage": "sem memória"}, {"id": "job-1", "status": "failed"}]
    route = fake.routes
    route[("GET", NARRATION)] = lambda p, b: (200, {"jobs": jobs, "currentRevision": states.pop(0) if states else first if job != "completed" else second})
    route[("GET", "/api/jobs/job-2")] = lambda p, b: (200, {"id": "job-2", "status": "running", "stage": "Voz", "progress": 10})
    route[("POST", f"{NARRATION}/jobs")] = lambda p, b: (202, {"id": "job-2"})
    route[("GET", f"{NARRATION}/revisions/narration-1/takes")] = lambda p, b: (200, paragraphs)
    route[("GET", f"{NARRATION}/revisions/narration-2/takes")] = lambda p, b: (200, after)
    route[("GET", f"{NARRATION}/revisions/narration-2/transcript")] = lambda p, b: (200, heard(["Olá."]))
    route[("GET", f"{NARRATION}/revisions/narration-2/spelling")] = lambda p, b: (200, NOTHING_TO_FIX)
    route[("GET", f"{NARRATION}/revisions/narration-2/audio")] = lambda p, b: (200, b"RIFF2")
    route[("POST", "/api/animation/projects/animation-1/package")] = lambda p, b: (200, {"basis": {"narration": {
        "narrationRevisionId": "narration-2", "transcriptRevisionId": "transcript-2", "transcriptContentHash": "d"}}})


def sent(fake):
    """[[route, body]] of what was written to the API, as it was sent."""
    return [[path, body.decode("utf-8")] for method, path, body in fake.calls if method == "POST"]


def body(fake, route):
    return next(json.loads(data) for method, path, data in fake.calls if method == "POST" and path.endswith(route))
