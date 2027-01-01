using System.Security.Cryptography;
using System.IO.Compression;
using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Core.Transcripts;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

public sealed class AnalysisExchangeServiceTests : IAsyncLifetime
{
    private readonly string _folder = Path.Combine(Path.GetTempPath(), "clipforge-exchange-" + Guid.NewGuid());
    private readonly SqliteConnection _connection = new("Data Source=:memory:");
    private IDbContextFactory<AppDbContext> _factory = null!;
    private AnalysisExchangeService _service = null!;
    private Project _project = null!;
    private TranscriptRevision _revision = null!;

    public async Task InitializeAsync()
    {
        Directory.CreateDirectory(_folder);
        await _connection.OpenAsync();
        var options = new DbContextOptionsBuilder<AppDbContext>().UseSqlite(_connection).Options;
        _factory = new TestExchangeDbFactory(options);
        await using var db = await _factory.CreateDbContextAsync();
        await db.Database.EnsureCreatedAsync();

        var words = Enumerable.Range(0, 50).Select(index => new
        {
            start = index * 0.7,
            end = index * 0.7 + 0.5,
            text = index == 0 ? "Opening" : $"word{index}",
            probability = 0.95
        }).ToArray();
        var transcriptPath = Path.Combine(_folder, "transcript.json");
        var transcript = new
        {
            language = "en",
            duration = 35d,
            wordTimestamps = true,
            segments = new[] { new { start = 0d, end = 35d, text = "fixture", words } }
        };
        await File.WriteAllTextAsync(transcriptPath, JsonSerializer.Serialize(transcript));
        var hash = Convert.ToHexString(SHA256.HashData(await File.ReadAllBytesAsync(transcriptPath))).ToLowerInvariant();

        _project = new()
        {
            Id = Guid.NewGuid(),
            Name = "Exchange fixture",
            OriginalFileName = "fixture.mp4",
            SourcePath = Path.Combine(_folder, "fixture.mp4"),
            DurationSeconds = 35,
            OriginalCreator = "Creator",
            SourceReference = "authorized-source"
        };
        _revision = new()
        {
            Id = Guid.NewGuid(),
            ProjectId = _project.Id,
            JsonPath = transcriptPath,
            SrtPath = Path.Combine(_folder, "transcript.srt"),
            ContentHash = hash,
            DurationSeconds = 35,
            WordCount = words.Length,
            Language = "en",
            IsCurrent = true,
            IsWordAnalysisCompatible = true
        };
        db.Add(_project);
        db.Add(_revision);
        await db.SaveChangesAsync();

        _service = new(
            _factory,
            new TranscriptSnapshotReader(),
            new CandidateParserValidator(),
            new BoundaryRefiner(),
            new CandidateDeduplicator());
    }

    public async Task DisposeAsync()
    {
        await _connection.DisposeAsync();
        if (Directory.Exists(_folder)) Directory.Delete(_folder, true);
    }

    [Fact]
    public async Task Export_contains_versioned_identity_context_limits_and_global_words()
    {
        var file = await _service.ExportPackageAsync(_project.Id, default);
        using var document = JsonDocument.Parse(file.Content);
        var root = document.RootElement;

        Assert.EndsWith("-clipforge-analysis-v1.json", file.FileName);
        Assert.Equal(AnalysisExchangeContract.PackageContract, root.GetProperty("contract").GetString());
        Assert.Equal(_project.Id, root.GetProperty("project").GetProperty("id").GetGuid());
        Assert.Equal(_revision.Id, root.GetProperty("transcriptRevision").GetProperty("id").GetGuid());
        Assert.Equal(_revision.ContentHash, root.GetProperty("transcriptRevision").GetProperty("contentHash").GetString());
        Assert.Equal("en", root.GetProperty("transcriptRevision").GetProperty("language").GetString());
        Assert.Equal(15, root.GetProperty("candidateLimits").GetProperty("minimumDurationSeconds").GetDouble());
        Assert.Equal(50, root.GetProperty("words").GetArrayLength());
        Assert.Equal(49, root.GetProperty("words")[49].GetProperty("index").GetInt32());
        Assert.Equal(AnalysisExchangeContract.CandidateImportContract,
            root.GetProperty("expectedImportIdentity").GetProperty("contract").GetString());
        Assert.Equal(AnalysisExchangeContract.CandidateImportSchemaVersion,
            root.GetProperty("expectedImportIdentity").GetProperty("schemaVersion").GetInt32());
        Assert.Equal(AnalysisExchangeContract.CurrentEditorialSkillVersion,
            root.GetProperty("expectedImportIdentity").GetProperty("producer").GetProperty("skillVersion").GetString());
    }

