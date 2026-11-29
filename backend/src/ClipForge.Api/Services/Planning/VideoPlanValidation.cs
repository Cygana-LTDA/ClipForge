using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;
using ClipForge.Api.Services.Production;

namespace ClipForge.Api.Services.Planning;

internal static partial class VideoPlanValidation
{
    internal const string Idea = "idea";
    internal const string Planning = "planning";
    internal const string Ready = "ready_for_review";
    internal const string InProduction = "in_production";
    internal const string Archived = "archived";
    internal const string Approved = "approved";
    internal const string Rejected = "rejected";

    internal static VideoPlanDocument Document(VideoPlanDocument? input)
    {
        if (input is null)
            throw BadRequest("invalid_document", "Informe o documento de planejamento.");

        Text(input.Title, 160, "title", required: true);
        Text(input.Theme, 400, "theme", required: true);
        Text(input.Objective, 1000, "objective", multiline: true);
        Text(input.Audience, 400, "audience");
        Text(input.Series, 120, "series");
        Text(input.Owner, 120, "owner");
        Text(input.Synopsis, 4000, "synopsis", multiline: true);
        Text(input.Script, 65536, "script", multiline: true);
        Text(input.Notes, 16384, "notes", multiline: true);
        if (input.Status is not (null or Idea or Planning or Ready or Archived))
            throw BadRequest("invalid_document", "O estado da pauta deve ser idea, planning, ready_for_review ou archived.");
        if (input.Priority is not (null or "low" or "normal" or "high"))
            throw BadRequest("invalid_document", "A prioridade deve ser low, normal ou high.");
        if (input.Format is not (null or "16:9" or "9:16" or "1:1" or "4:5"))
            throw BadRequest("invalid_document", "O formato deve ser 16:9, 9:16, 1:1 ou 4:5.");
        if (input.Language is { } language && (language.Length > 35 || !LanguageTag().IsMatch(language)))
            throw BadRequest("invalid_document", "O idioma deve ser um código como en ou pt-BR.");
        if (input.TargetDurationSeconds is < 1 or > 86400)
            throw BadRequest("invalid_document", "A duração estimada deve estar entre 1 e 86400 segundos.");
        if (input.OpportunityId == Guid.Empty)
            throw BadRequest("invalid_opportunity", "Informe um ID válido para a oportunidade vinculada.");

        var materials = input.Materials?.ToArray() ?? [];
        var checklist = input.Checklist?.ToArray() ?? [];
        if (materials.Length > 100 || checklist.Length > 100)
            throw BadRequest("invalid_document", "A pauta aceita até 100 materiais e 100 itens de checklist.");

        var materialIds = new HashSet<Guid>();
        foreach (var item in materials)
        {
            if (item is null || item.Id == Guid.Empty || !materialIds.Add(item.Id))
                throw BadRequest("invalid_material", "Cada material deve ter um ID válido e único.");
            Text(item.Title, 160, "materials.title", required: true);
            Text(item.Description, 2000, "materials.description", multiline: true);
            Text(item.Reference, 2048, "materials.reference");
            Text(item.Source, 500, "materials.source");
            Text(item.License, 500, "materials.license");
            Text(item.Authorization, 500, "materials.authorization");
            if (item.Kind is not ("link" or "research" or "text" or "visual_reference" or "local_file" or "b_roll"))
                throw BadRequest("invalid_material", "Informe um tipo de material reconhecido.");
            if (item.Kind == "local_file" && item.Reference is null)
                throw BadRequest("invalid_material", "Informe o caminho de referência para o arquivo local.");
            if (item.Kind == "link" && (!Uri.TryCreate(item.Reference, UriKind.Absolute, out var uri)
                || uri.Scheme is not ("http" or "https") || uri.UserInfo.Length > 0 || uri.Host.Length == 0))
                throw BadRequest("invalid_material", "Informe uma URL HTTP(S) sem credenciais no material do tipo link.");
        }

        var checklistIds = new HashSet<Guid>();
        foreach (var item in checklist)
        {
            if (item is null || item.Id == Guid.Empty || !checklistIds.Add(item.Id))
                throw BadRequest("invalid_checklist", "Cada pendência deve ter um ID válido e único.");
            Text(item.Label, 500, "checklist.label", required: true);
        }

        return input with { Status = input.Status ?? Idea, Materials = materials, Checklist = checklist };
    }

    internal static void ExpectedRevision(Guid id)
    {
        if (id == Guid.Empty)
            throw BadRequest("invalid_revision", "Informe a revisão atual em expectedRevisionId.");
    }

    internal static void ReviewInput(string? decision, string? reason)
    {
        if (decision is not (Approved or Rejected))
            throw BadRequest("invalid_decision", "Informe a decisão approved ou rejected.");
        Text(reason, 1000, "reason", multiline: true);
    }

    internal static void Human(ProductionActor? actor)
    {
        ProductionProjectService.ValidateActor(actor);
        if (actor?.IsAgent == true)
            throw new ProductionRequestException(StatusCodes.Status403Forbidden, "human_review_required",
                "Somente uma pessoa pode registrar a decisão ou confirmar o encaminhamento.");
    }

    internal static void Filters(string? q, string? status, string? series, DateOnly? targetFrom, DateOnly? targetTo)
    {
        Text(q, 400, "q");
        Text(series, 120, "series");
        if (status is not (null or Idea or Planning or Ready or InProduction or Archived) || targetFrom > targetTo)
            throw BadRequest("invalid_filter", "Informe um estado reconhecido e um intervalo de datas em ordem.");
    }

    private static void Text(string? value, int limit, string field, bool required = false, bool multiline = false)
    {
        if (value is null && !required)
            return;
        if (string.IsNullOrWhiteSpace(value) || value.Length > limit || value.Any(ch => char.IsControl(ch)
            && !(multiline && ch is '\r' or '\n' or '\t')))
            throw BadRequest("invalid_document", $"O campo {field} deve ter de 1 a {limit} caracteres válidos.");
    }

    internal static string SearchKey(string value)
    {
        var normalized = value.Normalize(NormalizationForm.FormD);
        return string.Concat(normalized.Where(character => CharUnicodeInfo.GetUnicodeCategory(character)
            != UnicodeCategory.NonSpacingMark)).ToLowerInvariant();
    }

    internal static ProductionRequestException BadRequest(string code, string message) =>
        new(StatusCodes.Status400BadRequest, code, message);

    internal static ProductionRequestException NotFound(string code, string message) =>
        new(StatusCodes.Status404NotFound, code, message);

    internal static ProductionRequestException Conflict(string code, string message) =>
        new(StatusCodes.Status409Conflict, code, message);

    [GeneratedRegex(@"\A[a-zA-Z]{2,3}(?:-[a-zA-Z0-9]{2,8})*\z", RegexOptions.CultureInvariant)]
    private static partial Regex LanguageTag();
}
