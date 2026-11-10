using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace ClipForge.Core.Transcripts;

public static class EditorialContentTypes
{
    public const string Auto = "auto";
    public const string PodcastInterview = "podcast_interview";
    public const string Tutorial = "tutorial";
    public const string Vlog = "vlog";
    public const string Stream = "stream";
    public const string Sport = "sport";
    public const string Generic = "generic";

    public static readonly IReadOnlySet<string> Supported = new HashSet<string>(StringComparer.Ordinal)
    {
        Auto, PodcastInterview, Tutorial, Vlog, Stream, Sport, Generic
    };
}

public sealed record EditorialRankingWeights(
    double HookStrength,
    double Clarity,
    double SelfContainment,
    double Payoff,
    double Value,
    double Pacing,
    double ContentFit,
    double NarrativeCoherence);

public sealed record NarrativeStageDefinition(
    string Name,
    string Element,
    bool Required);

public sealed record NarrativeRecipeDefinition(
    string Name,
    IReadOnlyList<NarrativeStageDefinition> Stages);

public sealed record EditorialRankingOptions
{
    public const string CurrentPolicyVersion = "editorial-ranking-v1";
    public const string CurrentRubricVersion = "content-rubrics-v1";
    public const string CurrentObjectiveSignalVersion = "objective-signals-v1";

    public double MinimumScore { get; init; } = 5.5;
    public double MinimumClarity { get; init; } = 4;
    public double MinimumSelfContainment { get; init; } = 4;
    public double MinimumRequiredPayoff { get; init; } = 3.5;
    public double EditorialWeight { get; init; } = 0.85;
    public double ObjectiveWeight { get; init; } = 0.15;
    public double PreferredMinimumDurationSeconds { get; init; } = 20;
    public double PreferredMaximumDurationSeconds { get; init; } = 75;
    public Dictionary<string, EditorialRankingWeights> ContentWeights { get; init; } =
        new Dictionary<string, EditorialRankingWeights>(StringComparer.Ordinal)
        {
            [EditorialContentTypes.PodcastInterview] = new(1.25, 1.2, 1.25, 0.8, 1.25, 0.8, 1.2, 1.1),
            [EditorialContentTypes.Tutorial] = new(1.0, 1.25, 1.2, 1.35, 1.3, 0.75, 1.25, 1.15),
            [EditorialContentTypes.Vlog] = new(1.25, 0.9, 1.0, 1.25, 1.1, 1.1, 1.1, 1.3),
            [EditorialContentTypes.Stream] = new(1.35, 0.85, 0.9, 1.3, 1.1, 1.25, 1.2, 1.05),
            [EditorialContentTypes.Sport] = new(1.15, 0.9, 0.9, 1.45, 1.15, 1.3, 1.25, 1.1),
            [EditorialContentTypes.Generic] = new(1.2, 1.15, 1.15, 1.1, 1.15, 1.0, 1.1, 1.15)
        };
    public Dictionary<string, NarrativeRecipeDefinition> NarrativeRecipes { get; init; } =
        new Dictionary<string, NarrativeRecipeDefinition>(StringComparer.Ordinal)
        {
            [EditorialContentTypes.PodcastInterview] = new("informative",
            [
                new("question_or_problem", "hook", true),
                new("explanation", "development", true),
                new("discovery", "payoff", false)
            ]),
            [EditorialContentTypes.Tutorial] = new("tutorial",
            [
                new("problem", "context", true),
                new("demonstration", "development", true),
                new("result", "payoff", true)
            ]),
            [EditorialContentTypes.Vlog] = new("storytelling",
            [
                new("hook", "hook", true),
                new("context", "context", true),
                new("conflict", "development", false),
                new("development", "development", true),
                new("resolution", "payoff", true)
            ]),
            [EditorialContentTypes.Stream] = new("humor_stream",
            [
                new("setup", "context", true),
                new("surprise", "hook", false),
                new("reaction", "development", true),
                new("consequence", "payoff", true)
            ]),
            [EditorialContentTypes.Sport] = new("sport",
            [
                new("setup", "context", true),
                new("decisive_moment", "development", true),
                new("consequence", "payoff", true)
            ]),
            [EditorialContentTypes.Generic] = new("generic",
            [
                new("hook", "hook", true),
                new("progression", "development", true),
                new("clarity", "clarity", true),
                new("conclusion", "payoff", false)
            ])
        };
}

public sealed record CandidateObjectiveSignals(
    double DurationSeconds,
    int SpokenWordCount,
    double SpeechCoverageRatio,
    double WordsPerSecond,
    double? MeanWordConfidence,
    double? LeadingPauseSeconds,
    double? TrailingPauseSeconds,
    double TextRepetitionRatio,
    double? AudioEnergyPercentile = null,
    double? AudioPeakPercentile = null,
    double? AudioBoundarySilenceRatio = null);

