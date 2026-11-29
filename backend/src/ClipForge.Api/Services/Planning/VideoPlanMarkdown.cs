using System.Globalization;
using System.Text;

namespace ClipForge.Api.Services.Planning;

internal static class VideoPlanMarkdown
{
    internal static string Write(VideoPlanDetail plan)
    {
        var current = plan.CurrentRevision;
        var doc = current.Document;
        var text = new StringBuilder();
        Line("# Pauta de vídeo");
        Line();
        Identifier("ID da pauta", plan.Id);
        Line($"- **Revisão atual** {current.Number} ({current.Id:D})");
        Field("Atualizada em", plan.UpdatedAt.ToString("O"));
        Field("Título", doc.Title);
        Field("Tema", doc.Theme);
        Field("Estado", plan.Status);
        Field("Série", doc.Series);
        Field("Prioridade", doc.Priority);
        Field("Data-alvo", doc.TargetDate?.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture));
        Field("Público", doc.Audience);
        Field("Formato", doc.Format);
        Field("Idioma pretendido", doc.Language);
        Field("Duração estimada em segundos", doc.TargetDurationSeconds);
        Field("Responsável", doc.Owner);
        Identifier("Oportunidade vinculada", doc.OpportunityId);
        Field("Decisão sobre o tema", current.ThemeReview?.Decision);
        Identifier("Produção vinculada", plan.Link?.ProductionProjectId);
        Identifier("Revisão encaminhada", plan.Link?.RevisionId);
        Block("Objetivo", doc.Objective);
        Block("Sinopse", doc.Synopsis);
        Block("Roteiro de trabalho", doc.Script);
        Block("Notas", doc.Notes);
        if (doc.Materials is { Count: > 0 })
        {
            Line();
            Line("## Materiais");
            foreach (var material in doc.Materials)
            {
                Line();
                Line($"### {Inline(material.Title!)}");
                Identifier("ID", material.Id);
                Field("Tipo", material.Kind);
                Field("Referência", material.Reference);
                Field("Origem", material.Source);
                Field("Licença", material.License);
                Field("Autorização", material.Authorization);
                if (material.NeedsReview)
                    Line("- **Proveniência ou autorização a conferir**");
                Block("Descrição", material.Description, "####");
            }
        }

        if (doc.Checklist is { Count: > 0 })
        {
            Line();
            Line("## Checklist");
            foreach (var item in doc.Checklist)
                Line($"- [{(item.Done ? "x" : " ")}] {Inline(item.Label!)} ({item.Id:D})");
        }

        if (plan.HandoffBlockers.Count > 0)
        {
            Line();
            Line("## Pendências do encaminhamento");
            foreach (var blocker in plan.HandoffBlockers)
                Line($"- {blocker}");
        }

        Line();
        Line("## Histórico de revisões");
        foreach (var revision in plan.Revisions)
            Line($"- Revisão {revision.Number} ({revision.Id:D}) · {revision.CreatedAt:O}"
                + (revision.ThemeReview is null ? "" : $" · {revision.ThemeReview.Decision}"));
        return text.ToString();

        void Line(string value = "") => text.Append(value).Append('\n');
        void Field(string label, object? value)
        {
            if (value is not null)
                Line($"- **{label}** {Inline(value.ToString()!)}");
        }

        void Identifier(string label, Guid? id)
        {
            if (id is not null)
                Line($"- **{label}** {id:D}");
        }

        void Block(string label, string? value, string heading = "##")
        {
            if (value is null)
                return;
            Line();
            Line($"{heading} {label}");
            Line();
            // Indent content as a literal block so markup inside a reference or a script stays content.
            foreach (var row in value.ReplaceLineEndings("\n").Split('\n'))
                Line($"    {row}");
        }
    }

    private static string Inline(string value)
    {
        const string markup = "\\\u0060*_{}[]<>()#+-.!|";
        var escaped = new StringBuilder(value.Length);
        foreach (var character in value)
        {
            if (markup.Contains(character))
                escaped.Append('\\');
            escaped.Append(character);
        }
        return escaped.ToString();
    }
}
