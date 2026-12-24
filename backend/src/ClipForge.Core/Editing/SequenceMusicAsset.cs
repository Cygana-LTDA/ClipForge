using System.Text.Json.Serialization;

namespace ClipForge.Core.Editing;

/// <summary>The file of a piece of music, as it was measured when it entered the catalog.</summary>
/// <param name="Samples">Length at 48 kHz, counted by decoding the whole file: the length a container announces can be a guess.</param>
/// <param name="LoudnessLufs">Integrated loudness, so that a volume can be chosen against the voice; null for a file without sound to measure.</param>
public sealed record SequenceMusicMedia(string Sha256, string Extension, long Bytes, long Samples, double? LoudnessLufs)
{
    [JsonIgnore] public double Seconds => (double)Samples / SequenceProjection.AudioRate.Numerator;
}

/// <summary>A piece of music the user authorized for a project. The ID is the SHA-256 of its record, which holds the hash of the file.</summary>
public sealed record SequenceMusicAsset(string Id, SequenceMusicMedia Media, SequenceBrollCredit Credit);
