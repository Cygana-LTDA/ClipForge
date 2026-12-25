using System.ComponentModel;
using System.Security.Cryptography;

namespace ClipForge.Api.Services.Editing;

/// <summary>
/// The program that separates the voice from the rest: DeepFilterNet3 0.5.6, a ready-made executable with the model inside
/// (docs/index.html#tratamento-voz-limpador). It runs on the CPU, reads and writes a WAV and is never downloaded from here.
/// </summary>
/// <remarks>
/// The origin publishes no checksum for this version. <see cref="Sha256"/> is the one of the file that was tested, so it proves that
/// the file is still that one, not that it is the one its authors built.
/// </remarks>
public sealed class VoiceCleaner(IExternalProcessRunner runner, string? program = null, string? sha256 = null)
{
    internal const string Sha256 = "75e11fa16445f560cb6b021521ddb89e89270d13b83089705d98776f58fd7915";
    /// <summary>Fixed: neither the configuration nor the PATH chooses what runs.</summary>
    internal static string DefaultProgram { get; } = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),
        ".cache", "clipforge", Place);
    private const string Place = @"voice-cleaner\deep-filter-0.5.6-x86_64-pc-windows-msvc.exe";
    private const string WayOut = "Instale-o como explica docs/index.html#tratamento-voz-limpador, ou troque «Limpador de voz» por «Redução simples» no tratamento de voz.";
    /// <summary>What the program leaves out at the end of a file: its window and what it looks ahead. Measured on 24/12/2026.</summary>
    internal const int LostAtTheEnd = 1440;
    /// <summary>Silence after the sound: more than <see cref="LostAtTheEnd"/>, and enough for the program, which crashes with less than
    /// some 30 ms of sound.</summary>
    internal const int Tail = 4800;

    private readonly string program = program ?? DefaultProgram;
    private readonly string expected = sha256 ?? Sha256;

    /// <summary>Only that it is there, for the screen. What it is gets checked by <see cref="HoldAsync"/>, before it runs.</summary>
    internal bool Installed => File.Exists(program);

    /// <summary>Checks the program. While the answer is not disposed nobody can write over the file, so what runs is what was checked.</summary>
    internal async Task<IAsyncDisposable> HoldAsync(CancellationToken ct)
    {
        FileStream file;
        try { file = new(program, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 16, useAsync: true); }
        catch (Exception error) when (error is FileNotFoundException or DirectoryNotFoundException)
        {
            throw new SequenceMediaException($@"O limpador de voz não está nesta máquina. Ele deveria estar em %USERPROFILE%\.cache\clipforge\{Place}. {WayOut}");
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException)
        {
            throw new SequenceMediaException("O limpador de voz está bloqueado por outro programa. Tente de novo.");
        }
        try
        {
            if (!Convert.ToHexStringLower(await SHA256.HashDataAsync(file, ct)).Equals(expected, StringComparison.OrdinalIgnoreCase))
                throw new SequenceMediaException($"O programa do limpador de voz não é o que foi testado (SHA-256 diferente) e não foi executado. {WayOut}");
            return file;
        }
        catch
        {
            await file.DisposeAsync();
            throw;
        }
    }

    /// <summary>Cleans a sound of <paramref name="pcm"/>, which comes back with the same samples in the same places.</summary>
    /// <param name="limitDb">The most that may be taken out. The program keeps the rest by itself, in step with the cleaned voice.</param>
    internal async Task<VoicePcm> RunAsync(VoicePcm pcm, double limitDb, string work, CancellationToken ct)
    {
        const string input = "limpar.wav", output = "limpo";
        var source = Path.Combine(work, input);
        var result = Path.Combine(work, output, input);
        try
        {
            var padded = new short[pcm.Samples.Length + Tail * pcm.Channels];
            pcm.Samples.CopyTo(padded, 0);
            Directory.CreateDirectory(Path.Combine(work, output));
            await File.WriteAllBytesAsync(source, new VoicePcm(pcm.Channels, padded).ToWave(), ct);
            // -D takes out the delay of the program itself.
            await runner.RunAsync(program, ["-D", "-a", FormattableString.Invariant($"{limitDb:0.##}"), "-o", output, input], ct, work,
                TimeSpan.FromMinutes(10));
            var file = new FileInfo(result);
            // Never more than what went in, so an absurd file is refused before it is read.
            if (!file.Exists || file.Length > new FileInfo(source).Length + 4096) throw Invalid();
            var clean = VoicePcm.Read(await File.ReadAllBytesAsync(result, ct)) ?? throw Invalid();
            if (clean.Channels != pcm.Channels || clean.Frames < pcm.Frames) throw Invalid();
            return clean.Slice(0, pcm.Frames);
        }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested)
        {
            throw new SequenceMediaException("O limpador de voz passou do tempo-limite. Tente de novo com a máquina mais livre.");
        }
        catch (ProcessFailedException error)
        {
            throw new SequenceMediaException($"O limpador de voz falhou (código {error.Result.ExitCode}). Tente de novo, ou use «Redução simples».");
        }
        catch (Win32Exception)
        {
            throw new SequenceMediaException("O Windows não deixou o limpador de voz abrir. Veja se o antivírus o bloqueou.");
        }
        finally
        {
            File.Delete(source);
            File.Delete(result);
        }

        static SequenceMediaException Invalid() => new("O limpador de voz devolveu um som inválido, que não foi usado. Tente de novo, ou use «Redução simples».");
    }
}

