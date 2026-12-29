using System.Text.Json.Serialization;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Audio;

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record SequenceAudioDeliveryProfile(
    [property: JsonRequired] decimal TargetLufs,
    [property: JsonRequired] decimal ToleranceLufs,
    [property: JsonRequired] decimal MaxTruePeakDbtp)
{
    internal static SequenceAudioDeliveryProfile Default { get; } = new(-16, 1, -1.5m);

    /// <summary>Named choices offered next to the local profile. None of them is applied unless the request sends its values.</summary>
    internal static IReadOnlyList<SequenceAudioPreset> Presets { get; } = [new("clips", new(-14, 1, -1.5m))];

    /// <summary>The long video of a computer or a TV starts louder than the vertical (docs/index.html#api-nivel-audio-sequencia).</summary>
    internal static SequenceAudioDeliveryProfile Horizontal { get; } = new(-14, 1, -1.5m);

    internal static SequenceAudioDeliveryProfile For(string? format) => SequenceHorizontal.Is(format) ? Horizontal : Default;

    /// <summary>The profile of this machine for a screen. Each one has its own, so choosing the vertical never moves the horizontal.</summary>
    internal static SequenceAudioDeliveryProfile Local(IConfiguration configuration, string? format = null) =>
        configuration.GetSection(SequenceHorizontal.Is(format) ? "SequenceAudio:HorizontalDeliveryProfile" : "SequenceAudio:DeliveryProfile")
            .Get<SequenceAudioDeliveryProfile>() ?? For(format);

    internal void Validate() => SequenceFinishing.Validate(new SequenceLoudness(TargetLufs, ToleranceLufs, MaxTruePeakDbtp));
}

public sealed record SequenceAudioPreset(string Id, SequenceAudioDeliveryProfile Profile);

/// <summary>Why a normalization stopped short of its target: <c>true-peak</c> or <c>gain-range</c>.</summary>
public sealed record SequenceAudioLevelLimit(string Reason, decimal DesiredGainDb, decimal ShortfallLu);

/// <summary>The one gain that takes a finished sound to its profile.</summary>
internal static class SequenceAudioNormalization
{
    internal static decimal Gain(SequenceAudioLevelReading before, SequenceAudioDeliveryProfile profile)
    {
        if (before.IntegratedLufs is not decimal integrated || before.TruePeakDbtp is not decimal peak)
            throw new SequenceMediaException("O MP4 não contém sinal com loudness integrado mensurável para normalização.");
        // Leave room for AAC overshoot and preserve the original dynamics. A profile can
        // be infeasible with linear gain: the final reading reports each limit independently.
        var desired = profile.TargetLufs - integrated;
        var allowed = profile.MaxTruePeakDbtp - peak - .3m;
        return Math.Clamp(decimal.Floor(Math.Min(desired, allowed) * 100) / 100, -24, 24);
    }

    /// <summary>What kept the gain below the one the target asks for, or null when nothing did.</summary>
    internal static SequenceAudioLevelLimit? Limit(SequenceAudioLevelReading before, SequenceAudioDeliveryProfile profile, decimal gain)
    {
        var desired = decimal.Floor((profile.TargetLufs - before.IntegratedLufs!.Value) * 100) / 100;
        if (desired == gain) return null;
        return new(gain is -24 or 24 ? "gain-range" : "true-peak", desired, Math.Abs(desired - gain));
    }
}
