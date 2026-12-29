"""Media: the tools for video, the browser that draws, the tools for writing a file safely and for the cache, which serve every module and know none of them.

What enters: FFmpeg and ffprobe (media_tools), the person cut out of a recording or a photo (matte), the face in it (face), the browser of the machine
(browser.py and browser.cjs, with one list, browsers.json), the whole file put in its place at once (safe_write), the cache of the machine
(media_cache), what its keys are made of (keys) and which checkout is the main one (checkout).
What does not: whoever knows the document of a video, a rule of the ad, the queue of the machine or the sound (audio/). It stays in its module and
calls these. A piece that needs to be told something by its user takes it as a parameter, or lets the user sign up (media_tools.fill_colours_with).

Only the library of Python and numpy, and no other module of the repository: scripts/boundaries.py checks it. Whoever uses it writes
`from media import media_tools`, and in Node `require('…/media/browser.cjs')`. The API copies some of these files beside its DLL (ClipForge.Api.csproj): a new import here needs a place there.
The folder of the cache and its variable keep the name of the ad, `vertical-ad`: with another, what is already made would not be found.
"""
