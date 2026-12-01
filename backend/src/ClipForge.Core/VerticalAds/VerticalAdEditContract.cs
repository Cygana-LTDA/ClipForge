using System.Text.Json;
using System.Text.RegularExpressions;

namespace ClipForge.Core.VerticalAds;

/// <summary>Reframe applied to a decoded source before the per-take zoom (<c>frame</c> in the edit).</summary>
public sealed record VerticalAdFrame(double Scale, int CropX, int CropY, double FaceX, double FaceY)
{
    // adlib.FRAME_DEFAULTS (historically build.stage_base's fr.get("scale", 1.2), ...). They apply when `frame` or
    // one of its fields is absent, in v1 and v2; documented behavior, not a repair.
    public static readonly VerticalAdFrame BuildDefaults = new(1.2, 0, 220, 648, 690);

    public VerticalAdFrame Apply(VerticalAdFrameOverride? overrides) => overrides is null
        ? this
        : new(overrides.Scale ?? Scale, overrides.CropX ?? CropX, overrides.CropY ?? CropY,
            overrides.FaceX ?? FaceX, overrides.FaceY ?? FaceY);
}

/// <summary>Per-take frame (v2 only). Each field present replaces the global one; absent fields inherit it.</summary>
public sealed record VerticalAdFrameOverride(double? Scale, int? CropX, int? CropY, double? FaceX, double? FaceY);

/// <summary>One decoded source. A v1 edit exposes its single <c>source</c> as the id <see cref="VerticalAdEditContract.MainSourceId"/>.</summary>
public sealed record VerticalAdSource(string Id, string File, string? Tonemap);

public sealed record VerticalAdTake(
    string Id,
    string Source,
    double Start,
    double End,
    double Zoom,
    string? Text,
    IReadOnlyList<string> Keywords,
    VerticalAdFrameOverride? FrameOverride,
    VerticalAdFrame Frame);

public sealed record VerticalAdMusic(string File, string License, double? Bpm, double? DropAt, VerticalAdAnchor? DropOn, bool HasEnding);

public sealed record VerticalAdOverlay(string Timeline, string? Html, string? Css);

public sealed record VerticalAdCover(VerticalAdAnchor At, string Output);

/// <summary>
/// Validated <c>clipforge.vertical-ad-edit</c> v1 or v2. Paths keep the exact text of the document: <c>sources</c>,
/// <c>music.file</c> and <c>overlay.*</c> are relative to the edit.json folder, while <c>output</c> and
/// <c>cover.output</c> are relative to the repository root (the Skill's <c>repo_path</c>).
/// </summary>
public sealed record VerticalAdEdit(
    int Version,
    string Title,
    string Brand,
    string Language,
    string? Hotwords,
    int Fps,
    VerticalAdFrame Frame,
    string Tonemap,
    string Grade,
    double IntroSeconds,
    double VideoLead,
    IReadOnlyList<VerticalAdSource> Sources,
    IReadOnlyList<VerticalAdTake> Takes,
    double EndCardSeconds,
    VerticalAdMusic? Music,
    IReadOnlyDictionary<string, string> Colors,
    VerticalAdOverlay Overlay,
    VerticalAdCover? Cover,
    string Output)
{
    public VerticalAdSource SourceOf(VerticalAdTake take) => Sources.First(source => source.Id == take.Source);

    /// <summary>Effective tonemap of a source: its own value in v2, else the top-level one ("padrão = topo").</summary>
    public string TonemapOf(VerticalAdSource source) => source.Tonemap ?? Tonemap;
}

/// <summary>Output-time layout of the edit, frame-exact like <c>adlib.load_edit</c>.</summary>
public sealed record VerticalAdTimeline(int Fps, double Intro, double EndCard, double Total, int TotalFrames, IReadOnlyList<VerticalAdTakeSpan> Takes);

public sealed record VerticalAdTakeSpan(string Id, double Out, double OutEnd, int Frames);

