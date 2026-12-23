using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

public sealed class EditRevisionServiceTests : IAsyncLifetime
{
    private readonly string _root = Path.Combine(Path.GetTempPath(), $"clipforge-edits-{Guid.NewGuid():N}");
    private IDbContextFactory<AppDbContext> _factory = null!;
    private EditRevisionService _service = null!;
    private Guid _clipId;
    private string _transcriptPath = "";
    private byte[] _transcriptBefore = [];

    public async Task InitializeAsync()
    {
        Directory.CreateDirectory(_root);
        _transcriptPath = Path.Combine(_root, "transcript.json");
        await File.WriteAllTextAsync(_transcriptPath, JsonSerializer.Serialize(new
        {
            language = "en", duration = 20d, wordTimestamps = false,
            segments = new[] { new { start = 2d, end = 8d, text = "Original immutable caption" } }
        }));
        _transcriptBefore = await File.ReadAllBytesAsync(_transcriptPath);
        var options = new DbContextOptionsBuilder<AppDbContext>()
            .UseSqlite($"Data Source={Path.Combine(_root, "edits.db")}").Options;
        _factory = new EditDbFactory(options);
        _service = new(_factory);
        var projectId = Guid.NewGuid();
        _clipId = Guid.NewGuid();
        await using var db = await _factory.CreateDbContextAsync();
        await db.Database.MigrateAsync();
        db.Projects.Add(new Project
        {
            Id = projectId,
            Name = "edit",
            DurationSeconds = 20,
            TranscriptJsonPath = _transcriptPath
        });
        db.Clips.Add(new Clip
        {
            Id = _clipId,
            ProjectId = projectId,
            Title = "Legacy clip",
            StartSeconds = 2,
            EndSeconds = 8,
            SubtitlesEnabled = true,
            Status = "completed",
            OutputPath = Path.Combine(_root, "old.mp4")
        });
        await db.SaveChangesAsync();
    }

    [Fact]
    public async Task Revisions_are_immutable_and_current_pointer_supports_persistent_undo_redo()
    {
        var initial = await _service.GetCurrentAsync(_clipId, default);
        Assert.Null(initial.Id);
        Assert.Single(initial.Document.Captions.Cues);

        var firstDocument = initial.Document with
        {
            StartSeconds = 3,
            Layout = new(1.2, .1, -.2),
            Captions = initial.Document.Captions with
            {
                Cues = [initial.Document.Captions.Cues[0] with { Text = "Edited caption" }]
            }
        };
        var first = await _service.CreateAsync(_clipId, new(null, firstDocument), default);
        var second = await _service.CreateAsync(_clipId, new(first.Id, first.Document with
        {
            Audio = new(.8, .5, .5)
        }), default);

        var undone = await _service.SelectAsync(_clipId, new(first.Id!.Value, second.Id), default);
        var redone = await _service.SelectAsync(_clipId, new(second.Id!.Value, undone.Id), default);

        Assert.Equal(first.Id, second.ParentRevisionId);
        Assert.Equal("Edited caption", first.Document.Captions.Cues[0].Text);
        Assert.Equal(.8, redone.Document.Audio.Volume);
        Assert.Equal(_transcriptBefore, await File.ReadAllBytesAsync(_transcriptPath));
        await using var db = await _factory.CreateDbContextAsync();
        var clip = await db.Clips.SingleAsync();
        Assert.Equal(2, clip.StartSeconds);
        Assert.Equal(8, clip.EndSeconds);
        Assert.Equal(second.Id, clip.CurrentEditRevisionId);
        Assert.Null(clip.OutputPath);
        Assert.Equal("draft", clip.Status);
        Assert.Equal(2, await db.EditRevisions.CountAsync());
    }

    [Fact]
    public async Task Invalid_caption_or_fade_does_not_create_a_revision()
    {
        var initial = await _service.GetCurrentAsync(_clipId, default);
        var invalid = initial.Document with
        {
            Audio = new(1, 5, 5),
            Captions = new(true, [new("cue", 0, 99, "outside")])
        };

        await Assert.ThrowsAsync<ArgumentException>(() => _service.CreateAsync(_clipId, new(null, invalid), default));
        await using var db = await _factory.CreateDbContextAsync();
        Assert.Empty(await db.EditRevisions.ToListAsync());
    }