public sealed record EditorialCandidateInput(
    CandidateEditorialScores Scores,
    CandidateNarrativeElements NarrativeElements,
    int EvidenceCount,
    CandidateObjectiveSignals ObjectiveSignals);

public sealed record EditorialScoreComponent(
    string Name,
    double Score,
    double ConfiguredWeight,
    double EffectiveWeight,
    string Source,
    bool Available = true);

public sealed record EditorialRankingResult(
    double Score,
    bool MeetsMinimumQuality,
    IReadOnlyList<EditorialScoreComponent> Components,
    IReadOnlyList<string> RejectionReasons,
    IReadOnlyList<string> Notes,
    string PolicyVersion,
    string RubricVersion,
    string ObjectiveSignalVersion,
    string PolicyFingerprint,
    string ContentType,
    string NarrativeRecipe);

public interface IRankingPolicy
{
    string PolicyVersion { get; }
    string RubricVersion { get; }
    string ObjectiveSignalVersion { get; }
    string Fingerprint { get; }
    EditorialRankingResult Evaluate(string contentType, EditorialCandidateInput input);
}

public sealed class EditorialRankingPolicy : IRankingPolicy
{
    private readonly EditorialRankingOptions _options;

    public EditorialRankingPolicy(EditorialRankingOptions? options = null)
    {
        options ??= new();
        _options = options with
        {
            ContentWeights = options.ContentWeights.ToDictionary(pair => pair.Key, pair => pair.Value, StringComparer.Ordinal),
            NarrativeRecipes = options.NarrativeRecipes.ToDictionary(pair => pair.Key,
                pair => pair.Value with { Stages = pair.Value.Stages.ToArray() }, StringComparer.Ordinal)
        };
        Validate(_options);
        var json = JsonSerializer.Serialize(_options, new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase
        });
        Fingerprint = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(
            $"{PolicyVersion}\n{RubricVersion}\n{ObjectiveSignalVersion}\n{json}"))).ToLowerInvariant();
    }

    public string PolicyVersion => EditorialRankingOptions.CurrentPolicyVersion;
    public string RubricVersion => EditorialRankingOptions.CurrentRubricVersion;
    public string ObjectiveSignalVersion => EditorialRankingOptions.CurrentObjectiveSignalVersion;
    public string Fingerprint { get; }

    public EditorialRankingResult Evaluate(string contentType, EditorialCandidateInput input)
    {
        ArgumentNullException.ThrowIfNull(input);
        if (!EditorialContentTypes.Supported.Contains(contentType) || contentType == EditorialContentTypes.Auto)
            throw new ArgumentException("O tipo de conteúdo efetivo é inválido.", nameof(contentType));
        var weights = _options.ContentWeights.TryGetValue(contentType, out var configured)
            ? configured
            : _options.ContentWeights[EditorialContentTypes.Generic];
        var recipe = _options.NarrativeRecipes[contentType];

        var narrative = NarrativeScore(input.NarrativeElements, recipe, input.EvidenceCount, out var narrativeNotes);
        var editorial = new List<EditorialScoreComponent>
        {
            Editorial("hook_strength", input.Scores.HookStrength, weights.HookStrength),
            Editorial("clarity", input.Scores.Clarity, weights.Clarity),
            Editorial("self_containment", input.Scores.SelfContainment, weights.SelfContainment),
            Editorial("payoff", input.Scores.Payoff, weights.Payoff),
            Editorial("value", input.Scores.Value, weights.Value),
            Editorial("pacing", input.Scores.Pacing, weights.Pacing),
            Editorial("content_fit", input.Scores.ContentFit, weights.ContentFit),
            new("narrative_coherence", narrative, weights.NarrativeCoherence, 0, "llm_structured")
        };
        NormalizeWeights(editorial);

        var objective = ObjectiveComponents(input.ObjectiveSignals);
        NormalizeWeights(objective);
        var editorialScore = WeightedMean(editorial);
        var objectiveScore = WeightedMean(objective);
        var objectiveAvailable = objective.Any(component => component.Available);
        var editorialBlend = objectiveAvailable
            ? _options.EditorialWeight / (_options.EditorialWeight + _options.ObjectiveWeight)
            : 1d;
        var total = editorialBlend * editorialScore + (1 - editorialBlend) * objectiveScore;
        total = Math.Round(Math.Clamp(total, 0, 10), 4, MidpointRounding.AwayFromZero);

        var rejections = new List<string>();
        if (input.Scores.Clarity < _options.MinimumClarity)
            rejections.Add("clarity_below_minimum");
        if (input.Scores.SelfContainment < _options.MinimumSelfContainment ||
            input.NarrativeElements.SelfContainment == CandidateNarrativeElementStatus.Absent)
            rejections.Add("insufficient_context");
        if (recipe.Stages.Any(stage => stage.Required && stage.Element == "payoff") &&
            input.NarrativeElements.Payoff == CandidateNarrativeElementStatus.Absent &&
            input.Scores.Payoff < _options.MinimumRequiredPayoff)
            rejections.Add("required_payoff_missing");
        if (input.EvidenceCount == 0)
            rejections.Add("narrative_evidence_missing");
        if (total < _options.MinimumScore)
            rejections.Add("editorial_score_below_minimum");

        var notes = narrativeNotes.ToList();
        if (!objectiveAvailable) notes.Add("objective_signals_unavailable_weights_renormalized");
        if (input.ObjectiveSignals.AudioEnergyPercentile is null)
            notes.Add("audio_signal_unavailable_weights_renormalized");
        notes.Add($"narrative_recipe:{recipe.Name}");
        return new(total, rejections.Count == 0, [.. editorial, .. objective], rejections, notes,
            PolicyVersion, RubricVersion, ObjectiveSignalVersion, Fingerprint, contentType, recipe.Name);
    }

    private List<EditorialScoreComponent> ObjectiveComponents(CandidateObjectiveSignals signals)
    {
        var durationFit = signals.DurationSeconds < _options.PreferredMinimumDurationSeconds
            ? signals.DurationSeconds / _options.PreferredMinimumDurationSeconds
            : signals.DurationSeconds > _options.PreferredMaximumDurationSeconds
                ? Math.Max(0, 1 - (signals.DurationSeconds - _options.PreferredMaximumDurationSeconds) /
                    _options.PreferredMaximumDurationSeconds)
                : 1;
        double? boundaryPause = signals.LeadingPauseSeconds is null || signals.TrailingPauseSeconds is null
            ? null
            : Math.Clamp((signals.LeadingPauseSeconds.Value + signals.TrailingPauseSeconds.Value) / 1.5, 0, 1);
        double? audio = signals.AudioEnergyPercentile is null
            ? null
            : Math.Clamp(0.7 * signals.AudioEnergyPercentile.Value +
                0.2 * (signals.AudioPeakPercentile ?? signals.AudioEnergyPercentile.Value) +
                0.1 * (1 - (signals.AudioBoundarySilenceRatio ?? 0)), 0, 1);
        return
        [
            Objective("duration_fit", durationFit, 1.0),
            Objective("speech_coverage", signals.SpeechCoverageRatio, 1.2),
            Objective("speech_density", Math.Clamp(signals.WordsPerSecond / 3.2, 0, 1), 0.8),
            OptionalObjective("word_confidence", signals.MeanWordConfidence, 0.8),
            OptionalObjective("boundary_pause", boundaryPause, 0.6),
            Objective("textual_variety", 1 - signals.TextRepetitionRatio, 0.7),
            OptionalObjective("audio_energy", audio, 0.7)
        ];
    }

    private static EditorialScoreComponent Editorial(string name, double score, double weight) =>
        new(name, Math.Clamp(score, 0, 10), weight, 0, "llm_structured");

    private static EditorialScoreComponent Objective(string name, double score, double weight) =>
        new(name, Math.Clamp(score, 0, 1) * 10, weight, 0, "measured");

    private static EditorialScoreComponent OptionalObjective(string name, double? score, double weight) => score is null
        ? new(name, 0, weight, 0, "measured", false)
        : Objective(name, score.Value, weight);

    private static double NarrativeScore(
        CandidateNarrativeElements elements,
        NarrativeRecipeDefinition recipe,
        int evidenceCount,
        out IReadOnlyList<string> notes)
    {
        var statuses = recipe.Stages.Select(stage => Status(elements, stage.Element)).ToArray();
        var applicable = statuses.Where(status => status != CandidateNarrativeElementStatus.NotApplicable).ToArray();
        var present = applicable.Count(status => status == CandidateNarrativeElementStatus.Present);
        var baseScore = applicable.Length == 0 ? 5 : 10d * present / applicable.Length;
        var evidenceFactor = Math.Clamp(evidenceCount / 2d, 0.5, 1);
        notes = statuses.Any(status => status == CandidateNarrativeElementStatus.NotApplicable)
            ? ["not_applicable_narrative_elements_excluded"]
            : [];
        return Math.Clamp(baseScore * evidenceFactor, 0, 10);
    }

    private static CandidateNarrativeElementStatus Status(CandidateNarrativeElements elements, string element) => element switch
    {
        "hook" => elements.Hook,
        "context" => elements.Context,
        "development" => elements.Development,
        "payoff" => elements.Payoff,
        "self_containment" => elements.SelfContainment,
        "clarity" => elements.Clarity,
        _ => throw new InvalidOperationException($"Elemento narrativo desconhecido: {element}.")
    };

    private static void NormalizeWeights(List<EditorialScoreComponent> components)
    {
        var total = components.Where(component => component.Available).Sum(component => component.ConfiguredWeight);
        for (var index = 0; index < components.Count; index++)
        {
            var component = components[index];
            components[index] = component with
            {
                EffectiveWeight = component.Available && total > 0 ? component.ConfiguredWeight / total : 0
            };
        }
    }

    private static double WeightedMean(IEnumerable<EditorialScoreComponent> components) =>
        components.Sum(component => component.Score * component.EffectiveWeight);

    private static void Validate(EditorialRankingOptions options)
    {
        if (options.MinimumScore is < 0 or > 10 || options.MinimumClarity is < 0 or > 10 ||
            options.MinimumSelfContainment is < 0 or > 10 || options.MinimumRequiredPayoff is < 0 or > 10)
            throw new ArgumentOutOfRangeException(nameof(options), "Os limiares editoriais devem ficar entre 0 e 10.");
        if (options.EditorialWeight < 0 || options.ObjectiveWeight < 0 ||
            options.EditorialWeight + options.ObjectiveWeight <= 0)
            throw new ArgumentOutOfRangeException(nameof(options), "Os pesos de composição são inválidos.");
        foreach (var contentType in EditorialContentTypes.Supported.Where(type => type != EditorialContentTypes.Auto))
        {
            if (!options.ContentWeights.ContainsKey(contentType))
                throw new ArgumentException($"A rubrica {contentType} não foi configurada.", nameof(options));
            if (!options.NarrativeRecipes.TryGetValue(contentType, out var recipe) || recipe.Stages.Count == 0)
                throw new ArgumentException($"A receita narrativa {contentType} não foi configurada.", nameof(options));
            foreach (var stage in recipe.Stages)
                _ = Status(new(CandidateNarrativeElementStatus.Present, CandidateNarrativeElementStatus.Present,
                    CandidateNarrativeElementStatus.Present, CandidateNarrativeElementStatus.Present,
                    CandidateNarrativeElementStatus.Present, CandidateNarrativeElementStatus.Present), stage.Element);
        }
    }
}