/// <summary>Interleaved 16-bit sound at 48 kHz, which is what the program reads and writes.</summary>
internal sealed record VoicePcm(int Channels, short[] Samples)
{
    internal const int Header = 44;
    internal int Frames => Samples.Length / Channels;

    internal VoicePcm Slice(int from, int frames) => new(Channels, Samples[(from * Channels)..((from + frames) * Channels)]);

    /// <summary>One channel when the two are the same, which takes a third less time and gives the same result.</summary>
    internal VoicePcm Narrow()
    {
        if (Channels != 2) return this;
        var mono = new short[Frames];
        for (var i = 0; i < mono.Length; i++)
        {
            if (Samples[2 * i] != Samples[2 * i + 1]) return this;
            mono[i] = Samples[2 * i];
        }
        return new(1, mono);
    }

    internal byte[] ToWave()
    {
        var bytes = new byte[Header + Samples.Length * 2];
        WriteHeader(bytes, Channels, Samples.Length * 2L);
        Buffer.BlockCopy(Samples, 0, bytes, Header, Samples.Length * 2);
        return bytes;
    }

    internal static void WriteHeader(Span<byte> bytes, int channels, long data)
    {
        "RIFF"u8.CopyTo(bytes);
        BitConverter.TryWriteBytes(bytes[4..], checked((uint)(data + Header - 8)));
        "WAVEfmt "u8.CopyTo(bytes[8..]);
        BitConverter.TryWriteBytes(bytes[16..], 16);
        BitConverter.TryWriteBytes(bytes[20..], (short)1);
        BitConverter.TryWriteBytes(bytes[22..], (short)channels);
        BitConverter.TryWriteBytes(bytes[24..], SequenceRenderPlan.SampleRate);
        BitConverter.TryWriteBytes(bytes[28..], SequenceRenderPlan.SampleRate * channels * 2);
        BitConverter.TryWriteBytes(bytes[32..], (short)(channels * 2));
        BitConverter.TryWriteBytes(bytes[34..], (short)16);
        "data"u8.CopyTo(bytes[36..]);
        BitConverter.TryWriteBytes(bytes[40..], (uint)data);
    }

    /// <summary>Null for anything other than a whole 16-bit WAV at 48 kHz with one or two channels.</summary>
    internal static VoicePcm? Read(ReadOnlySpan<byte> bytes)
    {
        if (bytes.Length < 12 || !bytes[..4].SequenceEqual("RIFF"u8) || !bytes[8..12].SequenceEqual("WAVE"u8)) return null;
        var channels = 0;
        for (var rest = bytes[12..]; rest.Length >= 8;)
        {
            var size = BitConverter.ToUInt32(rest[4..]);
            var body = rest[8..];
            if (size > body.Length) return null;
            var chunk = body[..(int)size];
            if (rest[..4].SequenceEqual("fmt "u8))
            {
                if (chunk.Length < 16 || BitConverter.ToInt16(chunk) != 1 || BitConverter.ToInt32(chunk[4..]) != SequenceRenderPlan.SampleRate ||
                    BitConverter.ToInt16(chunk[14..]) != 16) return null;
                channels = BitConverter.ToInt16(chunk[2..]);
                if (channels is not (1 or 2)) return null;
            }
            else if (rest[..4].SequenceEqual("data"u8))
            {
                if (channels == 0 || chunk.Length % (2 * channels) != 0) return null;
                var samples = new short[chunk.Length / 2];
                System.Runtime.InteropServices.MemoryMarshal.Cast<byte, short>(chunk).CopyTo(samples);
                return new(channels, samples);
            }
            rest = body[Math.Min(body.Length, (int)size + (int)(size & 1))..];
        }
        return null;
    }
}
