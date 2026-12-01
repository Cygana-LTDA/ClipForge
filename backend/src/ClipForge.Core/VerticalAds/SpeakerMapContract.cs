using System.Text.Json;

namespace ClipForge.Core.VerticalAds;

public sealed record SpeakerWord(string Text, double Start, double End, double? P, double Db, string Speaker, string? Gaze);

public sealed record SpeakerPhrase(string Speaker, double Start, double End, string Text, double Db, string? GazeStrip);

public sealed record SpeakerRegion(double Start, double End, double P85);

public sealed record SpeakerFace(double? X, double? Y, string Method);

/// <summary>
/// <c>clipforge.speaker-map</c> normalized to the v1 shape. <see cref="SourceVersion"/> is 0 for the legacy files
/// written before the contract existed (batch of 2026-11-30, no <c>schema</c> key); their v1-only fields
/// (<c>language</c>, <c>floorDb</c>, <c>split</c>, <c>face</c>, word <c>gaze</c>, phrase <c>gazeStrip</c>) stay null
/// instead of being guessed.
/// </summary>
public sealed record SpeakerMap(
    int SourceVersion,
    string Source,
    string? Language,
    double Threshold,
    double? FloorDb,
    bool? Split,
    SpeakerFace? Face,
    IReadOnlyList<SpeakerWord> Words,
    IReadOnlyList<SpeakerPhrase> Phrases,
    IReadOnlyList<SpeakerRegion> Regions);

public static class SpeakerMapContract
{
    public const string Schema = "clipforge.speaker-map";
    public const string Presenter = "presenter";
    public const string Offscreen = "offscreen";
    // A full raw take transcribed without VAD can hold thousands of words.
    public const int MaximumCharacters = 64 * 1024 * 1024;
    private static readonly string[] Speakers = [Presenter, Offscreen];
    private static readonly string[] Gazes = ["camera", "away", "unknown"];
    private static readonly string[] FaceMethods = ["manual", "edit", "auto", "none"];

    public static VerticalAdParseResult<SpeakerMap> Parse(string json)
    {
        using var document = ContractReader.Parse(json, MaximumCharacters, out var parseError);
        if (document is null) return new(null, [parseError!]);
        var reader = new ContractReader();
        var root = document.RootElement;
        int version;
        // Compatibility path: a document without `schema` is the legacy v0 layout of speakers.py before item 1.
        // Any document that declares a schema must be a supported speaker-map version.
        if (!ContractReader.Has(root, "schema"))
        {
            if (ContractReader.Has(root, "version"))
                reader.Error("unsupported_schema", "$.schema", "Um speakers.json com version precisa declarar schema \"clipforge.speaker-map\".");
            version = 0;
        }
        else
        {
            reader.RequireContract(root, Schema, [1], out version);
            if (version == 0) return new(null, reader.Errors);
        }

        var source = reader.RequiredString(root, "source", "$.source", 2000);
        var language = version == 1 ? reader.OptionalString(root, "language", "$.language", 20) : null;
        var threshold = reader.RequiredNumber(root, "threshold", "$.threshold", -200, 50);
        double? floor = null;
        bool? split = null;
        SpeakerFace? face = null;
        if (version == 1)
        {
            floor = reader.RequiredNumber(root, "floorDb", "$.floorDb", -200, 50);
            split = reader.RequiredBool(root, "split", "$.split");
            face = ReadFace(reader, root);
        }

        var words = new List<SpeakerWord>();
        if (reader.RequiredArray(root, "words", "$.words") is { } wordItems)
        {
            var index = 0;
            foreach (var item in wordItems.EnumerateArray())
            {
                var path = $"$.words[{index++}]";
                if (item.ValueKind != JsonValueKind.Object)
                {
                    reader.Error("invalid_type", path, "Cada palavra deve ser um objeto.");
                    continue;
                }
                var text = reader.OptionalLooseString(item, "text", path + ".text", 200);
                if (!ContractReader.IsPresent(item, "text")) reader.Error("missing_property", path + ".text", "Campo obrigatório ausente.");
                var (start, end) = ReadSpan(reader, item, path);
                var p = reader.OptionalNumber(item, "p", path + ".p", 0, 1);
                var db = reader.RequiredNumber(item, "db", path + ".db", -400, 50);
                var speaker = ReadSpeaker(reader, item, path);
                var gaze = version == 1 ? ReadEnum(reader, item, "gaze", path + ".gaze", Gazes) : null;
                if (split == false && speaker == Offscreen)
                    reader.Error("offscreen_without_split", path + ".speaker", "Com split=false todas as palavras são do apresentador.");
                if (text is not null && start is not null && end is not null && db is not null && speaker is not null)
                    words.Add(new(text, start.Value, end.Value, p, db.Value, speaker, gaze));
            }
        }

        var phrases = new List<SpeakerPhrase>();
        if (reader.RequiredArray(root, "phrases", "$.phrases") is { } phraseItems)
        {
            var index = 0;
            foreach (var item in phraseItems.EnumerateArray())
            {
                var path = $"$.phrases[{index++}]";
                if (item.ValueKind != JsonValueKind.Object)
                {
                    reader.Error("invalid_type", path, "Cada frase deve ser um objeto.");
                    continue;
                }
                var speaker = ReadSpeaker(reader, item, path);
                var (start, end) = ReadSpan(reader, item, path);
                var text = reader.OptionalLooseString(item, "text", path + ".text", 20_000);
                if (!ContractReader.IsPresent(item, "text")) reader.Error("missing_property", path + ".text", "Campo obrigatório ausente.");
                var db = reader.RequiredNumber(item, "db", path + ".db", -400, 50);
                var strip = version == 1 ? reader.OptionalString(item, "gazeStrip", path + ".gazeStrip", 500) : null;
                // The app serves strips from the map's folder, so a strip may never point outside it.
                if (strip is not null && !VerticalAdNames.IsRelativeInside(strip))
                {
                    reader.Error("invalid_gaze_strip", path + ".gazeStrip", "gazeStrip deve ser um caminho relativo dentro da pasta do speakers.json.");
                    strip = null;
                }
                if (split == false && speaker == Offscreen)
                    reader.Error("offscreen_without_split", path + ".speaker", "Com split=false todas as frases são do apresentador.");
                if (speaker is not null && start is not null && end is not null && text is not null && db is not null)
                    phrases.Add(new(speaker, start.Value, end.Value, text, db.Value, strip));
            }
        }

        var regions = new List<SpeakerRegion>();
        if (reader.RequiredArray(root, "regions", "$.regions") is { } regionItems)
        {
            var index = 0;
            foreach (var item in regionItems.EnumerateArray())
            {
                var path = $"$.regions[{index++}]";
                if (item.ValueKind != JsonValueKind.Object)
                {
                    reader.Error("invalid_type", path, "Cada região deve ser um objeto.");
                    continue;
                }
                var (start, end) = ReadSpan(reader, item, path);
                var p85 = reader.RequiredNumber(item, "p85", path + ".p85", -400, 50);
                if (start is not null && end is not null && p85 is not null)
                    regions.Add(new(start.Value, end.Value, p85.Value));
            }
        }

        if (reader.Errors.Count > 0 || source is null || threshold is null) return new(null, reader.Errors);
        return new(new SpeakerMap(version, source, language, threshold.Value, floor, split, face, words, phrases, regions), []);
    }

