namespace ClipForge.Api.Services.Narration;

/// <summary>
/// Engine-independent narration rules: profile languages, the script language they can narrate, and the options each
/// engine accepts. Engines (F4 of docs/motor-animacao.md): Kokoro (CPU, English, the original engine), Qwen3-TTS 1.7B
/// (GPU: Ryan/Aiden in English, designed and cloned pt-BR voices) and VoxCPM2 (GPU: cloned and designed pt-BR voices).
/// After the F0 blind listening test (11/12/2026) the user chose the defaults <c>voxcpm2:clone-user</c> for pt-BR and
/// Kokoro <c>am_michael</c> for English; they live in Narration:DefaultVoices and any installed voice can be requested.
/// </summary>
internal static class NarrationEngines
{
    public const string DefaultLanguage = "en-us";
    public const string KokoroModelId = "kokoro-fp32";
    /// <summary>GPU model IDs. Both VoxCPM2 IDs use the same weights; the ID selects how the voice is made.</summary>
    public const string VoxCpmCloneModelId = "voxcpm2-clone";
    public const string VoxCpmDesignModelId = "voxcpm2-design";
    public const string VoxCpmCloneUser = "voxcpm2:clone-user";
    public const string VoxCpmDesignedPtBr = "voxcpm2:designed-ptbr";
    public const string QwenCustomVoiceModelId = "qwen3-tts-1.7b-customvoice";
    public const string QwenVoiceDesignModelId = "qwen3-tts-1.7b-voicedesign";
    public const string QwenBaseModelId = "qwen3-tts-1.7b-base";
    public const string QwenRyan = "qwen:ryan";
    public const string QwenAiden = "qwen:aiden";
    public const string QwenDesignedPtBr = "qwen:designed-ptbr";
    public const string QwenCloneUser = "qwen:clone-user";
    private static readonly string[] GpuModelPrefixes = ["voxcpm2-", "qwen3-tts-"];
    public const int DefaultGpuSeed = 1;
    public const int MaxStyleLength = 300;

    public static readonly IReadOnlyList<string> KokoroLanguages = ["en-us", "en-gb"];
    public static readonly IReadOnlyList<string> EnglishLanguages = ["en-us", "en-gb"];
    public static readonly IReadOnlyList<string> PortugueseLanguages = ["pt-br"];

    /// <summary>Lower-case profile language, or null when unsupported. Case is not significant ("pt-BR" is "pt-br").</summary>
    public static string? NormalizeLanguage(string? value) =>
        value?.ToLowerInvariant() is { } lower && lower is "en-us" or "en-gb" or "pt-br" ? lower : null;

    /// <summary>GPU engines take a seed and get master finishing; Kokoro takes neither.</summary>
    public static bool IsGpu(string modelId) => GpuModelPrefixes.Any(prefix => modelId.StartsWith(prefix, StringComparison.Ordinal));

    /// <summary>
    /// Built-in and designed voices accept a style instruction (Qwen <c>instruct</c>, or an extension of the design
    /// description). Clones follow only their reference clip and transcript: neither engine's cloning mode has an
    /// instruction input.
    /// </summary>
    public static bool SupportsStyle(string modelId) =>
        GpuModelSpec.Pinned.FirstOrDefault(spec => spec.Id == modelId)?.SupportsStyle == true;

    /// <summary>
    /// Whether a profile language can narrate a script declared in <paramref name="scriptLanguage"/>: an English profile
    /// narrates <c>en</c> scripts and a pt-br profile narrates <c>pt-BR</c> scripts (<c>clipforge.script-import</c> v2).
    /// A voice never narrates text written in the other language.
    /// </summary>
    public static bool MatchesScript(string profileLanguage, string scriptLanguage) =>
        (profileLanguage, scriptLanguage.ToLowerInvariant()) switch
        {
            ("en-us" or "en-gb", "en" or "en-us" or "en-gb") => true,
            ("pt-br", "pt" or "pt-br") => true,
            _ => false,
        };

    /// <summary>Generation seed of the paragraphs a revision renders: a forced regeneration is a new reproducible take.</summary>
    public static int? TakeSeed(NarrationVoiceProfileDocument profile, int revisionNumber) =>
        profile.Seed is { } seed ? (int)((seed + (long)revisionNumber - 1) % int.MaxValue) : null;
}