public static class ObjectiveSignalCalculator
{
    public static CandidateObjectiveSignals Calculate(
        TranscriptSnapshot snapshot,
        WordRange range,
        TimestampRange timeRange,
        double? audioEnergyPercentile = null,
        double? audioPeakPercentile = null,
        double? audioBoundarySilenceRatio = null)
    {
        ArgumentNullException.ThrowIfNull(snapshot);
        var words = snapshot.Words.Skip(range.StartWordIndex).Take(range.Length).ToArray();
        if (words.Length == 0) throw new ArgumentException("O intervalo não contém palavras.", nameof(range));
        var spokenDuration = words.Sum(word => Math.Max(0, word.EndSeconds - word.StartSeconds));
        var duration = Math.Max(timeRange.DurationSeconds, double.Epsilon);
        var normalized = words.Select(word => Normalize(word.Text)).Where(word => word.Length > 0).ToArray();
        var repetition = normalized.Length == 0 ? 0 : 1d - normalized.Distinct(StringComparer.Ordinal).Count() / (double)normalized.Length;
        var confidence = words.Select(word => word.Probability).Where(double.IsFinite).ToArray();
        var leadingPause = range.StartWordIndex == 0
            ? words[0].StartSeconds
            : Math.Max(0, words[0].StartSeconds - snapshot.Words[range.StartWordIndex - 1].EndSeconds);
        var trailingPause = range.EndWordIndex == snapshot.Words.Count - 1
            ? Math.Max(0, snapshot.DurationSeconds - words[^1].EndSeconds)
            : Math.Max(0, snapshot.Words[range.EndWordIndex + 1].StartSeconds - words[^1].EndSeconds);
        return new(duration, words.Length, Math.Clamp(spokenDuration / duration, 0, 1), words.Length / duration,
            confidence.Length == 0 ? null : confidence.Average(), leadingPause, trailingPause,
            Math.Clamp(repetition, 0, 1), audioEnergyPercentile, audioPeakPercentile, audioBoundarySilenceRatio);
    }

    private static string Normalize(string value)
    {
        var builder = new StringBuilder(value.Length);
        foreach (var character in value.ToLowerInvariant())
            if (char.IsLetterOrDigit(character)) builder.Append(character);
        return builder.ToString();
    }
}
