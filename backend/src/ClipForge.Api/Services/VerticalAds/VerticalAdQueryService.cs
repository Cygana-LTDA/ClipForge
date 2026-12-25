using ClipForge.Core.VerticalAds;
using Microsoft.Extensions.Options;

namespace ClipForge.Api.Services.VerticalAds;

/// <summary>Read-only projections of the Skill workspaces and of the track catalog.</summary>
public sealed class VerticalAdQueryService(VerticalAdWorkspaceStore store, VerticalAdTrackCatalogStore tracks)
{
    public async Task<IReadOnlyList<VerticalAdSummary>> ListAsync(CancellationToken ct)
    {
        var summaries = new List<VerticalAdSummary>();
        foreach (var workspace in store.Discover())
        {
            // One unreadable or vanished workspace must not take the whole list down: document read failures are
            // already turned into per-document errors by the store; anything else left is caught per workspace.
            try { summaries.Add(await SummarizeAsync(workspace, ct)); }
            catch (Exception error) when (error is VerticalAdRequestException or IOException or UnauthorizedAccessException)
            {
                summaries.Add(new(workspace.Slug, null, null, null, null, false, false, false, false,
                    new(false, 0, 0, null), $"Workspace ilegível: {error.Message}"));
            }
        }
        return summaries;
    }

    private async Task<VerticalAdSummary> SummarizeAsync(VerticalAdWorkspace workspace, CancellationToken ct)
    {
        var hasStems = File.Exists(workspace.StemsPath);
        var hasSpeakers = store.FindSpeakerMaps(workspace).Count > 0;
        var hasPreview = File.Exists(workspace.PreviewPath);
        var (edit, errors) = await store.ParseEditAsync(workspace, ct);
        var listening = Summarize(await store.LoadListeningAsync(workspace, ct));
        // An invalid workspace stays visible with its first error, so it can be fixed instead of disappearing.
        if (edit is null)
            return new(workspace.Slug, null, null, null, null, false, hasStems, hasSpeakers, hasPreview, listening,
                VerticalAdWorkspaceStore.Describe("edit.json", errors));
        var output = store.DescribeOutput(workspace, edit);
        return new(workspace.Slug, edit.Title, edit.Brand, edit.Version, output.Path, output.Exists,
            hasStems, hasSpeakers, hasPreview, listening, null);
    }

    public async Task<VerticalAdDetail> GetAsync(string slug, CancellationToken ct)
    {
        var workspace = store.Find(slug);
        var loaded = await store.LoadEditAsync(workspace, ct);
        var edit = loaded.Edit;
        var timeline = VerticalAdEditContract.ComputeTimeline(edit);
        var spans = timeline.Takes.ToDictionary(span => span.Id, StringComparer.Ordinal);
        var sources = edit.Sources.Select(source =>
        {
            // A site source (kind "site") has a url, not a file: the Skill records it into its media cache at build time.
            // A scene3d source's File is its scene document, so the check below says whether the document exists; the
            // room video is rendered by build.py into the Skill's media cache (adlib.scene3d_video_path).
            var check = VerticalAdEdit.KindOf(source) == "site"
                ? new VerticalAdSourceCheck(false, false, "Site: o build grava a rolagem no cache de mídia; não há arquivo para conferir.")
                : store.CheckSource(loaded, source.File);
            return new VerticalAdSourceDto(source.Id, source.File, check.Exists, edit.TonemapOf(source), check.Verified, check.UnverifiedReason);
        }).ToArray();
        var takes = edit.Takes.Select(take => new VerticalAdTakeDto(take.Id, take.Source, take.Start, take.End, take.Zoom, take.Text,
            VerticalAdFrameDto.From(take.Frame), take.FrameOverride, spans[take.Id].Out, spans[take.Id].OutEnd)).ToArray();
        var music = edit.Music is { } value
            ? new VerticalAdMusicDto(value.File, value.License, value.Bpm, value.DropAt, value.DropOn?.Raw)
            : null;

        var (stems, stemsError) = await store.LoadStemsAsync(workspace, ct);
        VerticalAdStemsDto? stemsDto = null;
        if (stems is not null)
        {
            var videoExists = store.Guard.TryResolve(stems.Video, out var video, workspace.WorkFolder) && File.Exists(video);
            stemsDto = new(stems.Video, stems.Voice, stems.Sfx, stems.Fps, stems.Frames, stems.Total, stems.Mix, stems.Output,
                stems.CreatedAt, videoExists);
        }

        return new VerticalAdDetail(workspace.Slug, edit.Title, edit.Brand, edit.Version, edit.Fps, edit.Language,
            store.Guard.ToRelative(workspace.WorkFolder), VerticalAdFrameDto.From(edit.Frame), sources, takes, music, edit.Colors,
            store.DescribeOutput(workspace, edit), stemsDto, stemsError,
            Project(await store.LoadListeningAsync(workspace, ct)), store.FindSpeakerMaps(workspace).Count > 0,
            File.Exists(workspace.PreviewPath),
            new VerticalAdTimelineDto(timeline.Fps, timeline.Intro, timeline.EndCard, timeline.Total, timeline.TotalFrames));
    }

