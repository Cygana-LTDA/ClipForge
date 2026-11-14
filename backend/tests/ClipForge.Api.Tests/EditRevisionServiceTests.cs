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
