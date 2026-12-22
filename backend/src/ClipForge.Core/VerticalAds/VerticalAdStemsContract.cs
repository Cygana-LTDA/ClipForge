using System.Text.Json;

namespace ClipForge.Core.VerticalAds;

public sealed record VerticalAdStemsMix(double Lufs, double TruePeak, double MusicDb, double SfxDb, double DuckThreshold, double DuckRatio);

/// <summary>
/// <c>clipforge.vertical-ad-stems</c> v1 (<c>&lt;work&gt;/stems/stems.json</c>, written by the build's compose stage).
/// <see cref="Video"/>, <see cref="Voice"/> and <see cref="Sfx"/> are relative to the work folder; <c>stems/video.mp4</c>
/// is the final picture without audio, and every delivered MP4 is a remux of it with a mix.
/// </summary>
public sealed record VerticalAdStems(
    string Video,
    string Voice,
    string Sfx,
    int Fps,
    int Frames,
    double Total,
    VerticalAdStemsMix Mix,
    string Output,
    DateTimeOffset CreatedAt);

public static class VerticalAdStemsContract
{
    public const string Schema = "clipforge.vertical-ad-stems";
    public const int MaximumCharacters = 1024 * 1024;

    public static VerticalAdParseResult<VerticalAdStems> Parse(string json)
    {
        using var document = ContractReader.Parse(json, MaximumCharacters, out var parseError);
        if (document is null) return new(null, [parseError!]);
        var reader = new ContractReader();
        var root = document.RootElement;
        reader.RequireContract(root, Schema, [1], out var version);
        if (version == 0) return new(null, reader.Errors);
        var video = ReadWorkRelative(reader, root, "video");
        var voice = ReadWorkRelative(reader, root, "voice");
        var sfx = ReadWorkRelative(reader, root, "sfx");
        var fps = reader.RequiredInteger(root, "fps", "$.fps", 1, 120);
        var frames = reader.RequiredInteger(root, "frames", "$.frames", 1, 120 * 60 * 60);
        var total = reader.RequiredNumber(root, "total", "$.total", 0, 3600, exclusiveMinimum: true);
        // total is rounded to 4 decimals by the build; anything further than one frame from frames/fps means the
        // manifest does not describe the video it points to.
        if (fps is not null && frames is not null && total is not null && Math.Abs(total.Value - (double)frames.Value / fps.Value) > 1.0 / fps.Value)
            reader.Error("inconsistent_duration", "$.total", "total não corresponde a frames / fps.");
        VerticalAdStemsMix? mix = null;
        if (reader.RequiredObject(root, "mix", "$.mix") is { } mixElement)
        {
            var lufs = reader.RequiredNumber(mixElement, "lufs", "$.mix.lufs", -60, 0);
            var truePeak = reader.RequiredNumber(mixElement, "truePeak", "$.mix.truePeak", -60, 0);
            var musicDb = reader.RequiredNumber(mixElement, "musicDb", "$.mix.musicDb", -60, 20);
            var sfxDb = reader.RequiredNumber(mixElement, "sfxDb", "$.mix.sfxDb", -60, 20);
            var duckThreshold = reader.RequiredNumber(mixElement, "duckThreshold", "$.mix.duckThreshold", 0, 1, exclusiveMinimum: true);
            var duckRatio = reader.RequiredNumber(mixElement, "duckRatio", "$.mix.duckRatio", 1, 20);
            if (lufs is not null && truePeak is not null && musicDb is not null && sfxDb is not null && duckThreshold is not null && duckRatio is not null)
                mix = new(lufs.Value, truePeak.Value, musicDb.Value, sfxDb.Value, duckThreshold.Value, duckRatio.Value);
        }
        var output = reader.RequiredString(root, "output", "$.output", 2000);
        var createdAt = reader.RequiredTimestamp(root, "createdAt", "$.createdAt");
        if (reader.Errors.Count > 0 || video is null || voice is null || sfx is null || mix is null || output is null || createdAt is null)
            return new(null, reader.Errors);
        return new(new VerticalAdStems(video, voice, sfx, fps!.Value, frames!.Value, total!.Value, mix, output, createdAt.Value), []);
    }

    /// <summary>Relative paths may not climb out of the work folder or be rooted; the app serves files from them.</summary>
    private static string? ReadWorkRelative(ContractReader reader, JsonElement root, string name)
    {
        var path = "$." + name;
        var value = reader.RequiredString(root, name, path, 500);
        if (value is null) return null;
        if (!IsWorkRelative(value))
        {
            reader.Error("invalid_relative_path", path, "O caminho deve ser relativo à pasta de trabalho, sem \"..\".");
            return null;
        }
        return value;
    }

    public static bool IsWorkRelative(string value) => VerticalAdNames.IsRelativeInside(value);
}

