using System.Buffers.Binary;
using ClipForge.Api.Services.Audio;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>What the treatment of the voice writes for FFmpeg and how it reads the noise, without starting FFmpeg.</summary>
public sealed class SequenceVoiceFiltersTests
{
    private static readonly double[] Quiet = [.. Enumerable.Repeat(-60d, 15)];

    [Fact]
    public void EachPartWritesOnlyItsOwnFilterAndOnlyTheNoiseHoldsTheSoundBack()
    {
        (VoiceFinish Voice, string Filter)[] parts =
        [
            (new(LowCut: 50), "highpass"), (new(Noise: 50), "afftdn"), (new(Body: 50), "equalizer=f=180"), (new(Clarity: 50), "equalizer=f=3200"),
            (new(DeEss: 50), "deesser"), (new(Compress: 50), "acompressor")
        ];
        var level = new VoiceLevel(4, -3, Quiet);
        foreach (var (voice, filter) in parts)
        {
            var treatment = SequenceVoice.Resolve(voice);
            var chain = SequenceVoiceFilters.Chain(treatment, level);
            Assert.Equal([filter], parts.Select(part => part.Filter).Where(chain.Contains));
            Assert.Equal(filter == "afftdn" ? 1200 : 0, SequenceVoiceFilters.Delay(treatment, level));
            Assert.EndsWith("latency=1", chain);
        }
        // The level is that of the voice without the wind, so the cut comes before the gain, and the «s» after the presence that raises it.
        var all = SequenceVoiceFilters.Chain(SequenceVoice.Resolve(new(50, 50, 50, 50, 50, 50)), level);
        string[] order = ["highpass", "volume=4dB", .. parts[1..].Select(part => part.Filter), "volume=-3dB", "alimiter"];
        var places = order.Select(text => all.IndexOf(text, StringComparison.Ordinal)).ToArray();
        Assert.DoesNotContain(-1, places);
        Assert.Equal(places.Order(), places);
    }

    [Fact]
    public void WithoutAMeasuredNoiseThereIsNoReductionAndNoDelayToDiscount()
    {
        var treatment = SequenceVoice.Resolve(new(Noise: 80));
        Assert.Null(SequenceVoiceFilters.Noise(treatment, VoiceLevel.None));
        Assert.Equal(0, SequenceVoiceFilters.Delay(treatment, VoiceLevel.None));
    }

    [Fact]
    public void TheFloorIsTheAverageOfTheBandsThatTheFilterTakesOut()
    {
        double[][] recordings =
        [
            Quiet, [.. Enumerable.Range(0, 15).Select(i => -15d - 2.5 * i)],
            // Nothing recorded above a band, and one loud band alone.
            [.. Enumerable.Range(0, 15).Select(i => i < 12 ? -30d - i : -140)], [-10, .. Enumerable.Repeat(-90d, 14)]
        ];
        foreach (var noise in recordings)
        {
            var text = SequenceVoiceFilters.Noise(SequenceVoice.Resolve(new(Noise: 100)), new(0, 0, noise))!;
            var parts = System.Text.RegularExpressions.Regex.Match(text, @"nf=(-?[\d.]+):nt=c:bn='([^']+)'");
            var bands = parts.Groups[2].Value.Split('|').Select(band => double.Parse(band, System.Globalization.CultureInfo.InvariantCulture)).ToArray();
            Assert.Equal(15, bands.Length);
            Assert.InRange(bands.Average(), -.05, .05);
            Assert.All(bands, band => Assert.InRange(band, -24, 24));
            // The loudest band keeps the level that was measured, 7 dB of margin above it.
            Assert.Equal(noise.Max() + 7, double.Parse(parts.Groups[1].Value, System.Globalization.CultureInfo.InvariantCulture) + bands.Max(), .1);
        }
    }

    [Theory]
    [InlineData(48_000, 600)]
    [InlineData(44_100, 2_205)]
    [InlineData(32_000, 400)]
    public void EverySegmentStartsReadingOnTheSameGrid(int rate, int step)
    {
        // 12.5 ms at 48 kHz, or the first multiple of it that is a whole number of samples in the original.
        Assert.Equal(0, step * 80L % rate);
        foreach (var from in new long[] { 3 * rate, 3 * rate + 1, 3 * rate + step - 1, 7 * rate + 123 })
        {
            var start = SequenceVoiceFilters.WarmStart(from, 0, rate);
            Assert.Equal(0, start % step);
            Assert.InRange(from - start, 2 * rate - step, 2 * rate);
        }
        // With less than two seconds behind, it starts where the sound does, also when that is not at zero.
        Assert.Equal(0, SequenceVoiceFilters.WarmStart(rate, 0, rate));
        Assert.Equal(-step, SequenceVoiceFilters.WarmStart(0, -5, rate));
        Assert.Equal(step, SequenceVoiceFilters.WarmStart(rate, step + 5, rate));
    }

    [Fact]
    public async Task TheNoiseIsReadBetweenTheWordsAndBandByBand()
    {
        var random = new Random(3);
        // Half of the time a loud low tone, with a −50 dB white noise all along.
        var stereo = new float[2 * 6 * 48_000];
        for (var i = 0; i < stereo.Length / 2; i++)
        {
            var voice = i / 24_000 % 2 == 0 ? .3 * Math.Sin(2 * Math.PI * 200 * i / 48_000) : 0;
            for (var channel = 0; channel < 2; channel++) stereo[2 * i + channel] = (float)(voice + Gaussian() * Math.Pow(10, -50 / 20d));
        }
        var noise = await MeasureAsync(stereo);
        Assert.NotNull(noise);
        // The quiet tenth reads a little under the average, more so in the narrow bands, and never the voice.
        Assert.All(noise, band => Assert.InRange(band, -62, -49));
        Assert.All(noise.Skip(8), band => Assert.InRange(band, -53, -49));
        // Less than a second, or a hole of digital silence, says nothing about the noise.
        Assert.Null(await MeasureAsync(stereo[..(2 * 40_000)]));
        Assert.Null(await MeasureAsync(new float[2 * 3 * 48_000]));

        double Gaussian() => Math.Sqrt(-2 * Math.Log(1 - random.NextDouble())) * Math.Cos(2 * Math.PI * random.NextDouble());
    }

    private static async Task<IReadOnlyList<double>?> MeasureAsync(float[] samples)
    {
        var path = Path.GetTempFileName();
        try
        {
            var bytes = new byte[samples.Length * 4];
            for (var i = 0; i < samples.Length; i++) BinaryPrimitives.WriteSingleLittleEndian(bytes.AsSpan(i * 4), samples[i]);
            await File.WriteAllBytesAsync(path, bytes);
            return await SequenceVoiceNoise.MeasureAsync(path, default);
        }
        finally { File.Delete(path); }
    }
}
