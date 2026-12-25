using System.Runtime.InteropServices;
using ClipForge.Api.Data;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

/// <summary>The file of the music, checked and held open while a render reads it, and the words its volume follows.</summary>
internal sealed class SequenceMusicInput(SequenceMusicMedia media, FileStream file, IReadOnlyDictionary<Guid, AssemblyTranscript> transcripts)
    : IAsyncDisposable
{
    internal SequenceMusicMedia Media => media;
    internal string Path => file.Name;
    internal IReadOnlyDictionary<Guid, AssemblyTranscript> Transcripts => transcripts;

    internal async Task RecheckAsync(CancellationToken ct)
    {
        file.Position = 0;
        if (await SequenceReviewService.HashAsync(file, ct) != media.Sha256)
            throw new SequenceMediaException("A música foi alterada durante a leitura.");
    }

    public ValueTask DisposeAsync() => file.DisposeAsync();
}

/// <summary>
/// The music in the sound of a sequence (docs/index.html#musica-sequencia). It is one more branch of the sum, after the treatment of
/// the voice and with its own volume already in it, so nothing of the voice changes. Every mode compiles this same branch.
/// </summary>
internal sealed partial record SequenceRenderPlan
{
    private const string MusicGainFile = "music.f32";
    internal SequenceMusicInput? Music { get; init; }

    /// <summary>
    /// The music to hear with this request, or null. The reviews that look for problems in the voice (perception, noise reduction and
    /// comparison of the treatment) go without it, because it would cover the silences and the noise they look for.
    /// </summary>
    internal static MusicBed? HeardMusic(SequenceDocument document, SequenceReviewSpec spec) =>
        spec.Mode is "audio" or "segment" or "qc" or "export" or SequenceReviewRequest.PauseMode &&
        spec.TrackId is null or SequenceMusic.TrackId ? document.Assembly?.Music : null;

    /// <summary>
    /// The sound of an MP4. The noise substitution of FFmpeg's AAC can put a click of about 1 ms over a mix with music, 2 dB above
    /// the limit of the peak, so it is off there. Without music the arguments are the ones there were.
    /// </summary>
    internal static string[] SoundCodec(bool music) => ["-c:a", "aac", "-b:a", "192k", .. music ? new[] { "-aac_pns", "0" } : []];

    private static (long From, long To) MusicWindow(MusicBed music, SequenceReviewSpec spec) =>
        (Math.Max(music.StartFrame, spec.StartFrame) * SamplesPerFrame, Math.Min(music.EndFrame, spec.EndFrame) * SamplesPerFrame);

    /// <summary>The branch of the music in the window, or null when there is none to hear in it.</summary>
    /// <remarks>The file is always read from its first sample. A seek lands on a different sample in each format, and a preview
    /// would then not be a piece of the export.</remarks>
    private string? MusicBranch(SequenceReviewSpec spec, List<string> args, ref int nextInput)
    {
        if (HeardMusic(Document, spec) is not { } music) return null;
        var (from, to) = MusicWindow(music, spec);
        if (from >= to) return null;
        var (media, path) = Music is { } input ? (input.Media, input.Path)
            : throw new InvalidOperationException("A música da sequência não foi preparada antes do render.");
        args.AddRange(["-threads", "1", .. SequenceMusicAssets.InputArguments(media.Extension, path)]);
        args.AddRange(["-protocol_whitelist", "file", "-f", "f32le", "-ar", $"{SampleRate}", "-ch_layout", "mono", "-i", MusicGainFile]);
        var (track, gain) = (nextInput++, nextInput++);
        var start = music.StartFrame * SamplesPerFrame;
        var left = media.Samples - music.FromSample;
        var loop = music.EndFrame * SamplesPerFrame - start > left ? $"aloop=loop=-1:size={left}," : "";
        // The one channel of the volume goes to both sides as it is: the usual conversion to stereo takes 3 dB from it.
        return $"[{gain}:a:0]pan=stereo|c0=c0|c1=c0,aformat=sample_fmts=fltp,asetpts=N/SR/TB[musicgain];\n" +
            $"[{track}:a:0]{SequenceMusicAssets.Sound},atrim=start_sample={music.FromSample}:end_sample={media.Samples},asetpts=N/SR/TB,{loop}" +
            $"atrim=start_sample={from - start}:end_sample={to - start},asetpts=N/SR/TB[musictrack];\n" +
            $"[musictrack][musicgain]amultiply,adelay={from - spec.StartFrame * SamplesPerFrame}S:all=1[music]";
    }

    /// <summary>Writes the volume of the music in the window, one factor per sample, where <see cref="MusicBranch"/> reads it.</summary>
    internal async Task WriteMusicAsync(SequenceReviewSpec spec, string folder, CancellationToken ct)
    {
        if (HeardMusic(Document, spec) is not { } music || Music is null) return;
        var (from, to) = MusicWindow(music, spec);
        if (from >= to) return;
        var speech = SequenceMusic.Speech(Document.Assembly!, Music.Transcripts);
        // Ten seconds at a time: the memory does not grow with the length of the video.
        var gains = new float[10 * SampleRate];
        await using var file = File.Create(Path.Combine(folder, MusicGainFile));
        for (var sample = from; sample < to; sample += gains.Length)
        {
            var count = (int)Math.Min(gains.Length, to - sample);
            SequenceMusic.Gain(music, Music.Media.Samples, speech, sample, gains.AsSpan(0, count));
            await file.WriteAsync(MemoryMarshal.AsBytes(gains.AsSpan(0, count)).ToArray(), ct);
        }
    }
}

public sealed partial class SequenceReviewRenderer
{
    internal const string MusicRecipe = "/music-v1";
}

public sealed partial class SequenceReviewService
{
    /// <summary>The music a request will hear, with its file checked, or null when the request has none.</summary>
    private async Task<SequenceMusicInput?> OpenMusicAsync(AppDbContext db, Guid projectId, SequenceDocument document, SequenceReviewSpec spec,
        CancellationToken ct)
    {
        if (SequenceRenderPlan.HeardMusic(document, spec) is not { } music) return null;
        if (musicAssets is null) throw new SequenceMediaException("O acervo de música não está disponível nesta API.");
        SequenceMusicAsset asset;
        try { asset = await musicAssets.GetAsync(projectId, music.AssetId, ct); }
        catch (KeyNotFoundException)
        {
            throw new SequenceMediaException("O registro da música desta versão não está no acervo do projeto. Importe o arquivo de novo e troque a música.");
        }
        var transcripts = new Dictionary<Guid, AssemblyTranscript>();
        if (music.DuckDb is not null)
            foreach (var pin in document.Segments.Select(segment => segment.Transcript).OfType<SequenceTranscript>().DistinctBy(pin => pin.RevisionId))
                transcripts.Add(pin.RevisionId, await sequences.LoadPinnedWordsAsync(db, document.Source, pin, ct));
        return new(asset.Media, await musicAssets.OpenVerifiedAsync(asset.Media, ct), transcripts);
    }
}
