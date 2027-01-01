using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Scheduling;
using ClipForge.Core.VerticalAds;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;

namespace ClipForge.Api.Services.VerticalAds;

/// <summary>
/// "Aplicar trilha": remixes an already rendered vertical ad with another licensed track through the Skill's
/// <c>music.py apply</c>, as a persisted <see cref="JobKinds.VerticalAdMusic"/> job. The app never re-renders frames;
/// the Skill remuxes the existing video with <c>-c:v copy</c>. Each output is a NEW numbered file next to the edit's
/// delivery; existing deliveries are never overwritten.
/// </summary>
public sealed partial class VerticalAdMusicService(
    IDbContextFactory<AppDbContext> dbFactory,
    VerticalAdWorkspaceStore store,
    VerticalAdTrackCatalogStore tracks,
    IVerticalAdMusicRunner runner,
    IConfiguration configuration,
    IOptions<VerticalAdOptions> options,
    TimeProvider clock,
    ILogger<VerticalAdMusicService> logger,
    MachineScheduler? machine = null)
{
    private RepositoryPathGuard Guard => store.Guard;

    public async Task<VerticalAdMusicJobPreview> PreviewAsync(string slug, VerticalAdMusicJobRequest input, CancellationToken ct)
    {
        var plan = await PrepareAsync(slug, input, ct);
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        await EnsureNoActiveJobForOutputAsync(db, plan.OutputRelativePath, ct);
        return new(true, plan.Loaded.Workspace.Slug, plan.Track, input.DropOn, plan.DropAt, plan.OutputName, plan.OutputRelativePath, plan.VideoSource,
            plan.DropOn.Text, plan.DropOn.Source);
    }

    /// <summary>
    /// Persists the job before the caller dispatches it. The same Idempotency-Key with the same body returns the
    /// original job (even after it finished and its output exists); with another body it is a 409.
    /// </summary>
    public async Task<VerticalAdMusicJobDto> EnqueueAsync(string slug, VerticalAdMusicJobRequest input, string key, CancellationToken ct)
    {
        if (!RequestIdentifier.IsIdentifier(key))
            throw new VerticalAdRequestException(StatusCodes.Status400BadRequest, "invalid_idempotency_key",
                "Informe um único Idempotency-Key válido de até 128 caracteres.");
        var fingerprint = Fingerprint(slug, input);
        // Replay before validation: once the job completed, its output exists and a fresh validation would answer 409.
        var replay = await FindReplayAsync(key, fingerprint, ct);
        if (replay is not null) return replay;

        var plan = await PrepareAsync(slug, input, ct);
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        await db.Database.OpenConnectionAsync(ct);
        // BEGIN IMMEDIATE serializes the key and output checks with the insert, across requests and API processes.
        await using var transaction = ((SqliteConnection)db.Database.GetDbConnection()).BeginTransaction(deferred: false);
        await db.Database.UseTransactionAsync(transaction, ct);
        var previous = await db.Set<VerticalAdMusicWork>().AsNoTracking().Include(row => row.Job)
            .SingleOrDefaultAsync(row => row.IdempotencyKey == key, ct);
        if (previous is not null)
            return previous.Fingerprint == fingerprint ? ToDto(previous) : throw IdempotencyConflict();
        await EnsureNoActiveJobForOutputAsync(db, plan.OutputRelativePath, ct);

        var job = Job.Create(JobKinds.VerticalAdMusic);
        job.CreatedAt = clock.GetUtcNow();
        var work = new VerticalAdMusicWork
        {
            JobId = job.Id,
            Slug = plan.Loaded.Workspace.Slug,
            EditRelativePath = Guard.ToRelative(plan.Loaded.Workspace.EditPath),
            WorkRelativePath = Guard.ToRelative(plan.Loaded.Workspace.WorkFolder),
            TrackId = plan.Track.Id,
            DropOn = input.DropOn,
            DropAt = plan.DropAt,
            OutputName = plan.OutputName,
            OutputRelativePath = plan.OutputRelativePath,
            IdempotencyKey = key,
            Fingerprint = fingerprint,
            CreatedAt = job.CreatedAt,
            Job = job,
        };
        db.Jobs.Add(job);
        db.Set<VerticalAdMusicWork>().Add(work);
        await db.SaveChangesAsync(ct);
        await transaction.CommitAsync(ct);
        return ToDto(work);
    }

    public async Task<IReadOnlyList<VerticalAdMusicJobDto>> ListAsync(string slug, CancellationToken ct)
    {
        var workspace = store.Find(slug);
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        var rows = await db.Set<VerticalAdMusicWork>().AsNoTracking().Include(row => row.Job)
            .Where(row => row.Slug == workspace.Slug).ToListAsync(ct);
        var waiting = rows.Any(row => row.Job.Status == JobStatus.Queued) ? JobWaitReasons.Read(machine) : null;
        return rows.OrderByDescending(row => row.CreatedAt).Select(row => ToDto(row) with
        {
            WaitReason = row.Job.Status == JobStatus.Queued ? waiting?.GetValueOrDefault(row.JobId) : null,
        }).ToArray();
    }

    /// <summary>Absolute path of a registered music output of this workspace (completed job, verified file).</summary>
    public async Task<string> ResolveOutputAsync(string slug, Guid jobId, CancellationToken ct)
    {
        var workspace = store.Find(slug);
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        var work = await db.Set<VerticalAdMusicWork>().AsNoTracking().Include(row => row.Job)
            .SingleOrDefaultAsync(row => row.JobId == jobId && row.Slug == workspace.Slug, ct);
        if (work?.OutputRegisteredAt is null || work.Job.Status != JobStatus.Completed
            || !Guard.TryResolve(work.OutputRelativePath, out var path) || !File.Exists(path))
            throw new VerticalAdRequestException(StatusCodes.Status404NotFound, "music_output_not_found",
                "Não há versão com trilha registrada para este job.");
        return path;
    }

    /// <summary>An ad is a folder of the Skill, and the name of the folder is its address here. Its title is inside the edit, which a list does not open.</summary>
    internal async Task<IReadOnlyDictionary<Guid, JobProject>> ProjectsAsync(AppDbContext db, IReadOnlyList<Job> jobs, CancellationToken ct)
    {
        var ids = jobs.Select(job => job.Id).ToArray();
        var works = await db.Set<VerticalAdMusicWork>().AsNoTracking().Where(work => ids.Contains(work.JobId)).Select(work => new { work.JobId, work.Slug }).ToListAsync(ct);
        var there = works.Select(work => work.Slug).Distinct().Where(slug => Directory.Exists(Path.Combine(store.WorkspaceRoot, slug))).ToHashSet();
        return works.Where(work => there.Contains(work.Slug)).ToDictionary(work => work.JobId, work => new JobProject("vertical_ad", work.Slug, work.Slug));
    }

    public async Task ProcessJobAsync(Guid jobId, CancellationToken ct)
    {
        VerticalAdMusicWork work;
        await using (var db = await dbFactory.CreateDbContextAsync(ct))
        {
            work = await db.Set<VerticalAdMusicWork>().AsNoTracking().Include(row => row.Job).SingleOrDefaultAsync(row => row.JobId == jobId, ct)
                ?? throw new InvalidOperationException("Dados do job de trilha não encontrados.");
        }
        // A crash after registration but before the queue marked the job completed: the result is already published.
        if (work.OutputRegisteredAt is not null) return;
        if (work.Job.Status != JobStatus.Running) throw new InvalidOperationException("O job de trilha já não está em execução.");
        // A crash between the final rename and the registration: the file is ours exactly when it has the hash and
        // size recorded before the rename. Checked before PrepareAsync, which would refuse the existing name.
        if (await TryCompletePendingPromotionAsync(work, ct)) return;

        // The workspace may have changed while the job waited: validate everything again against the stored request.
        var plan = await PrepareAsync(work.Slug, new(work.TrackId, work.DropOn, work.DropAt, work.OutputName), ct);
        if (!SamePath(Guard.ToRelative(plan.Loaded.Workspace.EditPath), work.EditRelativePath)
            || !SamePath(Guard.ToRelative(plan.Loaded.Workspace.WorkFolder), work.WorkRelativePath)
            || !SamePath(plan.OutputRelativePath, work.OutputRelativePath))
            throw new InvalidOperationException("O workspace mudou desde o pedido (edit, pasta de trabalho ou pasta de saída). Crie outro job.");

        var output = plan.OutputPath;
        var folder = Path.GetDirectoryName(output)!;
        // music.py refuses an existing OUT and writes through ".<stem>.partial.mp4". The job hands it a hidden name
        // unique to this job, so every intermediate file is provably ours and can be deleted on cancel or failure; the
        // visible "NNN - Título.mp4" appears only after the result was validated.
        var temporary = Path.Combine(folder, $".music-{jobId:N}.mp4");
        var partial = Path.Combine(folder, $"..music-{jobId:N}.partial.mp4");
        await DeleteOwnedAsync(temporary);
        await DeleteOwnedAsync(partial);
        var promoted = false;
        try
        {
            var invocation = BuildInvocation(plan, temporary);
            VerticalAdMusicRunResult result;
            await using (var pump = new ProgressPump(dbFactory, jobId))
                result = await runner.RunAsync(invocation, line =>
                {
                    if (TryParseProgress(line, out var percent)) pump.Report(percent);
                }, ct);
            if (result.ExitCode != 0)
                throw new InvalidOperationException($"music.py falhou (código {result.ExitCode}): {LastLines(result.StandardError)}");
            var report = ParseReport(result.StandardOutput, temporary, plan.Track.Id);
            ct.ThrowIfCancellationRequested();
            var file = new FileInfo(temporary);
            if (!file.Exists || file.Length == 0 || !Guard.TryResolve(file.FullName, out _) || file.LinkTarget is not null
                || !SameFullPath(file.DirectoryName!, folder))
                throw new InvalidOperationException("music.py não gerou o arquivo de saída esperado na pasta da entrega.");
            var sha256 = await HashAsync(temporary, ct);
            ct.ThrowIfCancellationRequested();

            // Pending promotion: hash, size and loudness are committed BEFORE the rename, with OutputRegisteredAt
            // still null. If the process dies after the rename, the resumed job recognizes its own file by them
            // (TryCompletePendingPromotionAsync) instead of failing with output_exists and orphaning the MP4.
            await using var db = await dbFactory.CreateDbContextAsync(CancellationToken.None);
            var row = await db.Set<VerticalAdMusicWork>().SingleAsync(item => item.JobId == jobId, CancellationToken.None);
            row.Lufs = report.Lufs;
            row.TruePeak = report.TruePeak;
            row.OutputSha256 = sha256;
            row.OutputBytes = file.Length;
            await db.SaveChangesAsync(CancellationToken.None);
            ct.ThrowIfCancellationRequested();

            // Publication point: from here on a late cancellation must not undo a finished, validated output.
            try { File.Move(temporary, output, overwrite: false); }
            catch (IOException error) when (File.Exists(output))
            {
                throw new InvalidOperationException("Outro arquivo ocupou o nome de saída durante o job; nada foi sobrescrito.", error);
            }
            promoted = true;
            row.OutputRegisteredAt = clock.GetUtcNow();
            await db.SaveChangesAsync(CancellationToken.None);
            logger.LogInformation("Trilha aplicada em {Slug}: {Output}", work.Slug, work.OutputRelativePath);
        }
        finally
        {
            if (!promoted)
            {
                await DeleteOwnedAsync(temporary);
                await DeleteOwnedAsync(partial);
            }
        }
    }

    /// <summary>
    /// Completes a promotion interrupted between <c>File.Move</c> and the registration. The final file is adopted only
    /// when its size and SHA-256 equal the ones committed before the rename; any other file at that name (or none) is
    /// left alone and the job continues through the normal path, which refuses an existing name.
    /// </summary>
    private async Task<bool> TryCompletePendingPromotionAsync(VerticalAdMusicWork work, CancellationToken ct)
    {
        if (work.OutputSha256 is null || work.OutputBytes is null || !Guard.TryResolve(work.OutputRelativePath, out var output))
            return false;
        var file = new FileInfo(output);
        if (!file.Exists || file.LinkTarget is not null || file.Length != work.OutputBytes
            || !string.Equals(await HashAsync(output, ct), work.OutputSha256, StringComparison.OrdinalIgnoreCase))
            return false;
        await using (var db = await dbFactory.CreateDbContextAsync(CancellationToken.None))
        {
            var row = await db.Set<VerticalAdMusicWork>().SingleAsync(item => item.JobId == work.JobId, CancellationToken.None);
            row.OutputRegisteredAt = clock.GetUtcNow();
            await db.SaveChangesAsync(CancellationToken.None);
        }
        var folder = Path.GetDirectoryName(output)!;
        await DeleteOwnedAsync(Path.Combine(folder, $".music-{work.JobId:N}.mp4"));
        await DeleteOwnedAsync(Path.Combine(folder, $"..music-{work.JobId:N}.partial.mp4"));
        logger.LogInformation("Promoção pendente da trilha concluída em {Slug}: {Output}", work.Slug, work.OutputRelativePath);
        return true;
    }

    /// <summary>Strict stdout progress protocol of the Skill: <c>PROGRESS n</c> with an integer 0..100.</summary>
    public static bool TryParseProgress(string line, out int percent)
    {
        percent = 0;
        var match = ProgressRegex().Match(line);
        return match.Success && int.TryParse(match.Groups[1].Value, NumberStyles.None, CultureInfo.InvariantCulture, out percent)
            && percent is >= 0 and <= 100;
    }

    private async Task<MusicPlan> PrepareAsync(string slug, VerticalAdMusicJobRequest input, CancellationToken ct)
    {
        var workspace = store.Find(slug);
        var loaded = await store.LoadEditAsync(workspace, ct);
        var edit = loaded.Edit;

        if (input.TrackId is not { Length: > 0 and <= 200 } trackId || !VerticalAdNames.IsPlainFileName(trackId))
            throw BadRequest("invalid_track_id", "Informe trackId com o id de uma faixa do catálogo.");
        var (catalog, _) = await tracks.LoadAsync(ct);
        var track = catalog.Find(trackId)
            ?? throw new VerticalAdRequestException(StatusCodes.Status404NotFound, "track_not_found", $"A faixa \"{trackId}\" não está no catálogo.");
        var trackDto = tracks.Describe(track);
        // Same gate as music.py: only music the user licensed goes into a delivery.
        if (!track.HasLicense)
            throw new VerticalAdRequestException(StatusCodes.Status422UnprocessableEntity, "track_unlicensed",
                $"A faixa \"{trackId}\" não tem nota de licença e não pode ser aplicada.");
        if (!trackDto.LicenseNoteExists)
            throw Conflict("license_note_missing", $"A nota de licença \"{track.LicenseNote}\" da faixa não está na pasta de trilhas.");
        if (!trackDto.FileExists)
            throw Conflict("track_file_missing", $"O arquivo \"{track.File}\" da faixa não está na pasta de trilhas.");

        var timeline = VerticalAdEditContract.ComputeTimeline(edit);
        // The app has to check the anchor that music.py will apply, so an unspoken choice follows the script's order.
        var chosen = input.DropOn is null
            ? VerticalAdDropAnchor.Choose(null, edit.Music?.DropOn, trackDto.DropOn, edit.Takes[^1].Id)
            : new VerticalAdDropAnchor(input.DropOn, VerticalAdDropAnchor.Request);
        var dropAnchor = chosen.Source switch
        {
            VerticalAdDropAnchor.Edit => edit.Music!.DropOn!,
            VerticalAdDropAnchor.LastTake => new VerticalAdAnchor(VerticalAdAnchorKind.TakeStart, chosen.Text, 0, TakeId: chosen.Text),
            _ => FitAnchor(chosen, edit, timeline),
        };
        if (input.DropAt is { } dropAt && (!double.IsFinite(dropAt) || dropAt < 0 || track.Duration is { } duration && dropAt >= duration))
            throw BadRequest("invalid_drop_at", "dropAt deve ser um segundo da faixa, maior ou igual a zero e antes do fim dela.");
        var nameError = VerticalAdNames.ValidateOutputName(input.OutputName);
        if (nameError is not null) throw BadRequest("invalid_output_name", nameError);

        // Anchors resolve against the word timings of the last build; music.py refuses to run without them.
        if (!File.Exists(workspace.TimingPath))
            throw Conflict("build_required", "Este anúncio ainda não foi renderizado (timing.js ausente). Rode o build antes de aplicar trilha.");
        var videoSource = await RequireInputsAsync(loaded, ct);
        if ((input.DropAt ?? track.DropAt) is { } effectiveDropAt)
            await EnsureDropAfterAnchorAsync(workspace, dropAnchor, effectiveDropAt, timeline, ct);

        if (!store.TryResolveOutput(workspace, edit, out var delivered)) throw RepositoryPathGuard.Outside();
        var outputPath = Guard.Resolve(Path.Combine(Path.GetDirectoryName(delivered)!, input.OutputName!));
        if (SameFullPath(outputPath, delivered) || File.Exists(outputPath))
            throw Conflict("output_exists", $"\"{input.OutputName}\" já existe na pasta da entrega. Escolha outro número ou título.");
        return new(loaded, trackDto, chosen, input.DropAt, input.OutputName!, outputPath, Guard.ToRelative(outputPath), videoSource);
    }

    /// <summary>
    /// Checks an anchor that was not written for this edit: the caller's or the track's. music.py stops when the track's
    /// anchor does not exist in the edit, so the app says it before the job instead of falling back to another place.
    /// </summary>
    private static VerticalAdAnchor FitAnchor(VerticalAdDropAnchor chosen, VerticalAdEdit edit, VerticalAdTimeline timeline)
    {
        var problem = VerticalAdAnchor.TryParse(chosen.Text, out var anchor, out var error)
            ? anchor!.ValidateAgainst(edit.Takes.ToDictionary(take => take.Id, StringComparer.Ordinal)) : error;
        if (problem is null && (anchor!.Kind == VerticalAdAnchorKind.EndCard && anchor.Offset > timeline.Total - timeline.EndCard
            || anchor.Kind == VerticalAdAnchorKind.Total && anchor.Offset > 0))
            problem = "A virada cairia depois do fim do vídeo.";
        if (problem is null) return anchor!;
        throw chosen.Source == VerticalAdDropAnchor.Request ? BadRequest("invalid_drop_on", problem)
            : BadRequest("track_anchor_unresolved", $"A virada desta faixa foi feita para outro ponto de vídeo. {problem} Escolha a âncora da virada para este anúncio.");
    }

    /// <summary>
    /// ad_sound.stage_music starts the track at <c>dropAt - anchor</c> and refuses a negative start minutes into the job.
    /// The anchor is resolved like music.py does, from the build's timing.js; if that artifact cannot be read the
    /// take start is used as a lower bound, which still catches every case it can prove.
    /// </summary>
    private async Task EnsureDropAfterAnchorAsync(VerticalAdWorkspace workspace, VerticalAdAnchor anchor, double dropAt,
        VerticalAdTimeline timeline, CancellationToken ct)
    {
        // Unreadable (not UTF-8, too large, locked) counts as illegible: the documented lower-bound fallback below.
        var (text, _) = await VerticalAdWorkspaceStore.TryReadTextAsync(Guard.Resolve(workspace.TimingPath), VerticalAdTimingContract.MaximumCharacters, ct);
        var timing = text is null ? null : VerticalAdTimingContract.Parse(text);
        double anchorTime;
        var exact = timing is { IsValid: true };
        if (exact)
        {
            anchorTime = VerticalAdTimingContract.Resolve(anchor, timing!.Value!, out var error)
                ?? throw Conflict("build_stale", error + " O edit.json mudou depois do último build; rode o build antes de aplicar trilha.");
        }
        else
        {
            logger.LogWarning("timing.js ilegível em {Work}; a âncora da trilha foi conferida só pelo início do trecho.", workspace.WorkFolder);
            anchorTime = VerticalAdEditContract.EarliestTime(anchor, timeline);
        }
        if (dropAt < anchorTime)
            throw BadRequest("drop_before_anchor", string.Create(CultureInfo.InvariantCulture,
                $"A virada da faixa ({dropAt:0.##} s) vem antes da âncora \"{anchor.Raw}\" ({(exact ? "" : "≥ ")}{anchorTime:0.##} s no vídeo): a faixa teria de começar antes do vídeo. Use um dropAt maior ou uma âncora mais cedo."));
    }

    /// <summary>Mirrors music.py's input rule: stems/ when the build wrote them, else the delivered MP4 + voice/sfx WAVs.</summary>
    private async Task<string> RequireInputsAsync(VerticalAdLoadedEdit loaded, CancellationToken ct)
    {
        var workspace = loaded.Workspace;
        var (stems, stemsError) = await store.LoadStemsAsync(workspace, ct);
        if (stemsError is not null)
            throw new VerticalAdRequestException(StatusCodes.Status422UnprocessableEntity, "invalid_stems", stemsError);
        string[] required = stems is not null
            ? [stems.Video, stems.Voice, stems.Sfx]
            : [loaded.Edit.Output, "voice.wav", "sfx.wav"];
        var missing = required.Select((value, index) => (value, index)).Where(item =>
        {
            var inside = stems is null && item.index == 0
                ? store.TryResolveOutput(workspace, loaded.Edit, out var path)
                : Guard.TryResolve(item.value, out path, workspace.WorkFolder);
            return !inside || !File.Exists(path);
        }).Select(item => item.value).ToArray();
        if (missing.Length > 0)
            throw Conflict("music_inputs_missing", $"Faltam arquivos do render para remixar: {string.Join(", ", missing)}.");
        return stems is not null ? "stems" : "delivered";
    }

    private VerticalAdMusicInvocation BuildInvocation(MusicPlan plan, string temporaryOutput)
    {
        var script = Guard.Resolve(Path.Combine(store.ProgramRoot, "scripts", "trilha", "music.py"));
        if (!File.Exists(script)) throw new InvalidOperationException("verticalad/scripts/trilha/music.py não foi encontrado.");
        // "--opt=value" keeps values that start with "-" (a take id may) from being parsed as options by argparse.
        var arguments = new List<string>
        {
            script, "apply", plan.Loaded.Workspace.EditPath,
            "--work=" + plan.Loaded.Workspace.WorkFolder,
            "--track=" + plan.Track.Id,
            "--dir=" + tracks.CatalogFolder,
            "--output=" + temporaryOutput,
            "--json",
        };
        // A default stays unspoken, so apply.json records who really chose the anchor (dropOnFrom).
        if (plan.DropOn.Source == VerticalAdDropAnchor.Request) arguments.Add("--drop-on=" + plan.DropOn.Text);
        if (plan.DropAt is { } dropAt) arguments.Add("--drop-at=" + dropAt.ToString("R", CultureInfo.InvariantCulture));
        var timeout = TimeSpan.FromMinutes(Math.Clamp(options.Value.MusicTimeoutMinutes, 1, 240));
        return new(PythonExecutable(), arguments, Guard.Root, timeout);
    }

    private string PythonExecutable()
    {
        var configured = configuration["Worker:PythonExecutable"] ?? "python";
        return Path.IsPathRooted(configured) || !(configured.Contains('/') || configured.Contains('\\'))
            ? configured
            : Path.GetFullPath(Path.Combine(Guard.Root, configured));
    }

    /// <summary>
    /// stdout is untrusted process output. The last non-progress line must be the JSON object of <c>--json</c>, its
    /// output must be exactly the path the job requested, and the loudness values must be finite and plausible.
    /// </summary>
    private MusicReport ParseReport(IReadOnlyList<string> lines, string expectedOutput, string trackId)
    {
        var last = lines.LastOrDefault(line => !string.IsNullOrWhiteSpace(line) && !line.StartsWith("PROGRESS ", StringComparison.Ordinal));
        if (last is null || !last.TrimStart().StartsWith('{'))
            throw new InvalidOperationException("music.py não devolveu o resultado JSON esperado.");
        try
        {
            using var document = JsonDocument.Parse(last);
            var root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object
                || !root.TryGetProperty("output", out var output) || output.ValueKind != JsonValueKind.String
                || !root.TryGetProperty("lufs", out var lufs) || !lufs.TryGetDouble(out var lufsValue) || !double.IsFinite(lufsValue)
                || !root.TryGetProperty("truePeak", out var peak) || !peak.TryGetDouble(out var peakValue) || !double.IsFinite(peakValue))
                throw new InvalidOperationException("O resultado do music.py não tem output, lufs e truePeak válidos.");
            if (!SameFullPath(Path.GetFullPath(output.GetString()!), expectedOutput))
                throw new InvalidOperationException("music.py informou um arquivo de saída diferente do solicitado.");
            if (root.TryGetProperty("trackId", out var reportedTrack) && reportedTrack.ValueKind == JsonValueKind.String
                && reportedTrack.GetString() != trackId)
                throw new InvalidOperationException("music.py aplicou uma faixa diferente da solicitada.");
            if (lufsValue is < -70 or > 0 || peakValue is < -70 or > 0)
                throw new InvalidOperationException("Loudness informado pelo music.py fora do intervalo plausível.");
            return new(lufsValue, peakValue);
        }
        catch (JsonException)
        {
            throw new InvalidOperationException("music.py devolveu um JSON inválido.");
        }
        catch (ArgumentException)
        {
            throw new InvalidOperationException("music.py devolveu um caminho de saída inválido.");
        }
    }

    private async Task<VerticalAdMusicJobDto?> FindReplayAsync(string key, string fingerprint, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        var previous = await db.Set<VerticalAdMusicWork>().AsNoTracking().Include(row => row.Job)
            .SingleOrDefaultAsync(row => row.IdempotencyKey == key, ct);
        if (previous is null) return null;
        return previous.Fingerprint == fingerprint ? ToDto(previous) : throw IdempotencyConflict();
    }

    /// <summary>Two queued jobs for the same new file would race for the name; the second request is refused up front.</summary>
    private static async Task EnsureNoActiveJobForOutputAsync(AppDbContext db, string outputRelativePath, CancellationToken ct)
    {
        var active = await db.Set<VerticalAdMusicWork>().AsNoTracking()
            .Where(row => row.Job.Status == JobStatus.Queued || row.Job.Status == JobStatus.Running)
            .Select(row => row.OutputRelativePath).ToListAsync(ct);
        if (active.Any(path => SamePath(path, outputRelativePath)))
            throw Conflict("output_in_progress", "Já existe um job ativo gerando este arquivo de saída.");
    }

    private VerticalAdMusicJobDto ToDto(VerticalAdMusicWork work)
    {
        VerticalAdMusicOutputDto? output = null;
        if (work.OutputRegisteredAt is { } registeredAt)
        {
            var exists = Guard.TryResolve(work.OutputRelativePath, out var path) && File.Exists(path);
            output = new(work.OutputRelativePath, exists, work.Lufs, work.TruePeak, work.OutputSha256, work.OutputBytes, registeredAt,
                $"/api/vertical-ads/{Uri.EscapeDataString(work.Slug)}/video?output={work.JobId}");
        }
        var job = work.Job;
        return new(work.JobId, work.Slug, job.Status, job.Progress, job.ErrorMessage, work.TrackId, work.DropOn, work.DropAt, work.OutputName,
            work.OutputRelativePath, output, work.CreatedAt, job.StartedAt, job.CompletedAt);
    }

    private static string Fingerprint(string slug, VerticalAdMusicJobRequest input)
    {
        var canonical = JsonSerializer.SerializeToUtf8Bytes(new
        {
            version = 1,
            slug = slug.ToLowerInvariant(),
            input.TrackId,
            input.DropOn,
            dropAt = input.DropAt?.ToString("R", CultureInfo.InvariantCulture),
            input.OutputName,
        });
        return Convert.ToHexStringLower(SHA256.HashData(canonical));
    }

    private static async Task<string> HashAsync(string path, CancellationToken ct)
    {
        await using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 16, FileOptions.Asynchronous);
        return Convert.ToHexStringLower(await SHA256.HashDataAsync(stream, ct));
    }

    /// <summary>Deletes a job-owned intermediate. FFmpeg may hold it for a moment after the tree was killed, so retry briefly.</summary>
    private async Task DeleteOwnedAsync(string path)
    {
        for (var attempt = 0; attempt < 20; attempt++)
        {
            try
            {
                if (File.Exists(path)) File.Delete(path);
                return;
            }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException)
            {
                if (attempt == 19)
                {
                    logger.LogWarning(error, "Não foi possível remover o arquivo parcial {Path}", path);
                    return;
                }
                await Task.Delay(250);
            }
        }
    }

    private static string LastLines(string text) =>
        string.Join(" | ", text.Split('\n', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries).TakeLast(4));

    private static bool SamePath(string left, string right) =>
        string.Equals(left.Replace('\\', '/'), right.Replace('\\', '/'), StringComparison.OrdinalIgnoreCase);

    private static bool SameFullPath(string left, string right) =>
        string.Equals(Path.TrimEndingDirectorySeparator(Path.GetFullPath(left)), Path.TrimEndingDirectorySeparator(Path.GetFullPath(right)),
            OperatingSystem.IsWindows() ? StringComparison.OrdinalIgnoreCase : StringComparison.Ordinal);

    private static VerticalAdRequestException BadRequest(string code, string message) => new(StatusCodes.Status400BadRequest, code, message);
    private static VerticalAdRequestException Conflict(string code, string message) => new(StatusCodes.Status409Conflict, code, message);
    private static VerticalAdRequestException IdempotencyConflict() =>
        Conflict("idempotency_conflict", "O Idempotency-Key já foi usado com outro pedido de trilha.");

    [GeneratedRegex(@"^PROGRESS (\d{1,3})\s*$", RegexOptions.CultureInvariant)]
    private static partial Regex ProgressRegex();

    private sealed record MusicPlan(
        VerticalAdLoadedEdit Loaded,
        VerticalAdTrackDto Track,
        VerticalAdDropAnchor DropOn,
        double? DropAt,
        string OutputName,
        string OutputPath,
        string OutputRelativePath,
        string VideoSource);

    private sealed record MusicReport(double Lufs, double TruePeak);

    /// <summary>
    /// Forwards stdout progress to the Job row without blocking the pipe reader: the reader only stores the latest
    /// value; a background loop writes it. Values only grow and stay within 5..98 (100 is set by the queue on success).
    /// </summary>
    private sealed class ProgressPump : IAsyncDisposable
    {
        private readonly IDbContextFactory<AppDbContext> factory;
        private readonly Guid jobId;
        private readonly CancellationTokenSource stop = new();
        private readonly Task loop;
        private int latest = -1;
        private int written = -1;

        public ProgressPump(IDbContextFactory<AppDbContext> factory, Guid jobId)
        {
            this.factory = factory;
            this.jobId = jobId;
            loop = Task.Run(RunAsync);
        }

        public void Report(int percent)
        {
            var value = Math.Clamp(5 + (int)Math.Round(percent * 0.93), 5, 98);
            int current;
            do current = Volatile.Read(ref latest);
            while (value > current && Interlocked.CompareExchange(ref latest, value, current) != current);
        }

        public async ValueTask DisposeAsync()
        {
            stop.Cancel();
            try { await loop; } catch (OperationCanceledException) { }
            await FlushAsync();
            stop.Dispose();
        }

        private async Task RunAsync()
        {
            while (!stop.IsCancellationRequested)
            {
                try { await Task.Delay(200, stop.Token); }
                catch (OperationCanceledException) { return; }
                await FlushAsync();
            }
        }

        private async Task FlushAsync()
        {
            var value = Volatile.Read(ref latest);
            if (value <= written) return;
            try
            {
                await using var db = await factory.CreateDbContextAsync();
                await db.Jobs.Where(row => row.Id == jobId && row.Status == JobStatus.Running && row.Progress < value)
                    .ExecuteUpdateAsync(setter => setter.SetProperty(row => row.Progress, value));
                written = value;
            }
            catch (Exception error) when (error is DbUpdateException or SqliteException or InvalidOperationException)
            {
                // Progress is advisory; a busy database must not fail the remix. The next tick retries.
            }
        }
    }
}
