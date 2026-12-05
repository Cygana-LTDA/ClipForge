
using System.Text;

namespace ClipForge.Api.Services.Radar;

internal static class RadarReport
{
    internal static string Build(RadarResearch run)
    {
        var sourceById = run.Evidence.ToDictionary(evidence => evidence.Id);
        var report = new StringBuilder()
            .AppendLine($"# Radar de Conteúdo — {Mode(run.Mode)}")
            .AppendLine()
            .AppendLine($"Pesquisa de {run.ResearchedAt:dd/MM/yyyy HH:mm zzz} · {run.Region} · {run.Language}")
            .AppendLine()
            .AppendLine(run.Scope)
            .AppendLine()
            .AppendLine("## Recomendações")
            .AppendLine()
            .AppendLine(run.Summary)
            .AppendLine();

        foreach (var idea in run.Ideas.OrderByDescending(idea => idea.Score.Total))
        {
            var score = idea.Score;
            report.AppendLine($"### {idea.Theme} — {score.Total}/100")
                .AppendLine()
                .AppendLine($"- **Prioridade** {Level(RadarContract.Priority(score.Total))}")
                .AppendLine($"- **Público** {idea.Audience}")
                .AppendLine($"- **Ideia** {idea.VideoIdea}")
                .AppendLine($"- **Título** {idea.Title}")
                .AppendLine($"- **Gancho** {idea.Hook}")
                .AppendLine($"- **Formato** {idea.Format}")
                .AppendLine($"- **Dificuldade** {Level(idea.Difficulty)}")
                .AppendLine($"- **Urgência** {Urgency(idea.Urgency)}")
                .AppendLine($"- **Nota editorial** Demanda {score.Demand}/30 · Momento {score.Momentum}/25 · Aderência {score.Fit}/20 · Diferenciação {score.Differentiation}/15 · Viabilidade {score.Feasibility}/10")
                .AppendLine($"- **Justificativa** {idea.Rationale}");
            if (idea.Thumbnail is not null) report.AppendLine($"- **Thumbnail** {idea.Thumbnail}");
            foreach (var id in idea.EvidenceIds)
            {
                var source = sourceById[id];
                report.AppendLine($"- **Evidência** {Platform(source.Platform)} ({source.Window}) — {source.Observed} [Fonte]({source.Url})");
                if (source.Limitation is not null) report.AppendLine($"  - {source.Limitation}");
            }
            if (idea.Script is not null)
                report.AppendLine($"- [Roteiro](../roteiros/roteiro-{idea.Key}.md)");
            report.AppendLine();
        }

        report.AppendLine("## Consultas e limitações").AppendLine();
        foreach (var source in run.Evidence)
        {
            report.AppendLine($"- **{Platform(source.Platform)}** · {source.Window} · {source.CheckedAt:dd/MM/yyyy HH:mm zzz} · {Status(source.Status)} — {source.Query} [Fonte]({source.Url})");
            if (source.Observed is not null) report.AppendLine($"  - {source.Observed}");
            if (source.Limitation is not null) report.AppendLine($"  - {source.Limitation}");
            if (source.Capture is not null) report.AppendLine($"  - [Arquivo bruto](../dados-brutos/fonte-{source.Capture})");
        }
        return report.ToString();
    }

    private static string Mode(string mode) => mode switch { "lotus" => "Lotus", "clipes" => "Clipes", _ => "Canal Dark" };
    private static string Level(string value) => value switch { "high" => "Alta", "medium" => "Média", _ => "Baixa" };
    private static string Urgency(string value) => value switch { "today" => "Hoje", "this-week" => "Nesta semana", _ => "Sem prazo imediato" };
    private static string Platform(string value) => value switch
    {
        "google-trends" => "Google Trends", "youtube" => "YouTube", "tiktok" => "TikTok Creative Center",
        "instagram" => "Instagram", "reddit" => "Reddit", _ => "Twitch",
    };
    private static string Status(string value) => value switch
    {
        "observed" => "Observado", "limited" => "Parcial", "blocked" => "Bloqueado", "unavailable" => "Indisponível",
        "login-required" => "Exige autenticação", _ => "Não consultado",
    };
}