    /// <summary>
    /// The chosen speaker map (newest by default, or <paramref name="mapId"/> from <c>maps[].id</c>) plus the list of
    /// every map found. Only discovered maps can be selected: the id is never used as a path.
    /// </summary>
    public async Task<VerticalAdSpeakerMapDto> GetSpeakersAsync(string slug, string? mapId, CancellationToken ct)
    {
        var workspace = store.Find(slug);
        var locations = store.FindSpeakerMaps(workspace);
        var chosen = SelectMap(locations, mapId);
        var references = new List<VerticalAdSpeakerMapRef>();
        SpeakerMap? map = null;
        IReadOnlyList<VerticalAdContractError> chosenErrors = [];
        foreach (var location in locations)
        {
            // An unreadable map (not UTF-8, too large, locked) is listed with its error instead of failing the call.
            var (text, readError) = await VerticalAdWorkspaceStore.TryReadTextAsync(location.Path, SpeakerMapContract.MaximumCharacters, ct);
            var result = text is null ? null : SpeakerMapContract.Parse(text);
            IReadOnlyList<VerticalAdContractError> errors = result?.Errors ?? [readError!];
            references.Add(new(location.Id, store.Guard.ToRelative(location.Path), location.ModifiedAt, result?.Value?.SourceVersion,
                result is { IsValid: true } ? null : VerticalAdWorkspaceStore.Describe("speakers.json", errors)));
            if (location == chosen)
            {
                map = result?.Value;
                chosenErrors = errors;
            }
        }
        if (map is null)
            throw new VerticalAdRequestException(StatusCodes.Status422UnprocessableEntity, "invalid_speaker_map",
                VerticalAdWorkspaceStore.Describe("speakers.json", chosenErrors), chosenErrors);
        var phrases = map.Phrases.Select(phrase => new VerticalAdSpeakerPhraseDto(phrase.Speaker, phrase.Start, phrase.End, phrase.Text,
            phrase.Db, phrase.GazeStrip, phrase.GazeStrip is null ? null
                : $"/api/vertical-ads/{Uri.EscapeDataString(workspace.Slug)}/speakers/gaze?map={Uri.EscapeDataString(chosen.Id)}&path={Uri.EscapeDataString(phrase.GazeStrip)}"))
            .ToArray();
        return new(SpeakerMapContract.Schema, 1, map.SourceVersion, chosen.Id, store.Guard.ToRelative(chosen.Path), map.Source, map.Language,
            map.Threshold, map.FloorDb, map.Split, map.Face, map.Words, phrases, map.Regions, references);
    }

    /// <summary>A gaze strip PNG, only from inside the folder of a discovered speaker map.</summary>
    public string GetGazeStrip(string slug, string? mapId, string? path)
    {
        var workspace = store.Find(slug);
        var chosen = SelectMap(store.FindSpeakerMaps(workspace), mapId);
        if (!VerticalAdNames.IsRelativeInside(path) || !path!.EndsWith(".png", StringComparison.OrdinalIgnoreCase))
            throw new VerticalAdRequestException(StatusCodes.Status400BadRequest, "invalid_gaze_path",
                "path deve ser um .png relativo à pasta do mapa de vozes, sem \"..\".");
        var full = store.Guard.Resolve(path, chosen.Folder);
        if (!full.StartsWith(Path.TrimEndingDirectorySeparator(chosen.Folder) + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase))
            throw new VerticalAdRequestException(StatusCodes.Status400BadRequest, "invalid_gaze_path", "path sai da pasta do mapa de vozes.");
        if (!File.Exists(full))
            throw new VerticalAdRequestException(StatusCodes.Status404NotFound, "gaze_strip_not_found", "Tira de olhar não encontrada.");
        return full;
    }

    private static VerticalAdSpeakerMapLocation SelectMap(IReadOnlyList<VerticalAdSpeakerMapLocation> locations, string? mapId)
    {
        if (locations.Count == 0)
            throw new VerticalAdRequestException(StatusCodes.Status404NotFound, "speaker_map_not_found",
                "Este anúncio ainda não tem speakers.json (rode speakers.py).");
        if (mapId is null) return locations[0];
        return locations.FirstOrDefault(location => location.Id == mapId)
            ?? throw new VerticalAdRequestException(StatusCodes.Status404NotFound, "speaker_map_not_found",
                $"Mapa de vozes \"{mapId}\" não encontrado neste anúncio.");
    }

    /// <summary>The delivered MP4 of the edit. Only that path (or a registered music output) can be served.</summary>
    public async Task<string> GetOutputVideoAsync(string slug, CancellationToken ct)
    {
        var loaded = await store.LoadEditAsync(store.Find(slug), ct);
        if (!store.TryResolveOutput(loaded.Workspace, loaded.Edit, out var path)) throw RepositoryPathGuard.Outside();
        if (!path.EndsWith(".mp4", StringComparison.OrdinalIgnoreCase) || !File.Exists(path))
            throw new VerticalAdRequestException(StatusCodes.Status404NotFound, "video_not_found", "O MP4 deste anúncio ainda não foi gerado.");
        return path;
    }

