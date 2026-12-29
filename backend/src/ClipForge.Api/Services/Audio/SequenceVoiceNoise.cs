using System.Buffers.Binary;
using System.Numerics;
using ClipForge.Core.Audio;

namespace ClipForge.Api.Services.Audio;

/// <summary>How strong the noise behind a voice is, band by band, in a recording where nobody marked the silences.</summary>
internal sealed class SequenceVoiceNoise
{
    private const int Size = 2048;
    // The quietest tenth of the time in each band: between words there is always some, and a louder part of it would be voice.
    private const double Quiet = .1;
    // Digital silence is a hole in the recording, not a quiet place.
    private const double Hole = 1e-9;
    private const int EnoughFrames = AudioFormat.SampleRate / (Size / 2);
    // A long recording is looked at in places spread over the whole of it: about 90 s of sound, however long it is.
    private const int MaxFrames = 4096;

    private static readonly double[] Window = Enumerable.Range(0, Size).Select(i => .5 - .5 * Math.Cos(2 * Math.PI * i / Size)).ToArray();
    private static readonly (int From, int To)[] Bins = SequenceVoiceFilters.NoiseBands.Select(Bin).ToArray();
    private readonly List<double>[] frames = Bins.Select(_ => new List<double>()).ToArray();

    // Each band goes half way, in octaves, to its neighbours. The centre of the last one is above what 48 kHz can hold.
    private static (int, int) Bin(int centre)
    {
        const double width = AudioFormat.SampleRate / (double)Size;
        var reach = Math.Sqrt(1.5);
        var from = (int)Math.Ceiling(centre / reach / width);
        return (from, Math.Max(from + 1, Math.Min(Size / 2, (int)Math.Ceiling(centre * reach / width))));
    }

    /// <summary>Reads interleaved stereo 32-bit floats. The result is null with less than a second of sound.</summary>
    internal static async Task<IReadOnlyList<double>?> MeasureAsync(string path, CancellationToken ct)
    {
        var noise = new SequenceVoiceNoise();
        await using var file = File.OpenRead(path);
        var bytes = new byte[Size / 2 * 8];
        var block = new Complex[Size];
        var every = Math.Max(1, file.Length / bytes.Length / MaxFrames);
        for (var index = 0L; await file.ReadAtLeastAsync(bytes, bytes.Length, throwOnEndOfStream: false, ct) == bytes.Length; index++)
        {
            // The frame needs its two halves.
            if (index % every != 0 && (index + 1) % every != 0) continue;
            Array.Copy(block, Size / 2, block, 0, Size / 2);
            for (var i = 0; i < Size / 2; i++)
                block[Size / 2 + i] = new(BinaryPrimitives.ReadSingleLittleEndian(bytes.AsSpan(i * 8)),
                    BinaryPrimitives.ReadSingleLittleEndian(bytes.AsSpan(i * 8 + 4)));
            if (index > 0 && index % every == 0) noise.Add(block);
        }
        return noise.Result();
    }

    private void Add(Complex[] block)
    {
        // Left and right travel as the two halves of one complex signal: the power of a bin and of its mirror is that of both.
        var spectrum = new Complex[Size];
        var energy = 0d;
        for (var i = 0; i < Size; i++)
        {
            spectrum[i] = block[i] * Window[i];
            energy += block[i].Real * block[i].Real + block[i].Imaginary * block[i].Imaginary;
        }
        if (energy / (2 * Size) < Hole) return;
        Transform(spectrum);
        for (var band = 0; band < Bins.Length; band++)
        {
            var (from, to) = Bins[band];
            var power = 0d;
            for (var k = from; k < to; k++)
                power += Power(spectrum[k]) + Power(spectrum[Size - k]);
            // Both channels and both halves of the spectrum: four times one channel, against the energy of the window (3/8 of its size).
            frames[band].Add(power / (4 * (to - from)) / (Size * 3 / 8d));
        }

        static double Power(Complex value) => value.Real * value.Real + value.Imaginary * value.Imaginary;
    }

    private double[]? Result()
    {
        if (frames[0].Count < EnoughFrames) return null;
        var result = new double[Bins.Length];
        for (var band = 0; band < result.Length; band++)
        {
            frames[band].Sort();
            result[band] = 10 * Math.Log10(frames[band][(int)(Quiet * (frames[band].Count - 1))] + 1e-14);
        }
        return result;
    }

    private static void Transform(Complex[] values)
    {
        for (int i = 1, j = 0; i < Size; i++)
        {
            var bit = Size >> 1;
            for (; (j & bit) != 0; bit >>= 1) j ^= bit;
            j ^= bit;
            if (i < j) (values[i], values[j]) = (values[j], values[i]);
        }
        for (var length = 2; length <= Size; length <<= 1)
            for (var start = 0; start < Size; start += length)
                for (var k = 0; k < length / 2; k++)
                {
                    var odd = values[start + k + length / 2] * Twiddles[k * (Size / length)];
                    var even = values[start + k];
                    values[start + k] = even + odd;
                    values[start + k + length / 2] = even - odd;
                }
    }

    private static readonly Complex[] Twiddles = Enumerable.Range(0, Size / 2)
        .Select(k => Complex.FromPolarCoordinates(1, -2 * Math.PI * k / Size)).ToArray();
}
