using ClipForge.Api.Services.Audio;

namespace ClipForge.Api.Tests;

/// <summary>
/// The sound is a part of its own (docs/index.html#audio): every type that crosses its border is written here, both ways, as
/// <see cref="ModuleBoundary"/> reads them. It knows sound and files, and nothing of the sequence or of the animation that asks for it.
/// </summary>
[Collection(ModuleBoundary.Turn)]
public sealed class AudioBoundaryTests
{
    private const string Audio = "Services/Audio/";

    /// <summary>What the rest of the API uses of the sound, by file.</summary>
    private static readonly string[] UsesOfTheAudio =
    [
        "ClipForgeServices.cs: SequenceMusicAssets VoiceCleaner",
        "Services/Animation/AnimationAudioMixer.cs: AnimationLoudnorm FfmpegLoudness WavFile",
        "Services/Editing/SequenceAssemblyContract.cs: SequenceAudioDeliveryProfile SequenceMusicAssets",
        "Services/Editing/SequenceAudioLevel.cs: FfmpegLoudness SequenceAudioDeliveryProfile SequenceAudioLevelLimit SequenceAudioLevelReading SequenceAudioNormalization",
        "Services/Editing/SequenceEndpoints.cs: SequenceAudioDeliveryProfile SequenceMusicAssets VoiceCleaner",
        "Services/Editing/SequenceMusicSound.cs: SequenceMusicAssets",
        "Services/Editing/SequenceRenderSound.cs: SequenceVoiceFilters VoiceKey",
        "Services/Editing/SequenceReviewContract.cs: SequenceAudioDeliveryProfile",
        "Services/Editing/SequenceReviewRenderer.cs: VoiceCleaner",
        "Services/Editing/SequenceReviewService.cs: SequenceAudioDeliveryProfile SequenceMusicAssets VoiceCleaner VoiceKey",
        "Services/Editing/SequenceService.cs: SequenceMusicAssets",
        "Services/Editing/SequenceVoiceCleaning.cs: SequenceVoiceFilters VoiceCleaner VoiceKey VoicePcm WavFile",
        "Services/Editing/SequenceVoiceLevel.cs: FfmpegLoudness SequenceVoiceFilters SequenceVoiceNoise VoiceKey VoiceLevel",
    ];

    /// <summary>What the sound uses of the rest of the API, by file. Nothing of Edição nor of the animation may enter here.</summary>
    /// <remarks>«Creator» and «Project» are members with the name of a type: the reading is by words.</remarks>
    private static readonly string[] UsesOfTheRest =
    [
        "Services/Audio/FfmpegLoudness.cs: SequenceMediaException",
        "Services/Audio/SequenceAudioProfile.cs: SequenceMediaException",
        "Services/Audio/SequenceMusicAssets.cs: AppDbContext AppPaths Creator IExternalProcessRunner LocalVisualAssetInput NotFoundSentences ProcessFailedException ProcessResult Project SequenceMediaException VerifiedFile VisualAssetEndpoints VisualAssetValidation",
        "Services/Audio/SequenceVoiceCleaner.cs: IExternalProcessRunner ProcessFailedException ProcessResult SequenceMediaException",
    ];

    [Fact]
    public void The_sound_and_the_rest_of_the_api_only_know_what_is_listed()
    {
        var files = ModuleBoundary.ReadApi();
        var audio = files.Where(file => file.Name.StartsWith(Audio)).ToList();
        var rest = files.Where(file => !file.Name.StartsWith(Audio)).ToList();
        Assert.True(audio.Count > 5 && rest.Count > 10, "a pasta do som mudou de lugar: atualize este teste");

        var api = ModuleBoundary.ApiTypes;
        const string between = "o som e o resto da API";
        ModuleBoundary.Check(UsesOfTheAudio, ModuleBoundary.Uses(rest, ModuleBoundary.Types(audio), api), nameof(UsesOfTheAudio), between);
        ModuleBoundary.Check(UsesOfTheRest, ModuleBoundary.Uses(audio, ModuleBoundary.Types(rest), api), nameof(UsesOfTheRest), between);
    }
}