public static class VerticalAdEditContract
{
    public const string Schema = "clipforge.vertical-ad-edit";
    public const string MainSourceId = "main";
    public const int MaximumCharacters = 4 * 1024 * 1024;
    private static readonly int[] Versions = [1, 2];
    private static readonly string[] Tonemaps = ["auto", "on", "off"];
    private static readonly string[] Grades = ["lotus-dark", "neutral"];
    // adlib.FRAME_KEYS and the keys accepted by adlib._load_sources (v2 rejects anything else).
    private static readonly string[] FrameKeys = ["scale", "cropX", "cropY", "face"];
    private static readonly string[] SourceKeys = ["file", "tonemap"];
    private static readonly Regex BrandRegex = new("^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$", RegexOptions.CultureInvariant);
    private static readonly Regex ColorKeyRegex = new("^[A-Za-z][A-Za-z0-9_-]{0,63}$", RegexOptions.CultureInvariant);
    private static readonly Regex ColorValueRegex = new("^#[0-9A-Fa-f]{6}$", RegexOptions.CultureInvariant);

    public static VerticalAdParseResult<VerticalAdEdit> Parse(string json)
    {
        using var document = ContractReader.Parse(json, MaximumCharacters, out var parseError);
        if (document is null) return new(null, [parseError!]);
        var reader = new ContractReader();
        var edit = Read(document.RootElement, reader);
        return new(edit, reader.Errors);
    }

    /// <summary>
    /// <c>colors</c> may only override keys that the brand kit (<c>brands/&lt;brand&gt;/brand.json</c>) already
    /// defines: an unknown key would become a CSS variable no template rule reads (same rule as
    /// <c>build.apply_color_overrides</c>).
    /// </summary>
    public static IReadOnlyList<VerticalAdContractError> ValidateColorKeys(VerticalAdEdit edit, IReadOnlyCollection<string> kitKeys) =>
        edit.Colors.Keys.Where(key => !kitKeys.Contains(key)).Order(StringComparer.Ordinal)
            .Select(key => new VerticalAdContractError("unknown_color_key", $"$.colors.{key}",
                $"O kit \"{edit.Brand}\" não define a cor \"{key}\" (chaves do kit: {string.Join(", ", kitKeys.Order(StringComparer.Ordinal))}).")).ToArray();

    /// <summary>Frame-exact output positions: each take is rounded to whole frames and the end is re-derived from them.</summary>
    public static VerticalAdTimeline ComputeTimeline(VerticalAdEdit edit)
    {
        var fps = edit.Fps;
        var introFrames = (int)Math.Round(edit.IntroSeconds * fps, MidpointRounding.ToEven);
        var position = (double)introFrames / fps;
        var spans = new List<VerticalAdTakeSpan>();
        var takeFrames = 0;
        foreach (var take in edit.Takes)
        {
            // Python's round() is banker's rounding; MidpointRounding.ToEven keeps the same frame counts.
            var frames = (int)Math.Round((take.End - take.Start) * fps, MidpointRounding.ToEven);
            var end = position + (double)frames / fps;
            spans.Add(new(take.Id, position, end, frames));
            position = end;
            takeFrames += frames;
        }
        var endFrames = (int)Math.Round(edit.EndCardSeconds * fps, MidpointRounding.ToEven);
        var totalFrames = introFrames + takeFrames + endFrames;
        return new(fps, (double)introFrames / fps, position, (double)totalFrames / fps, totalFrames, spans);
    }

    /// <summary>
    /// Earliest output second an anchor can resolve to without word timings: a word anchor never resolves before the
    /// start of its take, so the take start (plus offset) is a safe lower bound. Exact word times live in the build's
    /// timing.js, which Core does not read.
    /// </summary>
    public static double EarliestTime(VerticalAdAnchor anchor, VerticalAdTimeline timeline)
    {
        var baseTime = anchor.Kind switch
        {
            VerticalAdAnchorKind.Seconds => anchor.Seconds ?? 0,
            VerticalAdAnchorKind.EndCard => timeline.EndCard,
            VerticalAdAnchorKind.Total => timeline.Total,
            _ => timeline.Takes.First(span => span.Id == anchor.TakeId).Out,
        };
        return baseTime + anchor.Offset;
    }