    private static SpeakerFace? ReadFace(ContractReader reader, JsonElement root)
    {
        if (reader.OptionalObject(root, "face", "$.face") is not { } face) return null;
        var method = ReadEnum(reader, face, "method", "$.face.method", FaceMethods);
        if (!ContractReader.IsPresent(face, "method")) reader.Error("missing_property", "$.face.method", "Campo obrigatório ausente.");
        var x = reader.OptionalNumber(face, "x", "$.face.x", 0, 10_000);
        var y = reader.OptionalNumber(face, "y", "$.face.y", 0, 10_000);
        if (method is not null and not "none" && (x is null || y is null))
            reader.Error("missing_face_position", "$.face", "face.x e face.y são obrigatórios quando method não é none.");
        return method is null ? null : new(x, y, method);
    }

    private static (double? Start, double? End) ReadSpan(ContractReader reader, JsonElement item, string path)
    {
        var start = reader.RequiredNumber(item, "start", path + ".start", 0, 86_400);
        var end = reader.RequiredNumber(item, "end", path + ".end", 0, 86_400);
        // Whisper may emit zero-length words; only a reversed span is invalid.
        if (start is not null && end is not null && end < start)
        {
            reader.Error("end_before_start", path + ".end", "end não pode ser menor que start.");
            return (null, null);
        }
        return (start, end);
    }

    private static string? ReadSpeaker(ContractReader reader, JsonElement item, string path)
    {
        var speaker = reader.RequiredString(item, "speaker", path + ".speaker", 20);
        if (speaker is null || Speakers.Contains(speaker)) return speaker;
        reader.Error("invalid_speaker", path + ".speaker", "speaker deve ser presenter ou offscreen.");
        return null;
    }

    private static string? ReadEnum(ContractReader reader, JsonElement item, string name, string path, IReadOnlyCollection<string> allowed)
    {
        var value = reader.OptionalString(item, name, path, 20);
        if (value is null || allowed.Contains(value)) return value;
        reader.Error("invalid_value", path, $"Use um destes valores: {string.Join(", ", allowed)}.");
        return null;
    }
}
