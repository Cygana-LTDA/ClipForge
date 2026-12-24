using System.Security.Cryptography;
using System.Text;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

/// <summary>What can be read around a voice, in samples of the original on its own clock: the start of the stream and its end, or
/// those of the stretch that was kept when the original was released. The start is on <see cref="SequenceVoiceFilters.Grid"/>.</summary>
internal readonly record struct CleanSource(int Stream, int Rate, long From, long To)
{
    /// <summary>
    /// The voice is cleaned in blocks of this size, always at the same places of the original. The program remembers what it heard, so
    /// cleaning each cut by itself would give the same sentence another sound when the cut moves; from the blocks, a cut that moved, a
    /// split and a preview take the same samples, and nothing is cleaned again.
    /// </summary>
    internal const int BlockSeconds = 60;
    /// <summary>Heard before each block, so that the program arrives there knowing the noise.</summary>
    internal const int ContextSeconds = 15;
    /// <summary>What is left of the difference between two blocks goes away in this crossfade, at the start of the second.</summary>
    internal const int Fade = SequenceRenderPlan.SampleRate / 10;
    internal const long BlockLength = BlockSeconds * (long)SequenceRenderPlan.SampleRate;

    /// <summary>A sound that starts in the last second of a block belongs to the next: alone it would be too short to clean.</summary>
    internal long FirstBlock => Floor(From + Rate, (long)BlockSeconds * Rate);
    /// <summary>First sample of the sound, at 48 kHz.</summary>
    internal long Start => From * SequenceRenderPlan.SampleRate / Rate;
    internal long BlockStart(long block) => block <= FirstBlock ? Start : block * BlockLength;
    internal long BlockAt(long sample) => Math.Max(FirstBlock, Floor(sample, BlockLength));

    /// <summary>The blocks that a stretch needs, with the one that fades out in its first instant.</summary>
    internal IEnumerable<long> Blocks(long from, long to)
    {
        var first = BlockAt(from);
        if (first > FirstBlock && from < BlockStart(first) + Fade) first--;
        for (var block = first; block <= BlockAt(to - 1); block++) yield return block;
    }

    private static long Floor(long value, long step) => (value >= 0 ? value : value - step + 1) / step;
}

/// <summary>A stretch of the cleaned voice, in samples at 48 kHz on the clock of the original.</summary>
internal readonly record struct CleanStretch(CleanSource Source, double LimitDb, long From, long To);

internal sealed partial record SequenceRenderPlan
{
    /// <summary>The cleaned voice, by stretch: files in the folder of the render. <see cref="Compile"/> refuses to render without them.</summary>
    internal IReadOnlyDictionary<CleanStretch, string>? CleanVoices { get; init; }

    private string CleanFile(CleanStretch stretch) => CleanVoices?.GetValueOrDefault(stretch) ??
        throw new InvalidOperationException("A voz não passou pelo limpador antes do render.");

    private CleanSource CleanSourceOf(SequenceSegment segment, SequenceSourceStream stream)
    {
        var rate = stream.SampleRate!.Value;
        var origin = Document.Source.OriginMicroseconds / 1_000_000m;
        var clock = new SequenceRate(rate, 1);
        var from = stream.StartPts is long pts ? NativeSample(stream, pts) : clock.CeilingUnitsAt(origin);
        var to = long.MaxValue;
        if (Kept?.FirstOrDefault(range => SourceRanges.Covers([range], segment.SourceStartSeconds, segment.SourceEndSeconds)) is { } kept)
            (from, to) = (Math.Max(from, clock.CeilingUnitsAt(origin + kept.StartSeconds)), clock.CeilingUnitsAt(origin + kept.EndSeconds));
        return new(stream.Index, rate, SequenceVoiceFilters.WarmStart(from, from, rate), to);
    }

    /// <summary>What an item reads of the cleaned voice: what it would read of the original.</summary>
    private CleanStretch CleanItem(SequenceItem item, SequenceSegment segment, SequenceSourceStream stream, double limitDb)
    {
        var (start, lead) = TreatedStart(stream, item.Source!);
        var from = start * SampleRate / stream.SampleRate!.Value;
        return new(CleanSourceOf(segment, stream), limitDb, from, from + lead + (item.End - item.Start) + SampleRate / 10);
    }

