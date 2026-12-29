using System.Buffers.Binary;
using ClipForge.Core.Audio;

namespace ClipForge.Api.Services.Audio;

/// <summary>Where the sound of a WAV is, and what it is: <paramref name="Start"/> and <paramref name="Length"/> in bytes of the file.</summary>
internal readonly record struct WavSound(ushort Format, int Channels, uint Rate, int Bits, long Start, long Length);

/// <summary>The one place that reads and writes the header of a WAV, for the inputs of FFmpeg and what other programs give back.</summary>
internal static class WavFile
{
    internal const ushort Pcm = 1, Float = 3;
    /// <summary>Size of the header that is written here.</summary>
    internal const int HeaderBytes = 44;

    /// <summary>The sound of a RIFF/WAVE file, or null when it is another thing or is not whole.</summary>
    internal static WavSound? Find(Stream stream)
    {
        Span<byte> header = stackalloc byte[12];
        if (stream.ReadAtLeast(header, 12, throwOnEndOfStream: false) < 12 ||
            !header[..4].SequenceEqual("RIFF"u8) || !header[8..12].SequenceEqual("WAVE"u8))
            return null;
        WavSound? sound = null;
        Span<byte> chunk = stackalloc byte[8];
        Span<byte> fmt = stackalloc byte[16];
        while (stream.ReadAtLeast(chunk, 8, throwOnEndOfStream: false) == 8)
        {
            var size = BinaryPrimitives.ReadUInt32LittleEndian(chunk[4..]);
            var start = stream.Position;
            if (size > stream.Length - start) return null;
            if (chunk[..4].SequenceEqual("data"u8)) return sound is { } known ? known with { Start = start, Length = size } : null;
            if (chunk[..4].SequenceEqual("fmt "u8))
            {
                if (size < 16) return null;
                stream.ReadExactly(fmt);
                sound = new(BinaryPrimitives.ReadUInt16LittleEndian(fmt), BinaryPrimitives.ReadUInt16LittleEndian(fmt[2..]),
                    BinaryPrimitives.ReadUInt32LittleEndian(fmt[4..]), BinaryPrimitives.ReadUInt16LittleEndian(fmt[14..]), 0, 0);
            }
            // A chunk with an odd size has one byte more, to end on an even one.
            stream.Position = start + size + (size & 1);
        }

        return null;
    }

    /// <summary>A RIFF/WAVE file with PCM 16-bit, 48 kHz, 2 channels and exactly <paramref name="samples"/> frames of data.</summary>
    internal static bool IsExpectedWav(string path, int samples)
    {
        if (!File.Exists(path)) return false;
        using var stream = File.OpenRead(path);
        return Find(stream) is { Format: Pcm, Bits: 16, Channels: 2, Rate: AudioFormat.SampleRate } sound && sound.Length == (long)samples * 4;
    }

    /// <summary>The header of a file at 48 kHz with <paramref name="data"/> bytes of sound.</summary>
    internal static void WriteHeader(Span<byte> header, ushort format, ushort bits, int channels, long data)
    {
        var frame = channels * bits / 8;
        "RIFF"u8.CopyTo(header);
        BinaryPrimitives.WriteUInt32LittleEndian(header[4..], checked((uint)(data + HeaderBytes - 8)));
        "WAVEfmt "u8.CopyTo(header[8..]);
        BinaryPrimitives.WriteUInt32LittleEndian(header[16..], 16);
        BinaryPrimitives.WriteUInt16LittleEndian(header[20..], format);
        BinaryPrimitives.WriteUInt16LittleEndian(header[22..], (ushort)channels);
        BinaryPrimitives.WriteUInt32LittleEndian(header[24..], AudioFormat.SampleRate);
        BinaryPrimitives.WriteUInt32LittleEndian(header[28..], (uint)(AudioFormat.SampleRate * frame));
        BinaryPrimitives.WriteUInt16LittleEndian(header[32..], (ushort)frame);
        BinaryPrimitives.WriteUInt16LittleEndian(header[34..], bits);
        "data"u8.CopyTo(header[36..]);
        BinaryPrimitives.WriteUInt32LittleEndian(header[40..], (uint)data);
    }

    /// <summary>16-bit PCM mono WAV at 48 kHz (the Sonify track).</summary>
    internal static Task WritePcm16WavAsync(string path, short[] samples, CancellationToken ct) =>
        WriteWavAsync(path, Pcm, 16, samples.Length, (first, block) =>
        {
            for (var i = 0; i < block.Length / 2; i++) BinaryPrimitives.WriteInt16LittleEndian(block[(i * 2)..], samples[first + i]);
        }, ct);

    /// <summary>32-bit float mono WAV at 48 kHz (the ducking curve: a gain, not a sound).</summary>
    internal static Task WriteFloatWavAsync(string path, float[] samples, CancellationToken ct) =>
        WriteWavAsync(path, Float, 32, samples.Length, (first, block) =>
        {
            for (var i = 0; i < block.Length / 4; i++) BinaryPrimitives.WriteSingleLittleEndian(block[(i * 4)..], samples[first + i]);
        }, ct);

    /// <summary>Writes the bytes of the samples that start at <paramref name="firstSample"/> into <paramref name="block"/>.</summary>
    internal delegate void SampleBlock(int firstSample, Span<byte> block);

    /// <summary>One second at a time: 20 minutes of a float curve are 230 MB, which never need to be in memory.</summary>
    internal static async Task WriteWavAsync(string path, ushort format, ushort bits, int samples, SampleBlock fill, CancellationToken ct)
    {
        var width = bits / 8;
        var header = new byte[HeaderBytes];
        WriteHeader(header, format, bits, 1, (long)samples * width);
        await using var stream = File.Create(path);
        await stream.WriteAsync(header, ct);
        var block = new byte[AudioFormat.SampleRate * width];
        for (var first = 0; first < samples; first += AudioFormat.SampleRate)
        {
            var bytes = Math.Min(AudioFormat.SampleRate, samples - first) * width;
            fill(first, block.AsSpan(0, bytes));
            await stream.WriteAsync(block.AsMemory(0, bytes), ct);
        }
    }
}