    [Fact]
    public async Task Saved_caption_export_uses_cue_text_and_times_and_reuses_only_matching_word_timing()
    {
        var transcript = Path.Combine(_root, "word-timing.json");
        await File.WriteAllTextAsync(transcript, """
            {"duration":20,"wordTimestamps":true,"segments":[
              {"start":2.15,"end":2.40,"text":"quinze","words":[{"start":2.15,"end":2.40,"text":"quinze"}]},
              {"start":3,"end":3.42,"text":"palavras oficiais","words":[
                {"start":3,"end":3.20,"text":"palavras"},{"start":3.20,"end":3.42,"text":"oficiais"}]},
              {"start":4,"end":4.20,"text":"removida","words":[{"start":4,"end":4.20,"text":"removida"}]}
            ]}
            """);
        var ass = Path.Combine(_root, "edit.ass");
        var cues = new EditCaptionCue[]
        {
            new("revised", .24, .64, "cinquenta"),
            new("original", 1, 1.42, "palavras oficiais"),
            new("new", 2.75, 3.1, "linha nova\ncontinuação")
        };
        Assert.True(await TranscriptService.CreateAnimatedClipAssAsync(transcript, ass, 2, 8, 1, "Corte", default, editedCues: cues));
        var dialogue = (await File.ReadAllLinesAsync(ass)).Where(line => line.Contains(",Caption,")).ToArray();
        Assert.Collection(dialogue,
            line =>
            {
                Assert.StartsWith("Dialogue: 5,0:00:00.24,0:00:00.64,Caption,", line);
                Assert.Contains("{\\kf40}cinquenta", line);
            },
            line =>
            {
                Assert.StartsWith("Dialogue: 5,0:00:01.00,0:00:01.42,Caption,", line);
                Assert.Contains("{\\kf20}palavras {\\kf22}oficiais", line);
            },
            line => Assert.Contains("linha nova\\Ncontinuação", line));

        // With the flag the changed text keeps the spoken times; the field is not written by cues that never asked for it.
        Assert.True(await TranscriptService.CreateAnimatedClipAssAsync(transcript, ass, 2, 8, 1, "Corte", default,
            editedCues: [new("original", 1, 1.42, "as palavras OFICIAIS", WordTimes: true)]));
        Assert.Contains("{\\kf20}as palavras {\\kf22}OFICIAIS", await File.ReadAllTextAsync(ass));
        Assert.DoesNotContain("wordTimes", System.Text.Json.JsonSerializer.Serialize(cues[0], System.Text.Json.JsonSerializerOptions.Web));

        var automatic = Path.Combine(_root, "automatic.ass");
        Assert.True(await TranscriptService.CreateAnimatedClipAssAsync(transcript, automatic, 2, 8, 1, "Corte", default));
        var generated = await File.ReadAllTextAsync(automatic);
        Assert.Contains("quinze", generated);
        Assert.Contains("removida", generated);
        Assert.DoesNotContain("cinquenta", generated);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task Empty_or_disabled_saved_captions_keep_motion_graphics_without_restoring_transcript(bool enabled)
    {
        var ass = Path.Combine(_root, "without-cues.ass");
        EditCaptionCue[] cues = enabled ? [] : [new("disabled", 1, 2, "Hidden")];
        Assert.False(await TranscriptService.CreateAnimatedClipAssAsync(_transcriptPath, ass, 2, 8, 1, "Corte", default,
            includeCaptions: enabled, editedCues: cues));
        RenderValidationService.ValidateCaptionArtifact(ass, false, CaptionStyles.Karaoke, null);
    }

    public Task DisposeAsync()
    {
        SqliteConnection.ClearAllPools();
        if (Directory.Exists(_root)) Directory.Delete(_root, true);
        return Task.CompletedTask;
    }

    private sealed class EditDbFactory(DbContextOptions<AppDbContext> options) : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext() => new(options);
        public Task<AppDbContext> CreateDbContextAsync(CancellationToken cancellationToken = default) =>
            Task.FromResult(CreateDbContext());
    }
}
