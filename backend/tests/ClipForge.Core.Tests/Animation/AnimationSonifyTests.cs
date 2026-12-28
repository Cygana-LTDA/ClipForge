using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Core.Animation;

namespace ClipForge.Core.Tests.Animation;

public sealed class AnimationSonifyTests
{
    private static readonly AnimationCompositionSonify Triangle = new("pitch", "series", "triangle", 220, 880, 0.5);

    /// <summary>
    /// The same score as animation/src/audio/sonify.ts (tests/sonify.test.ts reads the same file): the
    /// picture and the sound follow one line head.
    /// </summary>
    [Fact]
    public void Score_matches_the_shared_parity_fixture()
    {
        using var fixture = JsonDocument.Parse(File.ReadAllBytes(AnimationFixtures.FullPath("sonify", "score.json")));
        var composition = CompositionFrom(fixture.RootElement.GetProperty("composition"));
        foreach (var @case in fixture.RootElement.GetProperty("cases").EnumerateArray())
        {
            var scale = @case.GetProperty("scale").GetString()!;
            var expected = @case.GetProperty("segments").EnumerateArray().ToArray();
            var actual = AnimationSonify.Score(composition, scale);
            Assert.Equal(expected.Length, actual.Count);
            for (var i = 0; i < actual.Count; i++)
            {
                var segment = actual[i];
                Assert.Equal(expected[i].GetProperty("startFrame").GetInt32(), segment.StartFrame);
                Assert.Equal(expected[i].GetProperty("endFrame").GetInt32(), segment.EndFrame);
                Assert.Equal(expected[i].GetProperty("sceneId").GetString(), segment.SceneId);
                Assert.Equal(expected[i].GetProperty("metricIndex").GetInt32(), segment.MetricIndex);
                Assert.Equal(expected[i].GetProperty("dataRef").GetString(), segment.DataRef);
                var levels = expected[i].GetProperty("levels").EnumerateArray().Select(level => level.GetDouble()).ToArray();
                Assert.Equal(levels.Length, segment.Levels.Count);
                for (var k = 0; k < levels.Length; k++)
                {
                    Assert.True(Math.Abs(levels[k] - segment.Levels[k]) <= 1e-12,
                        $"{scale} segmento {i} quadro {k}: esperado {levels[k]:R}, obtido {segment.Levels[k]:R}");
                }
            }
        }
    }

    /// <summary>v3 of the templates only changes the colors: the sound is the one of the fixture.</summary>
    [Fact]
    public void Version_3_of_the_templates_scores_like_the_fixture()
    {
        var text = File.ReadAllText(AnimationFixtures.FullPath("sonify", "score.json")).Replace("\"version\": 1", "\"version\": 3", StringComparison.Ordinal);
        using var fixture = JsonDocument.Parse(text);
        var actual = AnimationSonify.Score(CompositionFrom(fixture.RootElement.GetProperty("composition")), "series");
        var expected = AnimationSonify.Score(FixtureComposition(), "series");
        Assert.NotEmpty(expected);
        Assert.Equal(expected.SelectMany(segment => segment.Levels), actual.SelectMany(segment => segment.Levels));
    }

    /// <summary>A scene with a sound of its own plays it; the others play the sound of the document, sample by sample.</summary>
    [Fact]
    public void A_scene_may_have_its_own_sound()
    {
        var composition = FixtureComposition();
        var last = composition.Scenes[^1];
        var alone = AnimationSonify.Synthesize(composition with { Sonify = Triangle });
        var mixed = AnimationSonify.Synthesize(composition with
        {
            Sonify = Triangle with { Scenes = [new(composition.Scenes[^2].Id.ToUpperInvariant(), Triangle with { Scale = "range", Waveform = "sine", MinHz = 110, MaxHz = 440 })] },
        });
        var (from, to) = (composition.Scenes[^2].StartFrame * AnimationSonify.SamplesPerFrame, last.StartFrame * AnimationSonify.SamplesPerFrame);
        Assert.Equal(alone[..from], mixed[..from]);
        Assert.NotEqual(alone[from..to], mixed[from..to]);
        Assert.Equal(alone[to..], mixed[to..]);
    }

    /// <summary>The tone of each frame, to check a sound without hearing it: the value drawn and the pitch it plays.</summary>
    [Fact]
    public void The_tone_of_each_frame_follows_the_line()
    {
        var composition = FixtureComposition();
        var falling = composition.Scenes[^2];
        var tones = AnimationSonify.Tone(composition with { Sonify = Triangle with { Scale = "range" } }).Where(tone => tone.SceneId == falling.Id).ToArray();
        Assert.Equal(Enumerable.Range(falling.StartFrame, falling.DurationFrames), tones.Select(tone => tone.Frame));
        Assert.Equal((880, 1), (Math.Round(tones[0].Hz, 6), tones[0].Level));
        Assert.Equal((220, 0), (Math.Round(tones[^1].Hz, 6), tones[^1].Level));
        Assert.True(tones[0].Value > tones[^1].Value);
        Assert.All(tones.Zip(tones.Skip(1)), pair => Assert.True(pair.Second.Hz <= pair.First.Hz));
        Assert.Throws<ArgumentException>(() => AnimationSonify.Tone(composition));
    }

