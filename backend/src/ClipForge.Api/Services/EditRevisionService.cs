using System.Collections.Concurrent;
using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

public sealed record EditLayout(
    double Scale = 1,
    double PositionX = 0,
    double PositionY = 0,
    double CropX = 0,
    double CropY = 0,
    double CropWidth = 1,
    double CropHeight = 1);
public sealed record EditAudio(double Volume = 1, double FadeInSeconds = 0, double FadeOutSeconds = 0);
/// <param name="WordTimes">The person changed the text and wants each word to keep the time it was spoken at. Without it, a
/// changed cue is lit as a whole, which is how every cue saved before this field renders.</param>
public sealed record EditCaptionCue(string Id, double StartSeconds, double EndSeconds, string Text,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] bool? WordTimes = null);
public sealed record EditCaptions(bool Enabled, IReadOnlyList<EditCaptionCue> Cues,
    string Style = CaptionStyles.Karaoke, CaptionStyleOptions? StyleOptions = null);
public sealed record EditDocument(
    int SchemaVersion,
    double StartSeconds,
    double EndSeconds,
    EditLayout Layout,
    EditAudio Audio,
    EditCaptions Captions,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] ClipAppearance? Appearance = null);
public sealed record EditRevisionDto(
    Guid? Id,
    Guid ClipId,
    Guid? ParentRevisionId,
    int RevisionNumber,
    bool IsCurrent,
    EditDocument Document,
    DateTimeOffset? CreatedAt,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<string>? Warnings = null);
public sealed record CreateEditRevisionRequest(Guid? ExpectedCurrentRevisionId, EditDocument Document);
public sealed record SelectEditRevisionRequest(Guid RevisionId, Guid? ExpectedCurrentRevisionId);

