using System.Globalization;
using System.Text.Json.Serialization;
using ClipForge.Core.Animation;

namespace ClipForge.Core.Editing;

/// <summary>
/// The music under a sequence (docs/index.html#musica-sequencia): one authorized track on frames <c>[StartFrame, EndFrame)</c> of the
/// output. The document keeps the decisions; where the music goes down is worked out from the words each time, so it is never stale.
/// </summary>
/// <param name="AssetId">The record of the catalog, whose ID already fixes the bytes, the license and the authorization.</param>
/// <param name="FromSeconds">The point of the track that plays at <paramref name="StartFrame"/>.</param>
/// <param name="GainDb">Change to the volume the file has.</param>
/// <param name="DuckDb">How many dB the music goes down while there is speech; null leaves it at one volume.</param>
/// <param name="Loop">Goes back to <paramref name="FromSeconds"/> when the track ends. Only when the request says so.</param>
public sealed record MusicBed(string AssetId, long StartFrame, long EndFrame, decimal FromSeconds, double GainDb,
    long FadeInFrames, long FadeOutFrames,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] double? DuckDb = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)] bool Loop = false)
{
    [JsonIgnore] public long FromSample => (long)decimal.Round(FromSeconds * SequenceProjection.AudioRate.Numerator);
}

/// <summary>Places the music, or replaces the one there is, whole. The stretch and the volume are required: nobody chooses them in silence.</summary>
public sealed record PutMusic([property: JsonRequired] string AssetId, [property: JsonRequired] long StartFrame,
    [property: JsonRequired] long EndFrame, [property: JsonRequired] double GainDb, decimal FromSeconds = 0,
    long FadeInFrames = 0, long FadeOutFrames = 0,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] double? DuckDb = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)] bool Loop = false) : AssemblyOperation;

public sealed record DeleteMusic : AssemblyOperation;

public static class SequenceMusic
{
    /// <summary>The music is a track of its own kind: it has no segment and no source of the project, so nothing takes it for the voice.</summary>
    public const string TrackId = "music:bed";
    public const string TrackKind = "music";
    public const double MinGainDb = -60, MaxGainDb = 12;
    public const double MinDuckDb = 1, MaxDuckDb = 40;
    private const long SampleRate = 48_000, SamplesPerFrame = 1600;
    // Where a track is joined to its own start the wave jumps, and a jump is a click. 5 ms on each side is not heard as a pause.
    private const long SeamSamples = 240;

    internal static SequenceTrack Track(MusicBed music) => new(TrackId, TrackKind, "frame",
        [new(TrackId, Guid.Empty, music.StartFrame, music.EndFrame, null, null, AssetId: music.AssetId)]);

    /// <summary>
    /// Where there is speech under the music, in seconds of the sequence. It comes only from the words of the transcript revision each
    /// segment has pinned, so moving, splitting or trimming a segment takes its speech along, and noise in the street never counts.
    /// </summary>
    public static IReadOnlyList<AnimationSpeechRegion> Speech(SequenceAssembly assembly, IReadOnlyDictionary<Guid, AssemblyTranscript> transcripts)
    {
        if (assembly.Music is not { DuckDb: not null } music) return [];
        var words = new List<AnimationCompositionWord>();
        foreach (var entry in Audible(assembly.Tracks, assembly.Segments, music))
        {
            var (from, to) = (entry.Input.StartSeconds, entry.Input.EndSeconds);
            foreach (var word in transcripts[entry.Input.Transcript!.RevisionId].Words)
            {
                if (word.EndSeconds <= from || word.StartSeconds >= to || word.EndSeconds <= word.StartSeconds) continue;
                var start = entry.StartFrame + SequenceProjection.AssemblyUnits(SequenceProjection.FrameRate, Math.Max(word.StartSeconds, from) - from, floor: true);
                var end = entry.StartFrame + SequenceProjection.AssemblyUnits(SequenceProjection.FrameRate, Math.Min(word.EndSeconds, to) - from);
                words.Add(new(word.Index, word.Text, checked((int)start), checked((int)end)));
            }
        }
        return AnimationDucking.SpeechRegions(words);
    }