    /// <summary>Everything that the measurement and the render of these voices read from the cleaner.</summary>
    internal IReadOnlyList<CleanStretch> CleanStretches(IReadOnlyDictionary<VoiceKey, SequenceItem[]> voices)
    {
        var segments = Document.Segments.ToDictionary(s => s.Id);
        var streams = Document.Source.Streams.ToDictionary(s => s.Index);
        return voices.Select(group => (Limit: SequenceVoice.Resolve(group.Key.Voice).CleanDb, Items: group.Value))
            .Where(group => group.Limit is not null)
            .SelectMany(group => group.Items
                .Select(item => CleanItem(item, segments[item.SegmentId], streams[item.Source!.StreamIndex], group.Limit!.Value))
                .Concat(MeasuredParts(group.Items).Select(part => CleanPart(part, group.Limit!.Value))))
            .Distinct().ToArray();
    }

    private CleanStretch CleanPart(MeasuredPart part, double limitDb)
    {
        var rate = part.Stream.SampleRate!.Value;
        return new(CleanSourceOf(part.Segment, part.Stream), limitDb, part.From * SampleRate / rate, part.To * SampleRate / rate);
    }
}

public sealed partial class SequenceReviewRenderer
{
    /// <summary>Added to the recipe when a voice goes through the cleaner. Bump when the blocks or the way they are joined change.</summary>
    internal const string VoiceCleanerRecipe = "/voice-cleaner-v1";
    /// <summary>Heard backwards before a sound that has nothing before it. Without this the program takes 0.2 s to recognise a voice, and
    /// the first word came out up to 30 dB lower.</summary>
    private const int MirrorSeconds = 2;
    /// <summary>The cleaned voice of a project: some five hours in one channel. Above it the ones not used for longest go away, and are
    /// made again if they are missed.</summary>
    private const long MaxCleanedBytes = 2L << 30;

    private readonly VoiceCleaner cleaner = cleaner ?? new(runner);

