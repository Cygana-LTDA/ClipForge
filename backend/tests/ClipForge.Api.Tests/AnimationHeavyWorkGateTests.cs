using ClipForge.Api.Models;
using ClipForge.Api.Services;

namespace ClipForge.Api.Tests;

/// <summary>The animation render takes every HeavyWorkGate slot while the speech reservation keeps priority (docs/index.html#animacao-backend).</summary>
public sealed class AnimationHeavyWorkGateTests
{
    private static readonly TimeSpan Wait = TimeSpan.FromSeconds(1);

    [Fact]
    public async Task An_animation_render_takes_both_slots_and_blocks_other_renders()
    {
        var gate = new HeavyWorkGate(2);
        var animation = await gate.AcquireAsync(JobKinds.AnimationRender, default);
        Assert.Equal((2, 0, 0), gate.Snapshot());
        var render = gate.AcquireAsync(JobKinds.MotionRender, default);
        var second = gate.AcquireAsync(JobKinds.AnimationRender, default);
        Assert.False(render.IsCompleted);
        Assert.False(second.IsCompleted);

        animation.Dispose();
        // Strict order: the render queued first runs; the second animation needs both slots and waits for it.
        using var running = await render.WaitAsync(Wait);
        Assert.False(second.IsCompleted);
        Assert.Equal((1, 0, 1), gate.Snapshot());
        running.Dispose();
        using var next = await second.WaitAsync(Wait);
        Assert.Equal((2, 0, 0), gate.Snapshot());
    }

    [Fact]
    public async Task The_narration_whisper_pass_shares_the_speech_reservation_with_narration_and_transcription()
    {
        var gate = new HeavyWorkGate(2);
        var narration = await gate.AcquireAsync(JobKinds.Narrate, default);
        var whisper = gate.AcquireAsync(JobKinds.NarrationTranscribe, default);
        // A slot is free, but the Whisper pass waits for the TTS process like any other speech job.
        Assert.False(whisper.IsCompleted);
        Assert.Equal((0, 1, 1), gate.Snapshot());
        narration.Dispose();
        using var running = await whisper.WaitAsync(Wait);
        Assert.Equal((0, 1, 0), gate.Snapshot());
        var media = gate.AcquireAsync(JobKinds.Transcribe, default);
        Assert.False(media.IsCompleted);
        running.Dispose();
        (await media.WaitAsync(Wait)).Dispose();
    }

    [Fact]
    public async Task A_waiting_animation_render_is_not_overtaken_by_single_slot_renders()
    {
        var gate = new HeavyWorkGate(2);
        var render = await gate.AcquireAsync(JobKinds.Render, default);
        var animation = gate.AcquireAsync(JobKinds.AnimationRender, default);
        var later = gate.AcquireAsync(JobKinds.SequenceReview, default);
        Assert.False(animation.IsCompleted);
        Assert.False(later.IsCompleted); // a slot is free, but taking it would starve the animation render
        Assert.Equal((1, 0, 2), gate.Snapshot());

        render.Dispose();
        using var lease = await animation.WaitAsync(Wait);
        Assert.False(later.IsCompleted);
        Assert.Equal((2, 0, 1), gate.Snapshot());
    }

    [Fact]
    public async Task A_waiting_transcription_keeps_its_reservation_against_animation_renders()
    {
        var gate = new HeavyWorkGate(2);
        var animation = await gate.AcquireAsync(JobKinds.AnimationRender, default);
        var transcription = gate.AcquireAsync(JobKinds.Transcribe, default);
        var nextAnimation = gate.AcquireAsync(JobKinds.AnimationRender, default);
        var render = gate.AcquireAsync(JobKinds.Render, default);

        animation.Dispose();
        using var speech = await transcription.WaitAsync(Wait);
        // One slot is free, but the next animation needs both and is first in line; the render behind it waits too.
        Assert.False(nextAnimation.IsCompleted);
        Assert.False(render.IsCompleted);
        Assert.Equal((0, 1, 2), gate.Snapshot());

        // A new animation render never starts ahead of a waiting transcription either.
        var busy = new HeavyWorkGate(2);
        var slow = await busy.AcquireAsync(JobKinds.Render, default);
        var speaking = await busy.AcquireAsync(JobKinds.Transcribe, default);
        var waitingSpeech = busy.AcquireAsync(JobKinds.Narrate, default);
        var waitingAnimation = busy.AcquireAsync(JobKinds.AnimationRender, default);
        speaking.Dispose();
        using var narration = await waitingSpeech.WaitAsync(Wait);
        slow.Dispose();
        Assert.False(waitingAnimation.IsCompleted);
        Assert.Equal((0, 1, 1), busy.Snapshot());
        narration.Dispose();
        using var animationLease = await waitingAnimation.WaitAsync(Wait);
        Assert.Equal((2, 0, 0), busy.Snapshot());
    }

    [Fact]
    public async Task Cancelling_or_finishing_an_animation_render_releases_every_slot()
    {
        var gate = new HeavyWorkGate(2);
        var render = await gate.AcquireAsync(JobKinds.Render, default);
        using var cancellation = new CancellationTokenSource();
        var animation = gate.AcquireAsync(JobKinds.AnimationRender, cancellation.Token);
        var queued = gate.AcquireAsync(JobKinds.Render, default);
        Assert.False(queued.IsCompleted);

        cancellation.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => animation);
        using var freed = await queued.WaitAsync(Wait); // the cancelled waiter no longer holds the line
        Assert.Equal((2, 0, 0), gate.Snapshot());
        render.Dispose();
        freed.Dispose();

        var lease = await gate.AcquireAsync(JobKinds.AnimationRender, default);
        var one = gate.AcquireAsync(JobKinds.Render, default);
        var two = gate.AcquireAsync(JobKinds.MotionRender, default);
        lease.Dispose();
        lease.Dispose(); // a second dispose must not free slots twice
        using var a = await one.WaitAsync(Wait);
        using var b = await two.WaitAsync(Wait);
        Assert.Equal((2, 0, 0), gate.Snapshot());
    }

    [Fact]
    public async Task With_a_single_slot_the_animation_render_takes_it()
    {
        var gate = new HeavyWorkGate(1);
        var animation = await gate.AcquireAsync(JobKinds.AnimationRender, default);
        Assert.Equal((1, 0, 0), gate.Snapshot());
        var transcription = gate.AcquireAsync(JobKinds.Transcribe, default);
        Assert.False(transcription.IsCompleted);
        animation.Dispose();
        using var speech = await transcription.WaitAsync(Wait);
        Assert.Equal((0, 1, 0), gate.Snapshot());
    }
}