    /// <summary>The volume of the music, one factor per sample from <paramref name="firstSample"/> of the sequence on.</summary>
    /// <remarks>Each factor depends only on its own sample, so a window has the same curve as the whole video.</remarks>
    /// <param name="trackSamples">Length of the file at 48 kHz, which says where a repeated track is joined.</param>
    public static void Gain(MusicBed music, long trackSamples, IReadOnlyList<AnimationSpeechRegion> speech, long firstSample, Span<float> gains)
    {
        var volume = Math.Pow(10, music.GainDb / 20);
        var depth = 1 - Math.Pow(10, -(music.DuckDb ?? 0) / 20);
        var length = (music.EndFrame - music.StartFrame) * SamplesPerFrame;
        var period = music.Loop ? trackSamples - music.FromSample : long.MaxValue;
        // A frame at a time: only the regions that reach it are looked at, so the cost does not grow with the length of the video.
        var next = 0;
        for (var done = 0; done < gains.Length;)
        {
            var count = Math.Min((int)SamplesPerFrame, gains.Length - done);
            var from = (double)(firstSample + done) / SampleRate;
            var to = (double)(firstSample + done + count) / SampleRate;
            while (next < speech.Count && speech[next].EndSeconds + AnimationDucking.ReleaseSeconds < from) next++;
            var last = next;
            while (last < speech.Count && speech[last].StartSeconds - AnimationDucking.AttackSeconds < to) last++;
            var near = depth == 0 || next == last ? [] : speech.Skip(next).Take(last - next).ToArray();
            for (var i = 0; i < count; i++)
            {
                var sample = firstSample + done + i;
                var place = sample - music.StartFrame * SamplesPerFrame;
                if (place < 0 || place >= length) { gains[done + i] = 0; continue; }
                var gain = volume * Ramp(place, music.FadeInFrames * SamplesPerFrame) * Ramp(length - place, music.FadeOutFrames * SamplesPerFrame);
                if (length > period)
                {
                    var turn = place / period;
                    if (turn > 0) gain *= Ramp(place - turn * period, SeamSamples);
                    if ((turn + 1) * period < length) gain *= Ramp((turn + 1) * period - place, SeamSamples);
                }
                // The shape is the one of the narration in an animation, stretched to the depth that was asked.
                if (near.Length != 0)
                    gain *= 1 - depth * (1 - AnimationDucking.GainAt((double)sample / SampleRate, near)) / (1 - AnimationDucking.DuckGain);
                gains[done + i] = (float)gain;
            }
            done += count;
        }

        static double Ramp(long position, long over) => position >= over ? 1 : (double)position / over;
    }

    internal static IEnumerable<AssemblySegment> Audible(IReadOnlyList<AssemblyTrack> tracks, IReadOnlyList<AssemblySegment> segments, MusicBed music)
    {
        var muted = tracks.Where(track => track.Mix?.Muted == true).Select(track => track.Id).ToHashSet(StringComparer.Ordinal);
        return segments.Where(entry => entry.Audio is { } route && !muted.Contains(route.TrackId) &&
            entry.StartFrame < music.EndFrame && entry.EndFrame > music.StartFrame);
    }

