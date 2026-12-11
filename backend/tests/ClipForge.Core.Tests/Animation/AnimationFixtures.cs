using System.Text;
using System.Text.Json;
using ClipForge.Core.Animation;
using ClipForge.Core.Transcripts;

namespace ClipForge.Core.Tests.Animation;

/// <summary>
/// Loads <c>animation/fixtures/</c> (linked into the test output) the way the harness in
/// <c>animation/fixtures/README.md</c> describes. The context file is a harness format, not a
/// public contract: the API builds the same context from the database and the disk.
/// </summary>
internal static class AnimationFixtures
{
    public static readonly string Root = Path.Combine(AppContext.BaseDirectory, "Fixtures", "animation");

    private static readonly Lazy<AnimationValidationContext> DefaultContextValue =
        new(() => LoadContext(Path.Combine(Root, "context", "default.context.json")));

    public static AnimationValidationContext DefaultContext => DefaultContextValue.Value;

    public static string FullPath(params string[] parts) => Path.Combine([Root, .. parts]);

    public static IEnumerable<string> ExpectedFiles(string folder) =>
        Directory.GetFiles(Path.Combine(Root, folder), "*.expected.json", SearchOption.AllDirectories)
            .Select(path => Path.GetRelativePath(Root, path).Replace('\\', '/'))
            .Order(StringComparer.Ordinal);

    public static AnimationManifest LoadManifest(string path)
    {
        var result = AnimationManifestParser.Parse(File.ReadAllBytes(path));
        Assert.True(result.Valid, string.Join("; ", result.Issues.Select(issue => $"{issue.Code} {issue.Path} {issue.Message}")));
        return result.Manifest!;
    }

    public static AnimationValidationContext LoadContext(string contextPath)
    {
        using var context = JsonDocument.Parse(File.ReadAllBytes(contextPath));
        var root = context.RootElement;
        var directory = Path.GetDirectoryName(contextPath)!;
        var manifest = LoadManifest(Path.GetFullPath(Path.Combine(directory, root.GetProperty("manifestFile").GetString()!)));
        var transcripts = root.GetProperty("transcriptFiles").EnumerateArray()
            .Select(file => LoadTranscript(Path.GetFullPath(Path.Combine(directory, file.GetString()!))))
            .ToArray();
        var narrations = root.GetProperty("narrations").EnumerateArray()
            .Select(item => new AnimationNarrationRevision(
                item.GetProperty("narrationRevisionId").GetGuid(),
                // null = narration audio not transcribed yet (audio.narration.transcript_missing).
                item.GetProperty("transcriptRevisionId").ValueKind == JsonValueKind.Null
                    ? null
                    : item.GetProperty("transcriptRevisionId").GetGuid(),
                item.GetProperty("durationSeconds").GetDouble()))
            .ToArray();
        var assets = root.GetProperty("assets").EnumerateArray()
            .Select(item => new AnimationProjectAsset(item.GetProperty("assetId").GetGuid(), item.GetProperty("kind").GetString()!))
            .ToArray();
        var fonts = root.GetProperty("fonts").EnumerateArray()
            .Select(item => new AnimationFontFile(item.GetProperty("file").GetString()!, item.GetProperty("sha256").GetString()!))
            .ToArray();
        // tracks: snapshot of the track catalog (audio.music, document v2); optional so older contexts still load.
        var tracks = root.TryGetProperty("tracks", out var trackList)
            ? trackList.EnumerateArray()
                .Select(item => new AnimationMusicTrack(
                    item.GetProperty("trackId").GetString()!,
                    item.GetProperty("available").GetBoolean(),
                    item.GetProperty("durationSeconds").ValueKind == JsonValueKind.Null ? null : item.GetProperty("durationSeconds").GetDouble()))
                .ToArray()
            : [];
        return new(manifest, transcripts, narrations, assets, fonts, Tracks: tracks);
    }