    public string GetPreview(string slug)
    {
        var workspace = store.Find(slug);
        var path = store.Guard.Resolve(workspace.PreviewPath);
        if (!File.Exists(path))
            throw new VerticalAdRequestException(StatusCodes.Status404NotFound, "preview_not_found", "A prancha de prévia ainda não foi gerada (preview.py).");
        return path;
    }

    public async Task<VerticalAdTrackCatalogDto> GetTracksAsync(CancellationToken ct)
    {
        var (catalog, path) = await tracks.LoadAsync(ct);
        return new(TrackCatalogContract.Schema, 1, store.Guard.ToRelative(path), catalog.Tracks.Select(tracks.Describe).ToArray());
    }

    private static VerticalAdListeningSummary Summarize(VerticalAdListeningState state)
    {
        if (state.Queue is null) return new(state.Available, 0, 0, state.Error);
        var latest = ListeningContracts.LatestByItem(state.Decisions);
        return new(true, state.Queue.Items.Count,
            state.Queue.Items.Count(item => ListeningContracts.IsPending(item, latest.GetValueOrDefault(item.Id))), state.Error);
    }

    private static VerticalAdListeningDto Project(VerticalAdListeningState state)
    {
        if (state.Queue is null) return new(state.Available, null, 0, 0, [], state.Error);
        var latest = ListeningContracts.LatestByItem(state.Decisions);
        var items = state.Queue.Items.Select(item =>
        {
            var decision = latest.GetValueOrDefault(item.Id);
            return new VerticalAdListeningItemDto(item.Id, item.Kind, item.Take, item.Start, item.End, item.Expected, item.Heard, item.Note,
                item.Resolved, ListeningContracts.IsPending(item, decision),
                decision is null ? null : new VerticalAdDecisionView(decision.Decision, decision.Caption, decision.DecidedAt,
                    !ListeningContracts.IsCurrent(item, decision)));
        }).ToArray();
        return new(true, state.Queue.CreatedAt, items.Length, items.Count(item => item.Pending), items, state.Error);
    }
}

/// <summary>Reads <c>clipforge.track-catalog</c> v1. The app never writes the catalog (music.py scan owns it).</summary>
public sealed class VerticalAdTrackCatalogStore(RepositoryPathGuard guard, IOptions<VerticalAdOptions> options)
{
    private const int MaximumNoteCharacters = 64 * 1024;

    public string CatalogPath => guard.Resolve(options.Value.TrackCatalog);

    public string CatalogFolder => Path.GetDirectoryName(CatalogPath)!;

    public async Task<(TrackCatalog Catalog, string Path)> LoadAsync(CancellationToken ct)
    {
        var path = CatalogPath;
        if (!File.Exists(path))
            throw new VerticalAdRequestException(StatusCodes.Status404NotFound, "track_catalog_not_found",
                "O catálogo de trilhas ainda não existe. Rode music.py scan na pasta de trilhas.");
        var result = TrackCatalogContract.Parse(await VerticalAdWorkspaceStore.ReadTextAsync(path, TrackCatalogContract.MaximumCharacters, ct));
        if (!result.IsValid)
            throw new VerticalAdRequestException(StatusCodes.Status422UnprocessableEntity, "invalid_track_catalog",
                VerticalAdWorkspaceStore.Describe("catalogo.json", result.Errors), result.Errors);
        return (result.Value!, path);
    }

    public string? TrackFile(TrackCatalogEntry track) =>
        guard.TryResolve(Path.Combine(CatalogFolder, track.File), out var path) && File.Exists(path) ? path : null;

    public string? LicenseNoteFile(TrackCatalogEntry track) =>
        track.LicenseNote is not null && guard.TryResolve(Path.Combine(CatalogFolder, track.LicenseNote), out var path) && File.Exists(path)
            ? path : null;

    /// <summary>A track is applicable only with a licence note on disk and its audio file present (same rule as music.py).</summary>
    public VerticalAdTrackDto Describe(TrackCatalogEntry track)
    {
        var fileExists = TrackFile(track) is not null;
        var noteExists = LicenseNoteFile(track) is not null;
        return new(track.Id, track.File, track.Title, track.Author, track.SourceUrl, track.LicenseNote, track.ContentIdFree, track.Duration,
            track.Bpm, track.DropAt, track.MeasuredAt, fileExists, noteExists, track.HasLicense && fileExists && noteExists, DropOn(track));
    }

    /// <summary>The anchor the track's drop was made for: the catalog's, else the licence note's (a catalog scanned before
    /// the field existed), as music.py resolves it. An unreadable note counts as one without the line.</summary>
    private string? DropOn(TrackCatalogEntry track)
    {
        if (track.DropOn is not null || LicenseNoteFile(track) is not { } note) return track.DropOn;
        try
        {
            using var reader = new StreamReader(note);
            var buffer = new char[MaximumNoteCharacters];
            return VerticalAdDropAnchor.FromLicenseNote(new string(buffer, 0, reader.ReadBlock(buffer)));
        }
        catch (Exception exception) when (exception is IOException or UnauthorizedAccessException) { return null; }
    }
}
