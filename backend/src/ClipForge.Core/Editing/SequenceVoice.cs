using System.Collections.ObjectModel;
using System.Text.Json.Serialization;

namespace ClipForge.Core.Editing;

/// <summary>
/// The treatment of a voice recorded in the street (docs/index.html#producao). Each part has its own strength, from
/// <see cref="SequenceVoice.MinStrength"/> to <see cref="SequenceVoice.MaxStrength"/>; a part that is not there is off. The document
/// keeps only this intention: the original is never changed, and the filters come from <see cref="SequenceVoice.Resolve"/>.
/// </summary>
/// <param name="LowCut">Takes out what is below the voice: wind, traffic, handling.</param>
/// <param name="Noise">Takes out the steady noise behind the voice.</param>
/// <param name="Body">Gives warmth back to a thin voice.</param>
/// <param name="Clarity">Less box and more presence, so the words come forward.</param>
/// <param name="DeEss">Holds the «s».</param>
/// <param name="Compress">Brings the quiet words closer to the loud ones.</param>
/// <param name="Clean">The voice cleaner, a program that separates the voice from the rest (docs/index.html#tratamento-voz-limpador).
/// It does the same work as <paramref name="Noise"/>, so the two are never on together.</param>
public sealed record VoiceFinish(
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? LowCut = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? Noise = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? Body = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? Clarity = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? DeEss = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? Compress = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? Clean = null)
{
    /// <summary>False for a treatment without any part, which in a segment means «not even the one of the track».</summary>
    [JsonIgnore] public bool IsOn => LowCut is not null || Noise is not null || Body is not null || Clarity is not null ||
        DeEss is not null || Compress is not null || Clean is not null;
}

/// <summary>What each strength means, in the units of the filters. Null is a filter that does not enter the graph.</summary>
/// <param name="CleanDb">The most that the voice cleaner may take out; <see cref="SequenceVoice.CleanWithoutLimitDb"/> is no limit.</param>
public sealed record VoiceTreatment(double? LowCutHz, double? NoiseReductionDb, double? BodyDb, VoiceClarity? Clarity,
    double? DeEss, double? CompressRatio, double? CleanDb = null);
/// <summary>The three bands that move together: box (a cut), presence and air (boosts).</summary>
public sealed record VoiceClarity(double BoxDb, double PresenceDb, double AirDb);

public static class SequenceVoice
{
    public const int MinStrength = 1;
    public const int MaxStrength = 100;
    /// <summary>The level the filters are tuned for. The voice is brought to it before them and goes back to its own after.</summary>
    public const double WorkingLufs = -20;
    /// <summary>What the cleaner itself calls «no limit».</summary>
    public const int CleanWithoutLimitDb = 100;

    // At 50 the tone and the compression are those of the vertical ad, a studio voice; the street needs room above them.
    private const double LowCutFromHz = 60, LowCutToHz = 150;
    private const double MaxNoiseReductionDb = 18;
    private const double MaxBodyDb = 4;
    private const double MaxBoxDb = -4, MaxPresenceDb = 5, MaxAirDb = 3;
    // Below .28 the filter takes nothing from an «s», and above .6 it starts to dull the vowels. Between them each step takes about
    // the same: 4 dB at 50, 9 dB at 100.
    private const double DeEssFrom = .28, DeEssTo = .58;
    private const double MaxCompressRatio = 5;
    // The same interval between any two steps. The middle is 12 dB, which leaves some of the place in the recording, and the end has
    // no limit: the two versions the user listened to on 24/12/2026. Above 36 dB what is left is no longer heard.
    private const double CleanFromDb = 4, CleanToDb = 36;

    /// <summary>Starting points by kind of place, to be adjusted by ear. None is applied unless the request sends its values. The
    /// compression is low on purpose: bringing the quiet words up brings the street up with them.</summary>
    public static IReadOnlyDictionary<string, VoiceFinish> Presets { get; } =
        new ReadOnlyDictionary<string, VoiceFinish>(new Dictionary<string, VoiceFinish>
        {
            ["street"] = new(LowCut: 40, Noise: 60, Clarity: 35, DeEss: 40, Compress: 25),
            ["wind"] = new(LowCut: 90, Noise: 40, Body: 30, Clarity: 30, DeEss: 35, Compress: 25),
            ["crowd"] = new(LowCut: 50, Noise: 45, Clarity: 50, DeEss: 45, Compress: 15)
        });

    /// <summary>The treatment that is heard in a segment: its own when there is one, otherwise the one of its track. Null is none.</summary>
    public static VoiceFinish? Of(AudioFinish? segment, TrackMix? track) =>
        (segment?.Voice ?? track?.Voice) is { IsOn: true } voice ? voice : null;

    public static void Validate(VoiceFinish? voice)
    {
        if (voice is null) return;
        Strength(voice.LowCut, "Corte de graves (lowCut)");
        Strength(voice.Noise, "Redução de ruído (noise)");
        Strength(voice.Body, "Corpo da voz (body)");
        Strength(voice.Clarity, "Clareza da voz (clarity)");
        Strength(voice.DeEss, "Controle do «s» (deEss)");
        Strength(voice.Compress, "Compressão (compress)");
        Strength(voice.Clean, "Limpador de voz (clean)");
        if (voice is { Noise: not null, Clean: not null })
            throw new ArgumentException("Escolha um jeito só de baixar o barulho de fundo: a redução simples (noise) ou o limpador de voz (clean). " +
                "Os dois juntos estragam a voz.");
    }

    public static VoiceTreatment Resolve(VoiceFinish voice)
    {
        Validate(voice);
        return new(
            // Geometric, so that every step of the strength is the same musical interval.
            voice.LowCut is int cut ? LowCutFromHz * Math.Pow(LowCutToHz / LowCutFromHz, Share(cut)) : null,
            voice.Noise is int noise ? MaxNoiseReductionDb * Share(noise) : null,
            voice.Body is int body ? MaxBodyDb * Share(body) : null,
            voice.Clarity is int clarity ? new(MaxBoxDb * Share(clarity), MaxPresenceDb * Share(clarity), MaxAirDb * Share(clarity)) : null,
            voice.DeEss is int hiss ? DeEssFrom + (DeEssTo - DeEssFrom) * Share(hiss) : null,
            voice.Compress is int compress ? 1 + (MaxCompressRatio - 1) * Share(compress) : null,
            voice.Clean switch
            {
                null => null,
                MaxStrength => CleanWithoutLimitDb,
                int clean => CleanFromDb * Math.Pow(CleanToDb / CleanFromDb, Share(clean))
            });
    }

    private static double Share(int strength) => (double)strength / MaxStrength;

    private static void Strength(int? value, string name)
    {
        if (value is < MinStrength or > MaxStrength)
            throw new ArgumentException($"{name}: use um valor inteiro de {MinStrength} a {MaxStrength}, ou deixe o campo de fora para desligar.");
    }
}