    private static VerticalAdEdit? Read(JsonElement root, ContractReader reader)
    {
        reader.RequireContract(root, Schema, Versions, out var version);
        if (version == 0) return null;

        var title = reader.RequiredString(root, "title", "$.title", 300);
        var brand = reader.RequiredString(root, "brand", "$.brand", 64);
        if (brand is not null && !BrandRegex.IsMatch(brand))
            reader.Error("invalid_brand", "$.brand", "brand deve ser o nome de uma pasta de brands/ (letras, dígitos, _ ou -).");
        var language = reader.OptionalString(root, "language", "$.language", 20) ?? "pt";
        var hotwords = reader.OptionalLooseString(root, "hotwords", "$.hotwords", 2000);
        var fps = reader.OptionalInteger(root, "fps", "$.fps", 1, 120) ?? 30;
        var tonemap = ReadEnum(reader, root, "tonemap", "$.tonemap", Tonemaps) ?? "auto";
        var grade = ReadEnum(reader, root, "grade", "$.grade", Grades) ?? "lotus-dark";

        var frame = ReadGlobalFrame(reader, root, version);

        var sources = ReadSources(reader, root, version);
        var sourceIds = sources.Select(source => source.Id).ToHashSet(StringComparer.Ordinal);

        double intro = 0, lead = 0;
        if (reader.RequiredObject(root, "intro", "$.intro") is { } introElement)
        {
            intro = reader.RequiredNumber(introElement, "seconds", "$.intro.seconds", 0, 60) ?? 0;
            lead = reader.OptionalNumber(introElement, "videoLead", "$.intro.videoLead", 0, 60) ?? 0;
        }
        double endCard = 0;
        if (reader.RequiredObject(root, "endCard", "$.endCard") is { } endElement)
            endCard = reader.RequiredNumber(endElement, "seconds", "$.endCard.seconds", 0, 60) ?? 0;

        var takes = ReadTakes(reader, root, version, frame, sourceIds);
        var takesById = takes.GroupBy(take => take.Id, StringComparer.Ordinal).ToDictionary(group => group.Key, group => group.First(), StringComparer.Ordinal);

        if (reader.OptionalObject(root, "captions", "$.captions") is { } captions)
        {
            reader.OptionalInteger(captions, "maxWords", "$.captions.maxWords", 1, 12);
            ReadAnchor(reader, captions, "problemUntil", "$.captions.problemUntil", takesById, required: false);
        }
        if (reader.OptionalArray(root, "glitch", "$.glitch") is { } glitches)
        {
            var index = 0;
            foreach (var glitch in glitches.EnumerateArray())
            {
                var path = $"$.glitch[{index++}]";
                if (glitch.ValueKind != JsonValueKind.Object)
                {
                    reader.Error("invalid_type", path, "Cada glitch deve ser um objeto.");
                    continue;
                }
                ReadAnchor(reader, glitch, "at", path + ".at", takesById, required: true);
                reader.OptionalNumber(glitch, "before", path + ".before", 0, 10);
                reader.OptionalNumber(glitch, "after", path + ".after", 0, 10);
            }
        }
        var music = ReadMusic(reader, root, takesById);
        if (reader.OptionalObject(root, "mix", "$.mix") is { } mix)
        {
            foreach (var key in new[] { "lufs", "truePeak", "musicDb", "sfxDb" })
                reader.OptionalNumber(mix, key, $"$.mix.{key}", -60, 20);
            reader.OptionalNumber(mix, "duckThreshold", "$.mix.duckThreshold", 0, 1, exclusiveMinimum: true);
            reader.OptionalNumber(mix, "duckRatio", "$.mix.duckRatio", 1, 20);
        }
        if (reader.OptionalArray(root, "sfx", "$.sfx") is { } effects)
        {
            var index = 0;
            foreach (var effect in effects.EnumerateArray())
            {
                var path = $"$.sfx[{index++}]";
                if (effect.ValueKind != JsonValueKind.Object)
                {
                    reader.Error("invalid_type", path, "Cada efeito deve ser um objeto.");
                    continue;
                }
                // Synthesis parameters belong to sfx.py; the contract only pins the type and the anchors.
                reader.RequiredString(effect, "type", path + ".type", 40);
                ReadAnchor(reader, effect, "at", path + ".at", takesById, required: true);
                ReadAnchor(reader, effect, "until", path + ".until", takesById, required: false);
            }
        }
        var colors = ReadColors(reader, root);
        var overlay = ReadOverlay(reader, root);
        VerticalAdCover? cover = null;
        if (reader.OptionalObject(root, "cover", "$.cover") is { } coverElement)
        {
            var at = ReadAnchor(reader, coverElement, "at", "$.cover.at", takesById, required: true);
            var coverOutput = reader.RequiredString(coverElement, "output", "$.cover.output", 1000);
            if (at is not null && coverOutput is not null) cover = new(at, coverOutput);
        }
        var output = reader.RequiredString(root, "output", "$.output", 1000);
        if (output is not null && !output.EndsWith(".mp4", StringComparison.OrdinalIgnoreCase))
            reader.Error("invalid_output", "$.output", "output deve apontar para um arquivo .mp4.");

        if (reader.Errors.Count > 0 || title is null || brand is null || output is null || overlay is null) return null;
        return new(version, title, brand, language, hotwords, fps, frame, tonemap, grade, intro, lead, sources, takes, endCard,
            music, colors, overlay, cover, output);
    }