    /// <summary>Cleans, or takes from <paramref name="cache"/>, the voices that ask for it, whole, and writes in <paramref name="work"/>
    /// what the measurement and the render read. The original is only read.</summary>
    internal async Task<SequenceRenderPlan> CleanVoicesAsync(SequenceRenderPlan plan, long startFrame, long endFrame, string? trackId,
        string? itemId, string source, string cache, string work, Func<double, Task> progress, CancellationToken ct)
    {
        var stretches = plan.CleanStretches(plan.Voices(startFrame, endFrame, trackId, itemId));
        if (stretches.Count == 0) return plan;
        Directory.CreateDirectory(cache);
        Directory.CreateDirectory(work);
        ForgetOldest(cache);
        var pending = stretches.SelectMany(s => s.Source.Blocks(s.From, s.To).Select(block => (s.Source, s.LimitDb, block))).ToHashSet();
        var total = pending.Count;
        IAsyncDisposable? held = null;
        try
        {
            var files = new Dictionary<CleanStretch, string>();
            foreach (var stretch in stretches)
            {
                var name = FormattableString.Invariant($"voz-limpa-{stretch.Source.Stream}-{stretch.From}-{stretch.To}-{stretch.LimitDb:0.##}.wav");
                await WriteStretchAsync(stretch, Path.Combine(work, name));
                files.Add(stretch, name);
            }
            return plan with { CleanVoices = files };
        }
        finally { if (held is not null) await held.DisposeAsync(); }

        async Task WriteStretchAsync(CleanStretch stretch, string path)
        {
            // The two sides of a pause proposal share the folder and most of the voice.
            if (File.Exists(path)) return;
            const int chunk = 1 << 16;
            var from = stretch.Source;
            await using var file = File.Create(path);
            var header = new byte[VoicePcm.Header];
            VoicePcm.WriteHeader(header, 2, (stretch.To - stretch.From) * 4);
            await file.WriteAsync(header, ct);
            var buffer = new short[2 * chunk];
            var bytes = new byte[4 * chunk];
            var blocks = new Dictionary<long, VoicePcm>();
            var wanted = from.Blocks(stretch.From, stretch.To).ToArray();
            var last = wanted[^1];
            for (var position = stretch.From; position < stretch.To;)
            {
                var block = Math.Min(from.BlockAt(position), last);
                var end = Math.Min(Math.Min(stretch.To, position + chunk), block == last ? stretch.To : from.BlockStart(block + 1));
                foreach (var old in blocks.Keys.Where(key => key < block - 1).ToArray()) blocks.Remove(old);
                foreach (var needed in wanted.Where(key => (key == block || key == block - 1) && !blocks.ContainsKey(key)))
                    blocks.Add(needed, await BlockAsync(from, stretch.LimitDb, needed));
                var count = (int)(end - position);
                Join(from, block, blocks[block], blocks.GetValueOrDefault(block - 1), position, buffer.AsSpan(0, 2 * count));
                Buffer.BlockCopy(buffer, 0, bytes, 0, 4 * count);
                await file.WriteAsync(bytes.AsMemory(0, 4 * count), ct);
                position = end;
            }
        }

        async Task<VoicePcm> BlockAsync(CleanSource from, double limitDb, long block)
        {
            var key = CleanKey(plan.Document.Source.Sha256, from, limitDb, block);
            var known = await ReadCleanAsync(cache, key, ct);
            if (known is null)
            {
                // Checked once, on the first block that has to be made, and held until the last.
                held ??= await cleaner.HoldAsync(ct);
                known = await CleanBlockAsync(from, limitDb, block);
                await KeepCleanAsync(cache, key, known, work, ct);
            }
            if (pending.Remove((from, limitDb, block))) await progress(1 - (double)pending.Count / total);
            return known;
        }

        async Task<VoicePcm> CleanBlockAsync(CleanSource from, double limitDb, long block)
        {
            var (readFrom, readTo) = ReadRange(from, block);
            var pcm = await ExtractAsync(plan.Document.Source, from, readFrom, readTo, source, work, ct);
            // Nothing recorded here: a stretch can go a little past the end of the sound.
            if (pcm.Frames == 0) return pcm;
            var mirror = readFrom == from.From ? Math.Min(MirrorSeconds * SequenceRenderPlan.SampleRate, pcm.Frames) : 0;
            var skip = mirror + (int)(from.BlockStart(block) - readFrom * SequenceRenderPlan.SampleRate / from.Rate);
            var clean = await cleaner.RunAsync(Mirrored(pcm.Narrow(), mirror), limitDb, work, ct);
            var length = Math.Min(clean.Frames - skip, (block + 1) * CleanSource.BlockLength + CleanSource.Fade - from.BlockStart(block));
            return length <= 0 ? new(1, []) : clean.Slice(skip, (int)length);
        }
    }

    /// <summary>What the program hears to clean a block, in samples of the original.</summary>
    internal static (long From, long To) ReadRange(CleanSource source, long block)
    {
        var from = block <= source.FirstBlock ? source.From
            : Math.Max(source.From, (block * CleanSource.BlockSeconds - CleanSource.ContextSeconds) * source.Rate);
        // A little after the end, for the crossfade and for what the program looks ahead.
        return (from, Math.Min(source.To, ((block + 1) * CleanSource.BlockSeconds + 1) * source.Rate));
    }

    /// <summary>The samples from <paramref name="position"/> on, in two channels. Outside of what was recorded there is silence.</summary>
    internal static void Join(CleanSource source, long block, VoicePcm current, VoicePcm? previous, long position, Span<short> output)
    {
        var start = source.BlockStart(block);
        var before = source.BlockStart(block - 1);
        for (var i = 0; i < output.Length / 2; i++)
        {
            var at = position + i - start;
            for (var channel = 0; channel < 2; channel++)
            {
                double value = Sample(current, at, channel);
                if (previous is not null && at is >= 0 and < CleanSource.Fade)
                {
                    var share = (at + .5) / CleanSource.Fade;
                    value = value * share + Sample(previous, position + i - before, channel) * (1 - share);
                }
                output[2 * i + channel] = (short)Math.Round(value);
            }
        }

        static short Sample(VoicePcm pcm, long frame, int channel) =>
            frame < 0 || frame >= pcm.Frames ? (short)0 : pcm.Samples[frame * pcm.Channels + Math.Min(channel, pcm.Channels - 1)];
    }