    /// <summary>
    /// Bit-exact: the PCM is a pure function of the composition. The golden hash pins it across machines and
    /// runtimes (the synthesis uses only + − × ÷ and floor; no Math.Sin/Pow whose last bit may vary).
    /// </summary>
    [Fact]
    public void Synthesis_is_bit_exact_and_pinned()
    {
        var composition = FixtureComposition() with { Sonify = Triangle };
        var first = AnimationSonify.Synthesize(composition);
        var second = AnimationSonify.Synthesize(composition);
        Assert.Equal(composition.DurationFrames * AnimationSonify.SamplesPerFrame, first.Length);
        Assert.Equal(Hash(first), Hash(second));
        var hash = Hash(first);
        Assert.True(hash == GoldenTriangleSha256, $"SHA-256 do PCM mudou: {hash}. Só atualize a constante se a mudança da síntese for intencional.");
    }

    [Theory]
    [InlineData("sine")]
    [InlineData("triangle")]
    [InlineData("square")]
    [InlineData("sawtooth")]
    public void Every_cut_restarts_the_tone_from_silence(string waveform)
    {
        var composition = FixtureComposition();
        var sonify = Triangle with { Waveform = waveform, Volume = 1 };
        var segments = AnimationSonify.Score(composition, "series");
        var pcm = AnimationSonify.Synthesize(segments, sonify, composition.DurationFrames);
        foreach (var segment in segments)
        {
            var start = segment.StartFrame * AnimationSonify.SamplesPerFrame;
            var end = segment.EndFrame * AnimationSonify.SamplesPerFrame;
            // Phase 0 and fade-in 0 at the cut; fade-out reaches 0 at the last sample.
            Assert.Equal(0, pcm[start]);
            Assert.Equal(0, pcm[end - 1]);
            Assert.True(Math.Abs((int)pcm[start + 1]) < 50, $"{waveform}: início abrupto {pcm[start + 1]}");
            Assert.True(pcm.Skip(start).Take(end - start).Any(sample => Math.Abs((int)sample) > 8000), $"{waveform}: segmento sem som");
        }

        // Peak = 0.5 × volume (the band-limited square overshoots a little: Gibbs).
        Assert.True(pcm.Max(sample => Math.Abs((int)sample)) <= 0.5 * 1.2 * 32767, waveform);
    }

    [Fact]
    public void Constant_level_plays_the_mapped_frequency()
    {
        // A flat series sits at the top of its domain (level 1): maxHz for the whole stretch.
        var flat = new AnimationDataSeries("flat", "Plana", null, "linear", [new(1, 4), new(2, 4), new(3, 4)],
            new("Teste", null, "https://example.org", "2026-01-01"));
        var levels = AnimationSonify.Levels(flat.Points, flat.Curve, 30, "series");
        Assert.All(levels, level => Assert.Equal(1, level));

        var sine = Triangle with { Waveform = "sine", MinHz = 110, MaxHz = 440 };
        var pcm = AnimationSonify.Synthesize([new AnimationSonifySegment(0, 30, "s", 0, "flat", levels)], sine, 30);
        // 1 s of 440 Hz: 880 sign changes, give or take the faded edges.
        Assert.InRange(SignChanges(pcm), 876, 882);

        // Level 0.5 is the geometric middle: 220 Hz, one octave above 110.
        var middle = AnimationSonify.Synthesize([new AnimationSonifySegment(0, 30, "s", 0, "flat", Enumerable.Repeat(0.5, 30).ToArray())], sine, 30);
        Assert.InRange(SignChanges(middle), 436, 442);
    }

    [Fact]
    public void Synthesis_refuses_inconsistent_input()
    {
        var segment = new AnimationSonifySegment(0, 10, "s", 0, "d", new double[10]);
        Assert.Throws<ArgumentException>(() => AnimationSonify.Synthesize([segment], Triangle, 5));
        Assert.Throws<ArgumentException>(() => AnimationSonify.Synthesize([segment], Triangle with { MaxHz = 100 }, 10));
        Assert.Throws<ArgumentException>(() => AnimationSonify.Score(FixtureComposition(), "log"));
        Assert.Throws<ArgumentException>(() => AnimationSonify.Synthesize(FixtureComposition()));
    }

    [Fact]
    public void Deterministic_math_tracks_system_math()
    {
        for (var i = -2000; i <= 2000; i++)
        {
            var x = i / 997.0;
            // Taylor remainder to y^15 is below 7e-12 at π/2.
            Assert.True(Math.Abs(AnimationDeterministicMath.Sin2Pi(x) - Math.Sin(2 * Math.PI * x)) < 1e-11, $"sin {x}");
        }

        for (var i = 0; i <= 640; i++)
        {
            var x = i / 10.0;
            var expected = Math.Pow(2, x);
            Assert.True(Math.Abs(AnimationDeterministicMath.Exp2(x) - expected) <= expected * 1e-13, $"exp2 {x}");
        }

        foreach (var x in new[] { 1.0, 1.5, 2, 4, 3.999, 7.25, 18.18, 100, 1e6 })
        {
            Assert.True(Math.Abs(AnimationDeterministicMath.Log2(x) - Math.Log2(x)) < 1e-12, $"log2 {x}");
        }
    }