    private static List<VerticalAdSource> ReadSources(ContractReader reader, JsonElement root, int version)
    {
        var sources = new List<VerticalAdSource>();
        if (version == 1)
        {
            // v1 is read exactly as the Skill always did: one top-level source. A `sources` map in a v1 file would be
            // ignored by build.py v1, so it is an error instead of a silent no-op.
            if (ContractReader.Has(root, "sources"))
                reader.Error("sources_requires_v2", "$.sources", "sources só existe na versão 2; em v1 use source.");
            var file = reader.RequiredString(root, "source", "$.source", 1000);
            if (file is not null) sources.Add(new(MainSourceId, file, null));
            return sources;
        }
        if (ContractReader.Has(root, "source"))
            reader.Error("top_level_source_forbidden", "$.source", "Em v2 o campo source do topo é proibido; declare as fontes em sources.");
        if (reader.RequiredObject(root, "sources", "$.sources") is not { } map) return sources;
        foreach (var property in map.EnumerateObject())
        {
            var path = $"$.sources.{property.Name}";
            if (!VerticalAdNames.IsIdentifier(property.Name))
            {
                reader.Error("invalid_source_id", path, "O id da fonte deve seguir ^[A-Za-z0-9_-]{1,32}$.");
                continue;
            }
            if (property.Value.ValueKind != JsonValueKind.Object)
            {
                reader.Error("invalid_type", path, "Cada fonte deve ser um objeto com file.");
                continue;
            }
            // adlib._load_sources: only file and tonemap; a typo would otherwise be ignored by the render.
            RejectUnknownProperties(reader, property.Value, path, SourceKeys);
            var file = reader.RequiredString(property.Value, "file", path + ".file", 1000);
            // Absent tonemap inherits the top-level one; an explicit null is not "absent" for the Skill (it is
            // rejected as not one of auto/on/off), so it is an error here too.
            string? tonemap = null;
            if (property.Value.TryGetProperty("tonemap", out var tonemapValue))
            {
                tonemap = reader.ReadString(tonemapValue, path + ".tonemap", 40, allowNull: false);
                if (tonemap is not null && !Tonemaps.Contains(tonemap))
                {
                    reader.Error("invalid_value", path + ".tonemap", $"Use um destes valores: {string.Join(", ", Tonemaps)}.");
                    tonemap = null;
                }
            }
            if (file is not null) sources.Add(new(property.Name, file, tonemap));
        }
        if (sources.Count == 0 && reader.Errors.All(error => !error.Path.StartsWith("$.sources", StringComparison.Ordinal)))
            reader.Error("missing_sources", "$.sources", "Declare ao menos uma fonte.");
        return sources;
    }

