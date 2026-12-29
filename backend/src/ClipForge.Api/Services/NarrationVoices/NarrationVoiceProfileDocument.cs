using System.Text.Json.Serialization;

namespace ClipForge.Api.Services.NarrationVoices;

/// <summary>Immutable synthesis identity of a profile. Its JSON is part of every segment's input hash.</summary>
/// <param name="Seed">GPU engines only: base generation seed, recorded at profile creation (default 1). Revision N renders new
/// paragraphs with <c>Seed + N - 1</c>, so a forced regeneration is a new, reproducible take.</param>
/// <param name="Style">GPU built-in and designed voices only (not clones): delivery instruction applied to every paragraph.</param>
/// <remarks>Seed and Style are omitted from the JSON when null, so Kokoro profiles and their segment hashes keep the
/// exact bytes they had before these fields existed and stay reusable.</remarks>
public sealed record NarrationVoiceProfileDocument(
    string ModelId, string ModelVersion, string ModelSha256, string VoicesSha256, string Voice, decimal Speed, string Language,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? Seed = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Style = null);