public sealed class EditRevisionService(IDbContextFactory<AppDbContext> factory)
{
    public const int DocumentSchemaVersion = 1;
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);
    private readonly ConcurrentDictionary<Guid, SemaphoreSlim> _locks = new();

    public async Task<EditRevisionDto> GetCurrentAsync(Guid clipId, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var clip = await db.Clips.AsNoTracking().Include(item => item.Project)
            .Include(item => item.CurrentEditRevision)
            .FirstOrDefaultAsync(item => item.Id == clipId, ct)
            ?? throw new KeyNotFoundException("Corte não encontrado.");
        if (clip.CurrentEditRevision is not null)
            return ToDto(clip.CurrentEditRevision, true);
        var initial = await BuildDefaultDocumentAsync(clip, ct);
        return new(null, clip.Id, null, 0, true, initial, null, Warnings(initial));
    }

    public async Task<IReadOnlyList<EditRevisionDto>> GetHistoryAsync(Guid clipId, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var current = await db.Clips.AsNoTracking().Where(item => item.Id == clipId)
            .Select(item => new { Exists = true, item.CurrentEditRevisionId }).FirstOrDefaultAsync(ct);
        if (current is null) throw new KeyNotFoundException("Corte não encontrado.");
        return (await db.EditRevisions.AsNoTracking().Where(item => item.ClipId == clipId)
                .OrderBy(item => item.RevisionNumber).ToListAsync(ct))
            .Select(item => ToDto(item, item.Id == current.CurrentEditRevisionId)).ToArray();
    }

    public async Task<EditRevisionDto> CreateAsync(
        Guid clipId,
        CreateEditRevisionRequest request,
        CancellationToken ct,
        string client = EditorActivityService.ApiClient)
    {
        var gate = _locks.GetOrAdd(clipId, _ => new SemaphoreSlim(1, 1));
        await gate.WaitAsync(ct);
        try
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var clip = await db.Clips.Include(item => item.Project).FirstOrDefaultAsync(item => item.Id == clipId, ct)
                ?? throw new KeyNotFoundException("Corte não encontrado.");
            if (clip.CurrentEditRevisionId != request.ExpectedCurrentRevisionId)
                throw new InvalidOperationException("O documento de edição mudou. Recarregue antes de salvar uma nova revisão.");
            Validate(request.Document, clip.Project.DurationSeconds);
            var revisionNumber = (await db.EditRevisions.Where(item => item.ClipId == clipId)
                .Select(item => (int?)item.RevisionNumber).MaxAsync(ct) ?? 0) + 1;
            var revision = new EditRevision
            {
                Id = Guid.NewGuid(),
                ClipId = clipId,
                ParentRevisionId = clip.CurrentEditRevisionId,
                RevisionNumber = revisionNumber,
                DocumentSchemaVersion = request.Document.SchemaVersion,
                DocumentJson = JsonSerializer.Serialize(request.Document, JsonOptions),
                Client = client
            };
            db.EditRevisions.Add(revision);
            clip.CurrentEditRevisionId = revision.Id;
            InvalidateRender(clip);
            await db.SaveChangesAsync(ct);
            return ToDto(revision, true);
        }
        finally { gate.Release(); }
    }

    public async Task<EditRevisionDto> SelectAsync(
        Guid clipId,
        SelectEditRevisionRequest request,
        CancellationToken ct)
    {
        var gate = _locks.GetOrAdd(clipId, _ => new SemaphoreSlim(1, 1));
        await gate.WaitAsync(ct);
        try
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var clip = await db.Clips.FirstOrDefaultAsync(item => item.Id == clipId, ct)
                ?? throw new KeyNotFoundException("Corte não encontrado.");
            if (clip.CurrentEditRevisionId != request.ExpectedCurrentRevisionId)
                throw new InvalidOperationException("A revisão atual mudou. Recarregue o histórico antes de desfazer ou refazer.");
            var revision = await db.EditRevisions.AsNoTracking()
                .FirstOrDefaultAsync(item => item.Id == request.RevisionId && item.ClipId == clipId, ct)
                ?? throw new KeyNotFoundException("Revisão de edição não encontrada.");
            clip.CurrentEditRevisionId = revision.Id;
            InvalidateRender(clip);
            await db.SaveChangesAsync(ct);
            return ToDto(revision, true);
        }
        finally { gate.Release(); }
    }

    public static EditDocument Parse(EditRevision revision)
    {
        try
        {
            return JsonSerializer.Deserialize<EditDocument>(revision.DocumentJson, JsonOptions)
                ?? throw new InvalidOperationException("O documento de edição está vazio.");
        }
        catch (JsonException exception)
        {
            throw new InvalidOperationException("O documento de edição persistido é inválido.", exception);
        }
    }

    public static void Validate(EditDocument document, double projectDuration)
    {
        if (document.SchemaVersion != DocumentSchemaVersion)
            throw new ArgumentException("A versão do documento de edição não é suportada.");
        var intervalError = ProjectValidation.ValidateInterval(document.StartSeconds, document.EndSeconds, projectDuration);
        if (intervalError is not null) throw new ArgumentException(intervalError);
        if (document.Layout.Scale is < 0.5 or > 3)
            throw new ArgumentException("A escala deve ficar entre 0,5 e 3.");
        if (document.Layout.PositionX is < -1 or > 1 || document.Layout.PositionY is < -1 or > 1)
            throw new ArgumentException("A posição deve ficar entre -1 e 1 em cada eixo.");
        if (document.Layout.CropX is < 0 or > 1 || document.Layout.CropY is < 0 or > 1 ||
            document.Layout.CropWidth is < 0.1 or > 1 || document.Layout.CropHeight is < 0.1 or > 1 ||
            document.Layout.CropX + document.Layout.CropWidth > 1.000001 ||
            document.Layout.CropY + document.Layout.CropHeight > 1.000001)
            throw new ArgumentException("O crop normalizado deve permanecer dentro do quadro e manter ao menos 10% em cada eixo.");
        ClipAppearance.Validate(document.Appearance);
        if (document.Audio.Volume is < 0 or > 2)
            throw new ArgumentException("O volume deve ficar entre 0 e 2.");
        var duration = document.EndSeconds - document.StartSeconds;
        if (document.Audio.FadeInSeconds is < 0 || document.Audio.FadeOutSeconds is < 0 ||
            document.Audio.FadeInSeconds + document.Audio.FadeOutSeconds > duration)
            throw new ArgumentException("Os fades não podem ser negativos nem ultrapassar juntos a duração do corte.");
        var ids = new HashSet<string>(StringComparer.Ordinal);
        var captionStyle = CaptionStyles.Normalize(document.Captions.Style);
        CaptionStyles.NormalizeOptions(captionStyle, document.Captions.StyleOptions);
        foreach (var cue in document.Captions.Cues)
        {
            if (string.IsNullOrWhiteSpace(cue.Id) || !ids.Add(cue.Id))
                throw new ArgumentException("Cada cue de legenda precisa de um identificador único.");
            if (cue.StartSeconds < 0 || cue.EndSeconds <= cue.StartSeconds || cue.EndSeconds > duration + 0.001)
                throw new ArgumentException("Os cues de legenda devem ficar dentro do corte e ter duração positiva.");
            if (string.IsNullOrWhiteSpace(cue.Text) || cue.Text.Length > 500)
                throw new ArgumentException("Cada cue precisa de texto com até 500 caracteres.");
        }
    }

    private static EditRevisionDto ToDto(EditRevision revision, bool current) => new(
        revision.Id,
        revision.ClipId,
        revision.ParentRevisionId,
        revision.RevisionNumber,
        current,
        Parse(revision),
        revision.CreatedAt,
        Warnings(Parse(revision)));

    private static string[]? Warnings(EditDocument document) => SequenceTextWarnings.MissingFont(document) is { } missing ? [missing] : null;

    private static void InvalidateRender(Clip clip)
    {
        clip.OutputPath = null;
        clip.Status = "draft";
        clip.ErrorMessage = null;
    }

    private static async Task<EditDocument> BuildDefaultDocumentAsync(Clip clip, CancellationToken ct)
    {
        IReadOnlyList<EditCaptionCue> cues = [];
        if (clip.SubtitlesEnabled && clip.Project.TranscriptJsonPath is { } transcriptPath && File.Exists(transcriptPath))
        {
            var captions = await TranscriptService.CreateClipCaptionsAsync(
                transcriptPath, clip.StartSeconds, clip.EndSeconds, ct);
            cues = captions.Select((caption, index) => new EditCaptionCue(
                $"cue-{index + 1}", caption.Start, caption.End, caption.Text)).ToArray();
        }
        return new(
            DocumentSchemaVersion,
            clip.StartSeconds,
            clip.EndSeconds,
            new(),
            new(),
            new(clip.SubtitlesEnabled, cues, clip.CaptionStyle, CaptionStyles.ParseOptions(clip.CaptionStyleOptionsJson)),
            ClipAppearance.Parse(clip.AppearanceJson));
    }
}
