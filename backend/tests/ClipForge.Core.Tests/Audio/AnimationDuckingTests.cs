using ClipForge.Core.Animation;
using ClipForge.Core.Audio;

namespace ClipForge.Core.Tests;

public sealed class AnimationDuckingTests
{
    [Fact]
    public void Ducking_follows_the_transcript_words()
    {
        // Words at 1.0–1.5 s and 1.6–2.0 s (gap 0.1 s < 0.25 s: one region) and 4.0–4.5 s.
        AnimationCompositionWord[] words = [new(0, "a", 30, 45), new(1, "b", 48, 60), new(2, "c", 120, 135)];
        var regions = AnimationDucking.SpeechRegions(AnimationTiming.Spoken(words));
        Assert.Equal([new AnimationSpeechRegion(1, 2), new AnimationSpeechRegion(4, 4.5)], regions);
        Assert.Empty(AnimationDucking.SpeechRegions(AnimationTiming.Spoken(null)));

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
}