    [Fact]
    public async Task Approved_editorial_batch_contains_manifest_and_analysis_package()
    {
        var preparation = new EditorialPreparationService(_factory, _service);
        var proposal = Assert.Single(await preparation.ProposeAsync(default));
        Assert.True(proposal.Eligible);

        var batch = await preparation.PrepareAsync(new([_project.Id], true, "p3-pilot-v1"), default);

        Assert.Equal(1, batch.ProjectCount);
        using var archive = new ZipArchive(new MemoryStream(batch.Content), ZipArchiveMode.Read);
        Assert.Contains(archive.Entries, entry => entry.FullName == "manifest.json");
        var packageEntry = Assert.Single(archive.Entries, entry => entry.FullName.StartsWith("packages/", StringComparison.Ordinal));
        using var package = JsonDocument.Parse(packageEntry.Open());
        Assert.Equal(AnalysisExchangeContract.PackageContract, package.RootElement.GetProperty("contract").GetString());
    }

    [Fact]
    public async Task Editorial_batch_requires_explicit_human_approval()
    {
        var preparation = new EditorialPreparationService(_factory, _service);
        await Assert.ThrowsAsync<ArgumentException>(() =>
            preparation.PrepareAsync(new([_project.Id], false, null), default));
    }

    [Fact]
    public async Task Import_rejects_identity_mismatch_without_writing_a_batch()
    {
        var json = Envelope(Guid.NewGuid(), _revision.Id, _revision.ContentHash, CandidateDocument(Candidate(0, 29)));

        var exception = await Assert.ThrowsAsync<CandidateImportRejectedException>(
            () => _service.ImportCandidatesAsync(_project.Id, json, default));

        Assert.Contains(exception.Errors, error => error.Code == "project_mismatch");
        await using var db = await _factory.CreateDbContextAsync();
        Assert.Empty(await db.AnalysisRuns.ToListAsync());
        Assert.Empty(await db.ClipCandidates.ToListAsync());
    }

    [Fact]
    public async Task Import_rejects_transcript_hash_mismatch_without_writing_a_batch()
    {
        var otherHash = new string('a', 64);
        var json = Envelope(_project.Id, _revision.Id, otherHash, CandidateDocument(Candidate(0, 29)));

        var exception = await Assert.ThrowsAsync<CandidateImportRejectedException>(
            () => _service.ImportCandidatesAsync(_project.Id, json, default));

        Assert.Contains(exception.Errors, error => error.Code == "hash_mismatch");
        await using var db = await _factory.CreateDbContextAsync();
        Assert.Empty(await db.AnalysisRuns.ToListAsync());
    }

    [Fact]
    public async Task Import_rejects_external_timestamps_instead_of_silently_using_them()
    {
        var candidate = new Dictionary<string, object?>(Candidate(0, 29)) { ["startSeconds"] = 123d };
        var json = Envelope(_project.Id, _revision.Id, _revision.ContentHash, CandidateDocument(candidate));

        var exception = await Assert.ThrowsAsync<CandidateImportRejectedException>(
            () => _service.ImportCandidatesAsync(_project.Id, json, default));

        Assert.Contains(exception.Errors, error => error.Code == "unknown_property" && error.Path.EndsWith(".startSeconds"));
        await using var db = await _factory.CreateDbContextAsync();
        Assert.Empty(await db.AnalysisRuns.ToListAsync());
    }

    [Fact]
    public async Task Import_persists_valid_siblings_reports_invalid_candidate_and_deduplicates()
    {
        var first = Candidate(0, 29, "First");
        var duplicate = Candidate(1, 30, "Duplicate");
        var invalid = Candidate(0, 999, "Invalid");
        var json = Envelope(_project.Id, _revision.Id, _revision.ContentHash,
            CandidateDocument(first, duplicate, invalid));

        var result = await _service.ImportCandidatesAsync(_project.Id, json, default);
        var repeated = await _service.ImportCandidatesAsync(_project.Id, json, default);

        Assert.Equal(AnalysisStatuses.CompletedWithErrors, result.Run.Status);
        Assert.Equal(AnalysisExchangeContract.CurrentEditorialSkillVersion, result.Run.PromptVersion);
        Assert.Equal(AnalysisExchangeContract.CurrentEditorialRubricVersion, result.Run.RubricVersion);
        Assert.Equal(2, result.Run.Candidates.Count);
        Assert.Single(result.Run.Candidates, item => item.DeduplicationState == CandidateDeduplicationStates.Suppressed);
        Assert.Contains(result.Errors, error => error.Code == "index_out_of_range" && error.Path.StartsWith("$.candidateDocument.candidates[2]"));
        Assert.Contains(AnalysisRunDto.From(result.Run).ValidationErrors,
            error => error.Code == "index_out_of_range" && error.Path.StartsWith("$.candidateDocument.candidates[2]"));
        Assert.All(result.Run.Candidates, candidate =>
        {
            Assert.Equal(_revision.Id, candidate.TranscriptRevisionId);
            Assert.Equal(candidate.StartWordIndex * 0.7, candidate.StartSeconds, 6);
            Assert.Equal(candidate.EndWordIndex * 0.7 + 0.5, candidate.EndSeconds, 6);
        });
        Assert.True(repeated.AlreadyImported);
        Assert.Equal(result.Run.Id, repeated.Run.Id);
        await using var db = await _factory.CreateDbContextAsync();
        Assert.Single(await db.AnalysisRuns.ToListAsync());
        Assert.Equal(2, await db.ClipCandidates.CountAsync());
    }