    private static List<VerticalAdTake> ReadTakes(ContractReader reader, JsonElement root, int version, VerticalAdFrame globalFrame,
        IReadOnlySet<string> sourceIds)
    {
        var takes = new List<VerticalAdTake>();
        if (reader.RequiredArray(root, "takes", "$.takes") is not { } items) return takes;
        if (items.GetArrayLength() == 0)
        {
            reader.Error("missing_takes", "$.takes", "Declare ao menos um trecho.");
            return takes;
        }
        var ids = new HashSet<string>(StringComparer.Ordinal);
        var index = 0;
        foreach (var item in items.EnumerateArray())
        {
            var path = $"$.takes[{index++}]";
            if (item.ValueKind != JsonValueKind.Object)
            {
                reader.Error("invalid_type", path, "Cada trecho deve ser um objeto.");
                continue;
            }
            var id = reader.RequiredString(item, "id", path + ".id", 32);
            if (id is not null && !VerticalAdNames.IsIdentifier(id))
            {
                reader.Error("invalid_take_id", path + ".id", "O id do trecho deve seguir ^[A-Za-z0-9_-]{1,32}$.");
                id = null;
            }
            if (id is not null && !ids.Add(id))
                reader.Error("duplicate_take_id", path + ".id", $"O id de trecho \"{id}\" se repete.");
            var start = reader.RequiredNumber(item, "start", path + ".start", 0, 86_400);
            var end = reader.RequiredNumber(item, "end", path + ".end", 0, 86_400);
            if (start is not null && end is not null && end <= start)
                reader.Error("end_before_start", path + ".end", "end deve ser maior que start.");
            var zoom = reader.OptionalNumber(item, "zoom", path + ".zoom", 0, 4, exclusiveMinimum: true) ?? 1.0;
            var text = reader.OptionalString(item, "text", path + ".text", 2000);
            var keywords = new List<string>();
            if (reader.OptionalArray(item, "keywords", path + ".keywords") is { } words)
            {
                var keywordIndex = 0;
                foreach (var word in words.EnumerateArray())
                {
                    var value = reader.ReadString(word, $"{path}.keywords[{keywordIndex++}]", 100, allowNull: false);
                    if (value is not null) keywords.Add(value);
                }
            }

            string source = VerticalAdEditContract.MainSourceId;
            VerticalAdFrameOverride? overrides = null;
            if (version == 1)
            {
                // build.py v1 ignores these fields; accepting them would let a v1 file look multi-source while
                // rendering everything from the single source with the global frame.
                if (ContractReader.Has(item, "source"))
                    reader.Error("take_source_requires_v2", path + ".source", "takes[].source só existe na versão 2.");
                if (ContractReader.Has(item, "frame"))
                    reader.Error("take_frame_requires_v2", path + ".frame", "takes[].frame só existe na versão 2.");
            }
            else
            {
                var declared = reader.RequiredString(item, "source", path + ".source", 32);
                if (declared is not null && !sourceIds.Contains(declared))
                    reader.Error("unknown_source", path + ".source", $"A fonte \"{declared}\" não existe em sources.");
                source = declared ?? source;
                if (item.TryGetProperty("frame", out var frameElement))
                {
                    // adlib: `"frame" in t` → validate_frame, so an explicit null is an error, not "no override".
                    if (frameElement.ValueKind == JsonValueKind.Object) overrides = ReadFrame(reader, frameElement, path + ".frame", strict: true);
                    else reader.Error("invalid_type", path + ".frame", "frame deve ser um objeto {scale, cropX, cropY, face}.");
                }
            }
            if (id is not null && start is not null && end is not null)
                takes.Add(new(id, source, start.Value, end.Value, zoom, text, keywords, overrides, globalFrame.Apply(overrides)));
        }
        return takes;
    }

