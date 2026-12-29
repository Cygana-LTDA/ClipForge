using System.IO.Compression;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

public sealed record EditorialPreparationProposal(
    Guid ProjectId,
    string ProjectName,
    Guid? TranscriptRevisionId,
    bool Eligible,
    string Reason,
    DateTimeOffset? LastExternalBatchAt);
public sealed record PrepareEditorialBatchRequest(IReadOnlyList<Guid> ProjectIds, bool ApprovedByUser, string? Purpose);
public sealed record PreparedEditorialBatch(string FileName, byte[] Content, int ProjectCount, long PreparationMilliseconds);

public sealed class EditorialPreparationService(
    IDbContextFactory<AppDbContext> factory,
    AnalysisExchangeService exchange)
{
    public async Task<IReadOnlyList<EditorialPreparationProposal>> ProposeAsync(CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var projects = await db.Projects.AsNoTracking().Include(item => item.TranscriptRevisions)
            .Include(item => item.AnalysisRuns).ToListAsync(ct);
        return projects.OrderByDescending(item => item.CreatedAt).Select(project =>
        {
            var revision = project.TranscriptRevisions.SingleOrDefault(item => item.IsCurrent);
            var eligible = revision?.IsWordAnalysisCompatible == true;
            var reason = revision is null ? "Sem transcrição atual."
                : !revision.IsWordAnalysisCompatible ? revision.IncompatibilityReason ?? "Transcrição sem palavras indexadas."
                : "Pronto para pacote editorial; a preparação depende de aprovação humana explícita.";
            var last = project.AnalysisRuns.Where(item => item.Provider == "gpt-file-import")
                .Select(item => (DateTimeOffset?)item.CreatedAt).Max();
            return new EditorialPreparationProposal(project.Id, project.Name, revision?.Id, eligible, reason, last);
        }).ToArray();
    }

    public async Task<PreparedEditorialBatch> PrepareAsync(PrepareEditorialBatchRequest request, CancellationToken ct)
    {
        var timer = PipelineTimings.Start();
        if (!request.ApprovedByUser)
            throw new ArgumentException("Confirme a aprovação humana antes de preparar o lote.", nameof(request));
        var projectIds = request.ProjectIds.Distinct().ToArray();
        if (projectIds.Length is < 1 or > 20)
            throw new ArgumentException("Selecione entre 1 e 20 projetos.", nameof(request));
        if (request.Purpose?.Length > 500)
            throw new ArgumentException("O objetivo do lote deve ter no máximo 500 caracteres.", nameof(request));

        var packages = new List<(Guid ProjectId, AnalysisPackageFile Package)>();
        foreach (var id in projectIds) packages.Add((id, await exchange.ExportPackageAsync(id, ct)));
        await using var buffer = new MemoryStream();
        using (var archive = new ZipArchive(buffer, ZipArchiveMode.Create, leaveOpen: true))
        {
            foreach (var item in packages)
            {
                var entry = archive.CreateEntry($"packages/{item.ProjectId:N}-{item.Package.FileName}", CompressionLevel.Fastest);
                await using var stream = entry.Open();
                await stream.WriteAsync(item.Package.Content, ct);
            }
            var manifestEntry = archive.CreateEntry("manifest.json", CompressionLevel.Fastest);
            await using var manifest = manifestEntry.Open();
            await JsonSerializer.SerializeAsync(manifest, new
            {
                contract = "clipforge.editorial-preparation-batch",
                schemaVersion = 1,
                approvedByUser = true,
                purpose = string.IsNullOrWhiteSpace(request.Purpose) ? null : request.Purpose.Trim(),
                preparationMilliseconds = Math.Max(0, (long)Math.Round(timer.Elapsed.TotalMilliseconds)),
                projects = packages.Select(item => new { projectId = item.ProjectId, file = $"packages/{item.ProjectId:N}-{item.Package.FileName}" })
            }, cancellationToken: ct);
        }
        return new($"clipforge-editorial-batch-{DateTimeOffset.UtcNow:yyyyMMdd-HHmmss}.zip", buffer.ToArray(), packages.Count,
            Math.Max(0, (long)Math.Round(timer.Elapsed.TotalMilliseconds)));
    }
}