    [Fact]
    public async Task Limits_chosen_for_a_request_travel_with_the_package_and_rule_its_import()
    {
        // Ten words, 6.8 s: too short for the program's own limits.
        var document = CandidateDocument(Candidate(0, 9));
        var plain = Envelope(_project.Id, _revision.Id, _revision.ContentHash, document);
        await Assert.ThrowsAsync<CandidateImportRejectedException>(() => _service.ImportCandidatesAsync(_project.Id, plain, default));

        var limits = new CandidateLimits(5, 12, 3, 0.1);
        var file = await _service.ExportPackageAsync(_project.Id, limits, default);
        var package = JsonNode.Parse(file.Content)!;
        Assert.Equal(5, (double)package["candidateLimits"]!["minimumDurationSeconds"]!);
        var import = package["expectedImportIdentity"]!.DeepClone();
        import["candidateDocument"] = JsonSerializer.SerializeToNode(document);
        var result = await _service.ImportCandidatesAsync(_project.Id, import.ToJsonString(), default);
        Assert.Single(result.Run.Candidates);
        Assert.True((await _service.ImportCandidatesAsync(_project.Id, import.ToJsonString(), default)).AlreadyImported);

        var untouched = JsonNode.Parse((await _service.ExportPackageAsync(_project.Id, default)).Content)!;
        Assert.Null(untouched["expectedImportIdentity"]!["candidateLimits"]);
        var refused = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            _service.ExportPackageAsync(_project.Id, limits with { MaximumDurationSeconds = 600 }, default));
        Assert.Contains("3 minutos", refused.Message);
        import["candidateLimits"]!["maximumDurationSeconds"] = 600;
        var rejected = await Assert.ThrowsAsync<CandidateImportRejectedException>(() =>
            _service.ImportCandidatesAsync(_project.Id, import.ToJsonString(), default));
        Assert.Contains(rejected.Errors, error => error.Code == "invalid_candidate_limits");
    }

    private string Envelope(Guid projectId, Guid revisionId, string hash, object candidateDocument) =>
        JsonSerializer.Serialize(new
        {
            contract = AnalysisExchangeContract.CandidateImportContract,
            schemaVersion = AnalysisExchangeContract.CandidateImportSchemaVersion,
            projectId,
            transcriptRevisionId = revisionId,
            transcriptContentHash = hash,
            producer = new
            {
                skillName = AnalysisExchangeContract.EditorialSkillName,
                skillVersion = AnalysisExchangeContract.CurrentEditorialSkillVersion,
                rubricVersion = AnalysisExchangeContract.CurrentEditorialRubricVersion
            },
            candidateDocument
        });

    private static object CandidateDocument(params object[] candidates) => new
    {
        schemaVersion = CandidateJsonContract.SchemaVersion,
        candidates
    };

    private static Dictionary<string, object?> Candidate(int start, int end, string title = "Candidate") => new()
    {
        ["startWordIndex"] = start,
        ["endWordIndex"] = end,
        ["title"] = title,
        ["hook"] = start == 0 ? "Opening word1" : $"word{start} word{start + 1}",
        ["narrativeRecipe"] = "informative",
        ["narrativeElements"] = new
        {
            hook = "present",
            context = "present",
            development = "present",
            payoff = "present",
            selfContainment = "present",
            clarity = "present"
        },
        ["evidence"] = new[] { new { startWordIndex = start, endWordIndex = Math.Min(end, start + 3) } },
        ["justification"] = "A complete self-contained excerpt.",
        ["scores"] = new
        {
            hookStrength = 8,
            selfContainment = 8,
            payoff = 8,
            clarity = 8,
            value = 8,
            pacing = 8,
            contentFit = 8
        }
    };
}

/// <summary>In memory, with the one connection that keeps it alive: there is no file for <see cref="TestDatabase"/> to copy.</summary>
file sealed class TestExchangeDbFactory(DbContextOptions<AppDbContext> options) : IDbContextFactory<AppDbContext>
{
    public AppDbContext CreateDbContext() => new(options);
    public Task<AppDbContext> CreateDbContextAsync(CancellationToken cancellationToken = default) =>
        Task.FromResult(CreateDbContext());
}