    /// <summary>
    /// Top-level <c>frame</c> is optional in v1 and v2: absent fields (or the whole object) take
    /// <see cref="VerticalAdFrame.BuildDefaults"/>, exactly like <c>adlib.load_edit</c>
    /// (<c>{**FRAME_DEFAULTS, **global_frame, ...}</c>). v1 keeps its historical reading (<c>d.get("frame") or {}</c>:
    /// null means absent, unknown keys are ignored); v2 is validated like <c>adlib.validate_frame</c>.
    /// </summary>
    private static VerticalAdFrame ReadGlobalFrame(ContractReader reader, JsonElement root, int version)
    {
        if (!root.TryGetProperty("frame", out var value)) return VerticalAdFrame.BuildDefaults;
        if (value.ValueKind == JsonValueKind.Object)
            return VerticalAdFrame.BuildDefaults.Apply(ReadFrame(reader, value, "$.frame", strict: version >= 2));
        if (value.ValueKind == JsonValueKind.Null && version == 1) return VerticalAdFrame.BuildDefaults;
        reader.Error("invalid_type", "$.frame", "frame deve ser um objeto {scale, cropX, cropY, face}.");
        return VerticalAdFrame.BuildDefaults;
    }

    /// <summary>
    /// Reads a frame object. <paramref name="strict"/> (v2) mirrors <c>adlib.validate_frame</c>: an unknown key such
    /// as <c>cropx</c> would otherwise be ignored and the take rendered with the inherited crop, and a null field is
    /// not a number, so both are errors instead of silent fallbacks.
    /// </summary>
    private static VerticalAdFrameOverride ReadFrame(ContractReader reader, JsonElement frame, string path, bool strict)
    {
        if (strict) RejectUnknownProperties(reader, frame, path, FrameKeys);
        var scale = frame.TryGetProperty("scale", out var scaleValue)
            ? reader.ReadNumber(scaleValue, path + ".scale", 0, 10, exclusiveMinimum: true, allowNull: !strict) : null;
        var cropX = frame.TryGetProperty("cropX", out var cropXValue)
            ? reader.ReadInteger(cropXValue, path + ".cropX", 0, 20_000, allowNull: !strict) : null;
        var cropY = frame.TryGetProperty("cropY", out var cropYValue)
            ? reader.ReadInteger(cropYValue, path + ".cropY", 0, 20_000, allowNull: !strict) : null;
        double? faceX = null, faceY = null;
        if (frame.TryGetProperty("face", out var face) && (strict || face.ValueKind != JsonValueKind.Null))
        {
            if (face.ValueKind != JsonValueKind.Array || face.GetArrayLength() != 2)
                reader.Error("invalid_face", path + ".face", "face deve ser [x, y] no quadro de saída.");
            else
            {
                faceX = reader.ReadNumber(face[0], path + ".face[0]", 0, 4000, false, allowNull: false);
                faceY = reader.ReadNumber(face[1], path + ".face[1]", 0, 4000, false, allowNull: false);
            }
        }
        return new(scale, cropX, cropY, faceX, faceY);
    }

    private static VerticalAdMusic? ReadMusic(ContractReader reader, JsonElement root, IReadOnlyDictionary<string, VerticalAdTake> takes)
    {
        // Optional: without music the build mixes voice and effects only and the track is added later.
        if (reader.OptionalObject(root, "music", "$.music") is not { } music) return null;
        var file = reader.RequiredString(music, "file", "$.music.file", 1000);
        var license = reader.RequiredString(music, "license", "$.music.license", 1000);
        var bpm = reader.OptionalNumber(music, "bpm", "$.music.bpm", 0, 400, exclusiveMinimum: true);
        var dropAt = reader.OptionalNumber(music, "dropAt", "$.music.dropAt", 0, 86_400);
        var dropOn = ReadAnchor(reader, music, "dropOn", "$.music.dropOn", takes, required: false);
        var ending = reader.OptionalObject(music, "ending", "$.music.ending");
        if (ending is { } endingValue)
        {
            reader.OptionalNumber(endingValue, "start", "$.music.ending.start", 0, 86_400);
            ReadAnchor(reader, endingValue, "at", "$.music.ending.at", takes, required: false);
            reader.OptionalNumber(endingValue, "gainDb", "$.music.ending.gainDb", -60, 24);
            reader.OptionalNumber(endingValue, "fadeOutAfter", "$.music.ending.fadeOutAfter", 0, 600);
            reader.OptionalNumber(endingValue, "fadeDur", "$.music.ending.fadeDur", 0, 60);
        }
        return file is null || license is null ? null : new(file, license, bpm, dropAt, dropOn, ending is not null);
    }

