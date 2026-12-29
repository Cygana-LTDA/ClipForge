namespace ClipForge.Core.Audio;

/// <summary>The volume that was asked for a piece of music, on the clock of what it plays under, in samples at 48 kHz.</summary>
/// <param name="DuckDb">How many dB it goes down while there is speech; 0 leaves it at one volume.</param>
/// <param name="Period">How long each turn of a repeated track lasts, or null when it plays once.</param>
public sealed record MusicVolume(double GainDb, double DuckDb, long Start, long Length, long FadeIn, long FadeOut, long? Period);

/// <summary>The curve of the volume of a piece of music: its gain, its fades, the joins of a repeated track and the speech above it.</summary>
public static class MusicGain
{
    // Where a track is joined to its own start the wave jumps, and a jump is a click. 5 ms on each side is not heard as a pause.
    private const long SeamSamples = 240;
    // The size of a frame at 30 fps.
    private const int Stretch = 1600;

    /// <summary>One factor per sample, from <paramref name="firstSample"/> on.</summary>
    /// <remarks>Each factor depends only on its own sample, so a window has the same curve as the whole video.</remarks>
    public static void Fill(MusicVolume music, IReadOnlyList<AnimationSpeechRegion> speech, long firstSample, Span<float> gains)
    {
        var volume = Math.Pow(10, music.GainDb / 20);
        var depth = 1 - Math.Pow(10, -music.DuckDb / 20);
        var length = music.Length;
        var period = music.Period ?? long.MaxValue;
        // A stretch at a time: only the regions that reach it are looked at, so the cost does not grow with the length of the video.
        var next = 0;
        for (var done = 0; done < gains.Length;)
        {
            var count = Math.Min(Stretch, gains.Length - done);
            var from = (double)(firstSample + done) / AudioFormat.SampleRate;
            var to = (double)(firstSample + done + count) / AudioFormat.SampleRate;
            while (next < speech.Count && speech[next].EndSeconds + AnimationDucking.ReleaseSeconds < from) next++;
            var last = next;
            while (last < speech.Count && speech[last].StartSeconds - AnimationDucking.AttackSeconds < to) last++;
            var near = depth == 0 || next == last ? [] : speech.Skip(next).Take(last - next).ToArray();
            for (var i = 0; i < count; i++)
            {
                var sample = firstSample + done + i;
                var place = sample - music.Start;
                if (place < 0 || place >= length) { gains[done + i] = 0; continue; }
                var gain = volume * Ramp(place, music.FadeIn) * Ramp(length - place, music.FadeOut);
                if (length > period)
                {
                    var turn = place / period;
                    if (turn > 0) gain *= Ramp(place - turn * period, SeamSamples);
                    if ((turn + 1) * period < length) gain *= Ramp((turn + 1) * period - place, SeamSamples);
                }
                // The shape is the one of the narration in an animation, stretched to the depth that was asked.
                if (near.Length != 0)
                    gain *= 1 - depth * (1 - AnimationDucking.GainAt((double)sample / AudioFormat.SampleRate, near)) / (1 - AnimationDucking.DuckGain);
                gains[done + i] = (float)gain;
            }
            done += count;
        }

        static double Ramp(long position, long over) => position >= over ? 1 : (double)position / over;
    }
}