public sealed record TrackCatalogEntry(
    string Id,
    string File,
    string? Title,
    string? Author,
    string? SourceUrl,
    string? LicenseNote,
    bool? ContentIdFree,
    double? Duration,
    double? Bpm,
    double? DropAt,
    DateTimeOffset? MeasuredAt,
    string? DropOn = null)
{
    /// <summary>A track without a licence note is listed but can never be mixed into a delivery.</summary>
    public bool HasLicense => LicenseNote is not null;
}

/// <summary><c>clipforge.track-catalog</c> v1 (<c>Clips/_trilhas/catalogo.json</c>, maintained by <c>music.py scan</c>).</summary>
public sealed record TrackCatalog(IReadOnlyList<TrackCatalogEntry> Tracks)
{
    public TrackCatalogEntry? Find(string id) => Tracks.FirstOrDefault(track => track.Id == id);
}

public static class TrackCatalogContract
{
    public const string Schema = "clipforge.track-catalog";
    public const int MaximumCharacters = 8 * 1024 * 1024;
    private static readonly string[] AudioExtensions = [".mp3", ".wav", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".flac"];

    public static VerticalAdParseResult<TrackCatalog> Parse(string json)
    {
        using var document = ContractReader.Parse(json, MaximumCharacters, out var parseError);
        if (document is null) return new(null, [parseError!]);
        var reader = new ContractReader();
        var root = document.RootElement;
        reader.RequireContract(root, Schema, [1], out var version);
        if (version == 0) return new(null, reader.Errors);
        var tracks = new List<TrackCatalogEntry>();
        if (reader.RequiredArray(root, "tracks", "$.tracks") is { } array)
        {
            var ids = new HashSet<string>(StringComparer.Ordinal);
            var index = 0;
            foreach (var element in array.EnumerateArray())
            {
                var path = $"$.tracks[{index++}]";
                if (element.ValueKind != JsonValueKind.Object)
                {
                    reader.Error("invalid_type", path, "Cada faixa deve ser um objeto.");
                    continue;
                }
                var id = reader.RequiredString(element, "id", path + ".id", 200);
                var file = reader.RequiredString(element, "file", path + ".file", 240);
                if (file is not null && (!VerticalAdNames.IsPlainFileName(file, 240)
                    || !AudioExtensions.Any(extension => file.EndsWith(extension, StringComparison.OrdinalIgnoreCase))))
                {
                    reader.Error("invalid_track_file", path + ".file", "file deve ser um nome de arquivo de áudio dentro da pasta do catálogo.");
                    file = null;
                }
                // The id is the file name without extension (music.py scan uses Path.stem); a mismatch would make
                // the app and the Skill resolve different files for the same id.
                if (id is not null && file is not null && id != file[..file.LastIndexOf('.')])
                    reader.Error("track_id_mismatch", path + ".id", "id deve ser o nome do arquivo sem a extensão.");
                if (id is not null && !ids.Add(id))
                    reader.Error("duplicate_track_id", path + ".id", $"A faixa \"{id}\" se repete.");
                var title = reader.OptionalString(element, "title", path + ".title", 300);
                var author = reader.OptionalString(element, "author", path + ".author", 300);
                var sourceUrl = reader.OptionalString(element, "sourceUrl", path + ".sourceUrl", 2000);
                if (sourceUrl is not null && !(Uri.TryCreate(sourceUrl, UriKind.Absolute, out var uri) && uri.Scheme is "http" or "https"))
                    reader.Error("invalid_source_url", path + ".sourceUrl", "sourceUrl deve ser um endereço http(s) ou null.");
                var licenseNote = reader.OptionalString(element, "licenseNote", path + ".licenseNote", 240);
                if (licenseNote is not null && !VerticalAdNames.IsPlainFileName(licenseNote, 240))
                    reader.Error("invalid_license_note", path + ".licenseNote", "licenseNote deve ser um nome de arquivo na pasta do catálogo ou null.");
                var contentIdFree = reader.OptionalBool(element, "contentIdFree", path + ".contentIdFree");
                var duration = reader.OptionalNumber(element, "duration", path + ".duration", 0, 86_400, exclusiveMinimum: true);
                var bpm = reader.OptionalNumber(element, "bpm", path + ".bpm", 0, 400, exclusiveMinimum: true);
                var dropAt = reader.OptionalNumber(element, "dropAt", path + ".dropAt", 0, 86_400);
                if (duration is not null && dropAt is not null && dropAt >= duration)
                    reader.Error("drop_after_end", path + ".dropAt", "dropAt deve ser menor que a duração da faixa.");
                // Only the text is checked here: whether the anchor exists depends on the edit the track is applied to.
                var dropOn = reader.OptionalString(element, "dropOn", path + ".dropOn", 200);
                var measuredAt = reader.OptionalTimestamp(element, "measuredAt", path + ".measuredAt");
                if (id is not null && file is not null)
                    tracks.Add(new(id, file, title, author, sourceUrl, licenseNote, contentIdFree, duration, bpm, dropAt, measuredAt, dropOn));
            }
        }
        if (reader.Errors.Count > 0) return new(null, reader.Errors);
        return new(new TrackCatalog(tracks), []);
    }
}
