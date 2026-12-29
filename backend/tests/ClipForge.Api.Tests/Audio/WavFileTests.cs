using System.Buffers.Binary;
using ClipForge.Api.Services.Audio;

namespace ClipForge.Api.Tests;

public sealed class WavFileTests
{
    private const int Samples = 90 * 1600;

    [Fact]
    public async Task Wav_header_must_match_the_document_exactly()
    {
        var folder = Directory.CreateTempSubdirectory("clipforge-mix-wav-").FullName;
        try
        {
            var good = Path.Combine(folder, "good.wav");
            await File.WriteAllBytesAsync(good, Wav(2, 48000, 16, 1, Samples));
            Assert.True(WavFile.IsExpectedWav(good, Samples));
            Assert.False(WavFile.IsExpectedWav(good, Samples + 1));

            foreach (var (name, bytes) in new[]
                     {
                         ("mono.wav", Wav(1, 48000, 16, 1, Samples)), ("44k.wav", Wav(2, 44100, 16, 1, Samples)),
                         ("float.wav", Wav(2, 48000, 32, 3, Samples)), ("short.wav", Wav(2, 48000, 16, 1, Samples)[..^4]),
                         ("text.wav", "not a wav"u8.ToArray()),
                     })
            {
                var path = Path.Combine(folder, name);
                await File.WriteAllBytesAsync(path, bytes);
                Assert.False(WavFile.IsExpectedWav(path, Samples), name);
            }

            Assert.False(WavFile.IsExpectedWav(Path.Combine(folder, "none.wav"), Samples));

            // The writers produce the mono inputs of the mix (Sonify 16-bit, ducking curve float).
            var pcm = Path.Combine(folder, "sonify.wav");
            await WavFile.WritePcm16WavAsync(pcm, [0, 1, -1, short.MaxValue], default);
            var bytesPcm = await File.ReadAllBytesAsync(pcm);
            Assert.Equal(44 + 8, bytesPcm.Length);
            Assert.Equal((1, 1, 48000, 16), (BinaryPrimitives.ReadUInt16LittleEndian(bytesPcm.AsSpan(20)), BinaryPrimitives.ReadUInt16LittleEndian(bytesPcm.AsSpan(22)),
                BinaryPrimitives.ReadInt32LittleEndian(bytesPcm.AsSpan(24)), BinaryPrimitives.ReadUInt16LittleEndian(bytesPcm.AsSpan(34))));
            var curve = Path.Combine(folder, "duck.wav");
            await WavFile.WriteFloatWavAsync(curve, [1f, 0.25f], default);
            var bytesCurve = await File.ReadAllBytesAsync(curve);
            Assert.Equal((3, 32), (BinaryPrimitives.ReadUInt16LittleEndian(bytesCurve.AsSpan(20)), BinaryPrimitives.ReadUInt16LittleEndian(bytesCurve.AsSpan(34))));
            Assert.Equal(0.25f, BinaryPrimitives.ReadSingleLittleEndian(bytesCurve.AsSpan(48)));
        }
        finally
        {
            Directory.Delete(folder, true);
        }
    }

    private static byte[] Wav(ushort channels, int rate, ushort bits, ushort format, int frames)
    {
        var dataSize = frames * channels * bits / 8;
        var bytes = new byte[44 + dataSize];
        "RIFF"u8.CopyTo(bytes);
        BinaryPrimitives.WriteInt32LittleEndian(bytes.AsSpan(4), 36 + dataSize);
        "WAVEfmt "u8.CopyTo(bytes.AsSpan(8));
        BinaryPrimitives.WriteInt32LittleEndian(bytes.AsSpan(16), 16);
        BinaryPrimitives.WriteUInt16LittleEndian(bytes.AsSpan(20), format);
        BinaryPrimitives.WriteUInt16LittleEndian(bytes.AsSpan(22), channels);
        BinaryPrimitives.WriteInt32LittleEndian(bytes.AsSpan(24), rate);
        BinaryPrimitives.WriteInt32LittleEndian(bytes.AsSpan(28), rate * channels * bits / 8);
        BinaryPrimitives.WriteUInt16LittleEndian(bytes.AsSpan(32), (ushort)(channels * bits / 8));
        BinaryPrimitives.WriteUInt16LittleEndian(bytes.AsSpan(34), bits);
        "data"u8.CopyTo(bytes.AsSpan(36));
        BinaryPrimitives.WriteInt32LittleEndian(bytes.AsSpan(40), dataSize);
        return bytes;
    }
}