    [Fact]
    public void Ducking_follows_the_transcript_words()
    {
        // Words at 1.0–1.5 s and 1.6–2.0 s (gap 0.1 s < 0.25 s: one region) and 4.0–4.5 s.
        AnimationCompositionWord[] words = [new(0, "a", 30, 45), new(1, "b", 48, 60), new(2, "c", 120, 135)];
        var regions = AnimationDucking.SpeechRegions(words);
        Assert.Equal([new AnimationSpeechRegion(1, 2), new AnimationSpeechRegion(4, 4.5)], regions);
        Assert.Empty(AnimationDucking.SpeechRegions(null));

        Assert.Equal(1, AnimationDucking.GainAt(0.5, regions));
        Assert.Equal(AnimationDucking.DuckGain, AnimationDucking.GainAt(1, regions));
        Assert.Equal(AnimationDucking.DuckGain, AnimationDucking.GainAt(1.55, regions));
        // Attack ends at the first word; release lasts 0.35 s after the last one.
        Assert.Equal((1 + AnimationDucking.DuckGain) / 2, AnimationDucking.GainAt(1 - AnimationDucking.AttackSeconds / 2, regions), 12);
        Assert.Equal((1 + AnimationDucking.DuckGain) / 2, AnimationDucking.GainAt(2 + AnimationDucking.ReleaseSeconds / 2, regions), 12);
        Assert.Equal(1, AnimationDucking.GainAt(2 + AnimationDucking.ReleaseSeconds, regions));

        var envelope = AnimationDucking.Envelope(regions, 48000 * 5, 48000);
        Assert.Equal(48000 * 5, envelope.Length);
        Assert.Equal(1f, envelope[0]);
        Assert.Equal((float)AnimationDucking.DuckGain, envelope[48000 * 4 + 100]);
        Assert.All(envelope, gain => Assert.InRange(gain, (float)AnimationDucking.DuckGain, 1f));
    }

    private const string GoldenTriangleSha256 = "ba28470d45a5951371107d20d5e0e035d92e6ecc3dd925aec92ccc46a10fca4a";

    /// <summary>Sign changes between non-zero samples (440 Hz hits exact zeros every 1200 samples at 48 kHz).</summary>
    private static int SignChanges(short[] pcm)
    {
        var changes = 0;
        var last = 0;
        foreach (var sample in pcm)
        {
            var sign = Math.Sign(sample);
            if (sign == 0)
            {
                continue;
            }

            if (last != 0 && sign != last)
            {
                changes++;
            }

            last = sign;
        }

        return changes;
    }

    private static string Hash(short[] pcm)
    {
        var bytes = new byte[pcm.Length * 2];
        Buffer.BlockCopy(pcm, 0, bytes, 0, bytes.Length);
        if (!BitConverter.IsLittleEndian)
        {
            throw new PlatformNotSupportedException("O hash de referência é do PCM little-endian.");
        }

        return Convert.ToHexStringLower(SHA256.HashData(bytes));
    }

    private static AnimationComposition FixtureComposition()
    {
        using var fixture = JsonDocument.Parse(File.ReadAllBytes(AnimationFixtures.FullPath("sonify", "score.json")));
        return CompositionFrom(fixture.RootElement.GetProperty("composition"));
    }

    /// <summary>Only what the score reads; the rest of the composition is filler.</summary>
    private static AnimationComposition CompositionFrom(JsonElement value)
    {
        var data = value.GetProperty("data").EnumerateArray().Select(series => new AnimationDataSeries(
            series.GetProperty("id").GetString()!, series.GetProperty("id").GetString()!, null, series.GetProperty("curve").GetString()!,
            series.GetProperty("points").EnumerateArray().Select(point => new AnimationDataPoint(point[0].GetDouble(), point[1].GetDouble())).ToArray(),
            new("Teste", null, "https://example.org", "2026-01-01"))).ToArray();
        var scenes = value.GetProperty("scenes").EnumerateArray().Select(scene =>
        {
            var start = scene.GetProperty("startFrame").GetInt32();
            var frames = scene.GetProperty("durationFrames").GetInt32();
            var template = scene.GetProperty("template");
            return new AnimationCompositionScene(scene.GetProperty("id").GetString()!, "Cena", "template", start, start + frames, frames,
                new(frames, null, null), new("cut"),
                new(template.GetProperty("id").GetString()!, template.GetProperty("version").GetInt32()),
                JsonNode.Parse(scene.GetProperty("props").GetRawText())!.AsObject(), null);
        }).ToArray();
        return new AnimationComposition("clipforge.animation-document", 2, null, new string('0', 64), new string('0', 64), 1080, 1920, 30,
            value.GetProperty("durationFrames").GetInt32(), "pixel", null, null, data, scenes);
    }
}