    /// <summary>Reads a snapshot fixture: the TranscriptSnapshot fields plus transcriptRevisionId.</summary>
    public static AnimationTranscriptRevision LoadTranscript(string path)
    {
        using var document = JsonDocument.Parse(File.ReadAllBytes(path));
        var root = document.RootElement;
        var words = root.GetProperty("words").EnumerateArray()
            .Select(word => new TranscriptWordSnapshot(
                word.GetProperty("index").GetInt32(),
                word.GetProperty("startSeconds").GetDouble(),
                word.GetProperty("endSeconds").GetDouble(),
                word.GetProperty("text").GetString()!,
                word.GetProperty("probability").GetDouble()))
            .ToArray();
        var reason = root.GetProperty("incompatibilityReason");
        var snapshot = new TranscriptSnapshot(
            root.GetProperty("schemaVersion").GetInt32(),
            root.GetProperty("language").GetString(),
            root.GetProperty("durationSeconds").GetDouble(),
            [],
            words,
            root.GetProperty("contentHash").GetString()!,
            root.GetProperty("isWordAnalysisCompatible").GetBoolean(),
            reason.ValueKind == JsonValueKind.Null ? null : reason.GetString());
        return new(root.GetProperty("transcriptRevisionId").GetGuid(), snapshot);
    }

    /// <summary>The document as UTF-8 text, as the harness requires (raw-text fixtures depend on it).</summary>
    public static string ReadText(string path) => Encoding.UTF8.GetString(File.ReadAllBytes(path));

    /// <summary>
    /// JSON value equality. Numbers compare as doubles (230.0 equals 230). With
    /// <paramref name="ordered"/>, object properties must also appear in the same order.
    /// </summary>
    public static bool JsonEquals(JsonElement left, JsonElement right, bool ordered, out string difference, string path = "")
    {
        difference = "";
        if (left.ValueKind != right.ValueKind &&
            !(left.ValueKind is JsonValueKind.True or JsonValueKind.False && right.ValueKind is JsonValueKind.True or JsonValueKind.False))
        {
            difference = $"{path}: {left.ValueKind} != {right.ValueKind}";
            return false;
        }

        switch (left.ValueKind)
        {
            case JsonValueKind.Object:
                var leftProperties = left.EnumerateObject().ToArray();
                var rightProperties = right.EnumerateObject().ToArray();
                var leftNames = leftProperties.Select(property => property.Name).ToArray();
                var rightNames = rightProperties.Select(property => property.Name).ToArray();
                if (ordered ? !leftNames.SequenceEqual(rightNames) : !leftNames.Order().SequenceEqual(rightNames.Order()))
                {
                    difference = $"{path}: keys [{string.Join(",", leftNames)}] != [{string.Join(",", rightNames)}]";
                    return false;
                }

                foreach (var property in leftProperties)
                {
                    if (!JsonEquals(property.Value, right.GetProperty(property.Name), ordered, out difference, path + "/" + property.Name))
                    {
                        return false;
                    }
                }

                return true;
            case JsonValueKind.Array:
                var leftItems = left.EnumerateArray().ToArray();
                var rightItems = right.EnumerateArray().ToArray();
                if (leftItems.Length != rightItems.Length)
                {
                    difference = $"{path}: length {leftItems.Length} != {rightItems.Length}";
                    return false;
                }

                for (var i = 0; i < leftItems.Length; i++)
                {
                    if (!JsonEquals(leftItems[i], rightItems[i], ordered, out difference, path + "/" + i))
                    {
                        return false;
                    }
                }

                return true;
            case JsonValueKind.Number:
                if (left.GetDouble() == right.GetDouble())
                {
                    return true;
                }

                difference = $"{path}: {left.GetRawText()} != {right.GetRawText()}";
                return false;
            case JsonValueKind.String:
                if (left.GetString() == right.GetString())
                {
                    return true;
                }

                difference = $"{path}: \"{left.GetString()}\" != \"{right.GetString()}\"";
                return false;
            case JsonValueKind.True:
            case JsonValueKind.False:
                if (left.ValueKind == right.ValueKind)
                {
                    return true;
                }

                difference = $"{path}: {left.ValueKind} != {right.ValueKind}";
                return false;
            default:
                return true;
        }
    }
}
