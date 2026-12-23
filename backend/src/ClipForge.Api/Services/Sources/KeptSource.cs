using System.Globalization;
using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Sources;

/// <summary>
/// <c>clipforge.source-pieces</c> v1 (docs/index.html#fonte-trechos): the stretches of an original kept in a smaller file, on
/// the clock of the original. The packets are copied with their own timestamps and nothing is moved, so every document, second
/// and frame of the project stays valid. <see cref="Source"/> is the identity of the original, which outlives its file.
/// </summary>
/// <param name="File">Relative to the folder of the project.</param>
/// <param name="Ranges">What can still be read. Outside of them the file has nothing, and reading there is an error.</param>
public sealed record KeptSource([property: JsonRequired] string Contract, [property: JsonRequired] int Version,
    [property: JsonRequired] SequenceSource Source, [property: JsonRequired] long SourceBytes, [property: JsonRequired] string File,
    [property: JsonRequired] long FileBytes, [property: JsonRequired] string FileSha256,
    [property: JsonRequired] IReadOnlyList<SourceRange> Ranges, [property: JsonRequired] decimal MarginSeconds)
{
    public const string ContractName = "clipforge.source-pieces";
    public const int CurrentVersion = 1;
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web) { UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow };

    /// <summary>Null while the project still reads its original.</summary>
    public static KeptSource? Of(Project project) => project.KeptSourceJson is null ? null : Read(project.KeptSourceJson);

    internal static KeptSource Read(string json)
    {
        try
        {
            if (JsonSerializer.Deserialize<KeptSource>(json, Json) is { Contract: ContractName, Version: CurrentVersion, Ranges.Count: > 0 } kept) return kept;
        }
        catch (JsonException) { }
        throw new SequenceMediaException("O registro dos trechos guardados deste projeto está ilegível.");
    }

    internal string Write() => JsonSerializer.Serialize(this, Json);

    internal void Require(decimal start, decimal end) => Require(Ranges, start, end);

    /// <summary>Between two kept stretches FFmpeg would hold a frame or jump ahead without any error.</summary>
    internal static void Require(IReadOnlyList<SourceRange>? kept, decimal start, decimal end)
    {
        if (kept is null || SourceRanges.Covers(kept, start, end)) return;
        throw new SequenceMediaException($"O intervalo de {Clock(start)} a {Clock(end)} do original não foi guardado antes de a fonte ser liberada. " +
            $"Guardados: {string.Join("; ", kept.Select(range => $"{Clock(range.StartSeconds)} a {Clock(range.EndSeconds)}"))}.");
    }

    internal static string Clock(decimal seconds) => TimeSpan.FromSeconds((double)seconds).ToString(@"h\:mm\:ss\.f", CultureInfo.InvariantCulture);
}