    private static IReadOnlyDictionary<string, string> ReadColors(ContractReader reader, JsonElement root)
    {
        var colors = new SortedDictionary<string, string>(StringComparer.Ordinal);
        if (reader.OptionalObject(root, "colors", "$.colors") is not { } map) return colors;
        foreach (var property in map.EnumerateObject())
        {
            var path = $"$.colors.{property.Name}";
            if (!ColorKeyRegex.IsMatch(property.Name))
            {
                reader.Error("invalid_color_key", path, "A chave de cor deve ser um nome de cor do brand.json.");
                continue;
            }
            var value = reader.ReadString(property.Value, path, 7, allowNull: false);
            if (value is null) continue;
            if (!ColorValueRegex.IsMatch(value))
                reader.Error("invalid_color", path, "A cor deve estar no formato #RRGGBB.");
            else colors[property.Name] = value;
        }
        return colors;
    }

    private static VerticalAdOverlay? ReadOverlay(ContractReader reader, JsonElement root)
    {
        if (reader.RequiredObject(root, "overlay", "$.overlay") is not { } overlay) return null;
        var timeline = reader.RequiredString(overlay, "timeline", "$.overlay.timeline", 1000);
        var html = reader.OptionalString(overlay, "html", "$.overlay.html", 1000);
        var css = reader.OptionalString(overlay, "css", "$.overlay.css", 1000);
        if (html is not null && !(html.EndsWith(".html", StringComparison.OrdinalIgnoreCase) || html.EndsWith(".htm", StringComparison.OrdinalIgnoreCase)))
            reader.Error("invalid_overlay_html", "$.overlay.html", "overlay.html deve apontar para um arquivo .html.");
        if (css is not null && !css.EndsWith(".css", StringComparison.OrdinalIgnoreCase))
            reader.Error("invalid_overlay_css", "$.overlay.css", "overlay.css deve apontar para um arquivo .css.");
        return timeline is null ? null : new(timeline, html, css);
    }

    private static VerticalAdAnchor? ReadAnchor(ContractReader reader, JsonElement obj, string name, string path,
        IReadOnlyDictionary<string, VerticalAdTake> takes, bool required)
    {
        if (!obj.TryGetProperty(name, out var value) || value.ValueKind == JsonValueKind.Null)
        {
            if (required) reader.Error("missing_property", path, "Campo obrigatório ausente.");
            return null;
        }
        VerticalAdAnchor? anchor;
        if (value.ValueKind == JsonValueKind.Number)
        {
            var seconds = reader.ReadNumber(value, path, 0, 86_400, false, allowNull: false);
            return seconds is null ? null : VerticalAdAnchor.FromSeconds(seconds.Value);
        }
        if (value.ValueKind != JsonValueKind.String)
        {
            reader.Error("invalid_anchor", path, "A âncora deve ser um número de segundos ou um texto como R1:palavra.");
            return null;
        }
        if (!VerticalAdAnchor.TryParse(value.GetString(), out anchor, out var error))
        {
            reader.Error("invalid_anchor", path, error!);
            return null;
        }
        // Takes are validated before the anchors; a take that failed validation is reported once, at its own path.
        var problem = anchor!.ValidateAgainst(takes);
        if (problem is not null)
        {
            reader.Error("unresolvable_anchor", path, problem);
            return null;
        }
        return anchor;
    }

    private static void RejectUnknownProperties(ContractReader reader, JsonElement obj, string path, IReadOnlyCollection<string> allowed)
    {
        foreach (var property in obj.EnumerateObject())
            if (!allowed.Contains(property.Name))
                reader.Error("unknown_property", $"{path}.{property.Name}",
                    $"Campo desconhecido; os permitidos são: {string.Join(", ", allowed)}.");
    }

    private static string? ReadEnum(ContractReader reader, JsonElement obj, string name, string path, IReadOnlyCollection<string> allowed)
    {
        var value = reader.OptionalString(obj, name, path, 40);
        if (value is null || allowed.Contains(value)) return value;
        reader.Error("invalid_value", path, $"Use um destes valores: {string.Join(", ", allowed)}.");
        return null;
    }
}