    internal static MusicBed Place(PutMusic put, SequenceMusicAsset? asset, long duration)
    {
        if (asset is null || asset.Id != put.AssetId)
            throw Invalid("A música precisa ser um arquivo autorizado do acervo deste projeto, conferido antes de entrar na sequência.");
        SequenceFinishing.Range(put.GainDb, MinGainDb, MaxGainDb, "Volume da música em dB (gainDb)");
        if (put.DuckDb is { } duck)
            SequenceFinishing.Range(duck, MinDuckDb, MaxDuckDb, "Redução sob a fala em dB (duckDb), sem sinal; deixe de fora para não reduzir");
        if (put.FromSeconds < 0 || put.FromSeconds >= (decimal)asset.Media.Seconds)
            throw Invalid($"O ponto de entrada (fromSeconds) precisa estar dentro da música, que tem {Time(asset.Media.Samples)}.");
        var music = new MusicBed(put.AssetId, put.StartFrame, put.EndFrame, put.FromSeconds, put.GainDb, put.FadeInFrames, put.FadeOutFrames,
            put.DuckDb, put.Loop);
        RequirePlace(music, duration);
        var needed = (music.EndFrame - music.StartFrame) * SamplesPerFrame;
        var available = asset.Media.Samples - music.FromSample;
        if (music.Loop && available < SampleRate)
            throw Invalid("Para repetir, a música precisa ter pelo menos 1 segundo depois do ponto de entrada.");
        if (!music.Loop && available < needed)
            throw Invalid($"A música é mais curta que o trecho: depois do ponto de entrada ela tem {Time(available)}, o trecho pede {Time(needed)} e " +
                $"faltam {Time(needed - available)}. Encurte o trecho, adiante o ponto de entrada ou peça para repetir (loop: true).");
        return music;
    }

    internal static void RequirePlace(MusicBed music, long duration)
    {
        if (music.StartFrame < 0 || music.EndFrame <= music.StartFrame || music.EndFrame > duration || music.EndFrame > int.MaxValue)
            throw Invalid($"A música vai do quadro {music.StartFrame} ao {music.EndFrame} e precisa caber na sequência, que tem {duration} quadros. " +
                "Ajuste ou retire a música antes, no mesmo lote.");
        if (music.FadeInFrames < 0 || music.FadeOutFrames < 0 || music.FadeInFrames > music.EndFrame - music.StartFrame - music.FadeOutFrames)
            throw Invalid("A entrada e a saída suaves da música precisam caber juntas no trecho dela.");
    }

    private static string Time(long samples)
    {
        // Rounded up: what is missing is never told as less than it is.
        var tenths = (samples * 10 + SampleRate - 1) / SampleRate;
        var seconds = $"{tenths % 600 / 10},{tenths % 10} s";
        return tenths < 600 ? seconds : string.Create(CultureInfo.InvariantCulture, $"{tenths / 600} min {seconds}");
    }

    internal static ArgumentException Invalid(string message) => new(message);
}

/// <summary>The music while a batch of operations runs. What depends on the final cut is checked at the end of the batch, so the order
/// of the operations inside it does not matter.</summary>
internal sealed class SequenceMusicEdit(MusicBed? music, long duration)
{
    // Music that goes to the end of the video keeps going to the end when a cut makes the video shorter.
    private bool reachesEnd = music?.EndFrame == duration;
    private int? placedAt;

    internal void Change(int index, AssemblyOperation operation, SequenceMusicAsset? asset, long current)
    {
        if (operation is PutMusic put)
        {
            music = SequenceMusic.Place(put, asset, current);
            (reachesEnd, placedAt) = (music.EndFrame == current, index);
        }
        else if (music is null) throw SequenceMusic.Invalid("A sequência não tem música para retirar.");
        else music = null;
    }

    internal MusicBed? Settle(IReadOnlyList<AssemblyTrack> tracks, IReadOnlyList<AssemblySegment> segments, long final, int lastOperation)
    {
        if (music is null) return null;
        try
        {
            var settled = reachesEnd && music.EndFrame > final ? music with { EndFrame = final } : music;
            SequenceMusic.RequirePlace(settled, final);
            if (settled.DuckDb is not null && SequenceMusic.Audible(tracks, segments, settled).FirstOrDefault(entry => entry.Input.Transcript is null) is { } mute)
                throw SequenceMusic.Invalid($"A redução automática da música segue as palavras da transcrição, e o trecho «{mute.Input.Label}», no quadro " +
                    $"{mute.StartFrame}, não tem transcrição vinculada. Crie a legenda por palavras ou corte pelas palavras nesse trecho, ou deixe duckDb " +
                    "de fora: o volume escolhido em gainDb continua valendo.");
            return settled;
        }
        catch (ArgumentException error) { throw new AssemblyOperationException(placedAt ?? lastOperation, error.Message); }
    }
}