    internal static VoicePcm Mirrored(VoicePcm pcm, int frames)
    {
        if (frames == 0) return pcm;
        var samples = new short[(frames + pcm.Frames) * pcm.Channels];
        for (var i = 0; i < frames; i++)
            Array.Copy(pcm.Samples, (frames - 1 - i) * pcm.Channels, samples, i * pcm.Channels, pcm.Channels);
        pcm.Samples.CopyTo(samples, frames * pcm.Channels);
        return pcm with { Samples = samples };
    }

    private async Task<VoicePcm> ExtractAsync(SequenceSource media, CleanSource from, long first, long last, string source, string work,
        CancellationToken ct)
    {
        var raw = Path.Combine(work, "limpar.s16");
        var seconds = (decimal)first / from.Rate - media.OriginMicroseconds / 1_000_000m - SequenceVoiceFilters.WarmSeconds;
        try
        {
            await runner.RunAsync("ffmpeg", ["-hide_banner", "-nostdin", "-loglevel", "error", "-xerror", "-n", "-copyts",
                "-filter_complex_threads", "2", "-threads", "1", "-protocol_whitelist", "file", "-noaccurate_seek",
                "-ss", FormattableString.Invariant($"{Math.Max(0, seconds):0.######}"), "-i", source, "-filter_complex",
                $"[0:{from.Stream}]asettb=1/{from.Rate},atrim=start_pts={first}:end_pts={last},asetpts=PTS-({first})," +
                $"aresample={SequenceRenderPlan.SampleRate}:async=1:first_pts=0,aformat=sample_fmts=s16:channel_layouts=stereo[voice]",
                "-map", "[voice]", "-c:a", "pcm_s16le", "-f", "s16le", raw], ct, work, TimeSpan.FromMinutes(10));
            var bytes = await File.ReadAllBytesAsync(raw, ct);
            var samples = new short[bytes.Length / 4 * 2];
            Buffer.BlockCopy(bytes, 0, samples, 0, samples.Length * 2);
            return new(2, samples);
        }
        finally { File.Delete(raw); }
    }

    /// <summary>Everything the samples depend on. The document does not enter: another cut of the same voice takes the same blocks.</summary>
    internal static string CleanKey(string original, CleanSource source, double limitDb, long block)
    {
        var (from, to) = ReadRange(source, block);
        return Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(FormattableString.Invariant(
            $"{VoiceCleanerRecipe}\n{VoiceCleaner.Sha256}\n{original}\n{source.Stream}\n{source.Rate}\n{from}\n{to}\n{source.BlockStart(block)}\n{limitDb:0.##}"))))[..32];
    }

    // The name carries the hash of the content, so a file that was cut short or changed is never taken for the voice.
    private static async Task<VoicePcm?> ReadCleanAsync(string cache, string key, CancellationToken ct)
    {
        foreach (var path in Directory.EnumerateFiles(cache, key + "-*.wav"))
        {
            try
            {
                var bytes = await File.ReadAllBytesAsync(path, ct);
                if (Path.GetFileName(path) == CleanName(key, bytes) && VoicePcm.Read(bytes) is { } pcm)
                {
                    File.SetLastWriteTimeUtc(path, DateTime.UtcNow);
                    return pcm;
                }
                File.Delete(path);
            }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException) { }
        }
        return null;
    }

    private static async Task KeepCleanAsync(string cache, string key, VoicePcm pcm, string work, CancellationToken ct)
    {
        var bytes = pcm.ToWave();
        var target = Path.Combine(cache, CleanName(key, bytes));
        // Written in the folder of the job, which is emptied whatever happens, and put in place at once.
        var partial = Path.Combine(work, "limpo.parcial");
        await File.WriteAllBytesAsync(partial, bytes, ct);
        try { File.Move(partial, target, overwrite: true); }
        // Another job of the project made the same block and is reading it.
        catch (Exception error) when (error is IOException or UnauthorizedAccessException && File.Exists(target)) { File.Delete(partial); }
    }

    private static string CleanName(string key, byte[] bytes) => $"{key}-{Convert.ToHexStringLower(SHA256.HashData(bytes))[..32]}.wav";

    private static void ForgetOldest(string cache)
    {
        var files = new DirectoryInfo(cache).GetFiles("*.wav").OrderByDescending(file => file.LastWriteTimeUtc).ToArray();
        var size = 0L;
        foreach (var file in files)
        {
            if ((size += file.Length) <= MaxCleanedBytes) continue;
            try { file.Delete(); }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException) { }
        }
    }
}
