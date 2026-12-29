using ClipForge.Api.Services.Audio;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>
/// The label that says whether a kept result still serves, in every mode and with every thing that can enter it, as it was on 26/12/2026.
/// A line that changes makes the user wait again for what was ready.
/// </summary>
/// <remarks>The recipes are written once, at the top of the file, and the lines cite them: a number that goes up on purpose changes one line, and a
/// new mode only adds its own. What is compared is the whole label, with every citation written out. Never record again to make a change pass.
/// After one made on purpose, record with <see cref="SequenceRecord.RecordVariable"/> pointing at an empty folder, copy the file, and see in the
/// diff that nothing else moved.</remarks>
public sealed class SequenceReviewLabelTests
{
    private const string RecordFile = "etiquetas.txt";

    [Fact]
    public void EveryModeKeepsTheLabelOfWhatWasAlreadyMade()
    {
        var now = Lines().ToArray();
        var recipes = Recipes();
        SequenceRecord.Keep(RecordFile, string.Join('\n', [.. recipes.Select(recipe => $"{recipe.Name} = {recipe.Text}"), "", .. now.Select(line => Cite(line, recipes))]) + "\n");
        SequenceRecord.FailAfterRecording();

        var parts = SequenceRecord.Recorded(RecordFile).ReplaceLineEndings("\n").Split("\n\n", 2);
        var written = parts[0].Split('\n').Select(line => line.Split(" = ", 2)).Select(pair => (Name: pair[0], Text: pair[1])).ToArray();
        var recorded = parts[1].Split('\n', StringSplitOptions.RemoveEmptyEntries)
            .Select(line => written.Aggregate(line, (text, recipe) => text.Replace($"<{recipe.Name}>", recipe.Text, StringComparison.Ordinal))).ToArray();
        var moved = written.Except(recipes).Select(recipe => $"  a receita «{recipe.Name}» era {recipe.Text}");
        var changed = now.Except(recorded).Select(line => $"  agora:    {line}").Concat(recorded.Except(now).Select(line => $"  registro: {line}")).ToArray();
        Assert.True(changed.Length == 0, $"A etiqueta mudou em {Math.Max(now.Except(recorded).Count(), recorded.Except(now).Count())} linhas, e o que já estava pronto seria refeito:\n{string.Join('\n', moved.Concat(changed.Take(12)))}");
        Assert.Equal(recorded, now);
    }

    /// <summary>What a label is made of. Only the file is written with these names; a recipe that is missing here stays written out in its lines.</summary>
    private static (string Name, string Text)[] Recipes()
    {
        const string all = SequenceReviewRenderer.Recipe;
        return
        [
            ("sequência", all), ("sequência deitada", all.Replace("1080x1920", "1920x1080")),
            ("percepção", Own(SequenceReviewRenderer.PerceptionRecipe)), ("ruído", Own(SequenceReviewRenderer.AudioRecoveryRecipe)),
            ("leitura do texto", Own(SequenceReviewRenderer.TextLegibilityRecipe)), ("reenquadramento", Own(SequenceReviewRenderer.ReframingRecipe)),
            ("volume final", Own(SequenceReviewRenderer.AudioLevelRecipe)), ("pausas", Own(SequencePause.Recipe)),
            ("comparação da voz", Own(SequenceReviewRenderer.VoiceComparisonRecipe)), ("fonte da cor", SequenceColorPreview.SourceRecipe),
            ("máscara que segue", SequenceMaskReview.FollowRecipe), ("recorte da pessoa", SequenceMaskReview.PersonReportRecipe[..^PersonCut.Recipe.Length]),
            ("voz", SequenceReviewRenderer.VoiceRecipe), ("voz limpa", SequenceReviewRenderer.VoiceCleanerRecipe), ("música", SequenceReviewRenderer.MusicRecipe),
            ("faixa cheia", SequenceReviewRenderer.FullRangeRecipe), ("cor", SequenceGrades.Recipe), ("Log", SequenceGrades.LogRecipe), ("máscara", SequenceMasks.Recipe),
            ("pessoa", PersonCut.Recipe), ("película", SequenceEffects.Recipe), ("pedaços", SequenceReviewRenderer.PiecesRecipe),
            ("contraste da legenda", SequenceCaptionContrast.Recipe), ("rede do limpador", VoiceCleaner.Sha256), ("rede da pessoa", PersonCut.WeightsSha256),
        ];

        static string Own(string recipe) => recipe[all.Length..];
    }

    private static string Cite(string line, IEnumerable<(string Name, string Text)> recipes) =>
        recipes.OrderByDescending(recipe => recipe.Text.Length).Aggregate(line, (text, recipe) => text.Replace(recipe.Text, $"<{recipe.Name}>", StringComparison.Ordinal));

    [Fact]
    public void AModeIsAcceptedOnlyWithItsRow()
    {
        // The order is shown by the contract of the assembly.
        Assert.Equal(["frame", "segment", "board", "audio", "comparison", "qc", "export", "perception", "audio-recovery", "text-legibility", "reframing",
            "audio-level", "pause-cut", "voice-comparison", "color-source", "mask-follow", "person-mask"], SequenceReviewRequest.Modes);
        Assert.Throws<ArgumentException>(() => SequenceReviewUses.Of("novo"));
        // And its steps: without them the request would only fail in the queue.
        Assert.Equal(SequenceReviewRequest.Modes.Order(), SequenceReviewService.ReviewSteps.Modes.Order());
        Assert.All(SequenceReviewRequest.Modes, mode => Assert.NotNull(SequenceReviewService.ReviewSteps.Of(mode)));
        // The queue reads jobs that another version may have kept.
        Assert.Null(SequenceReviewUses.Find("novo"));
        Assert.Equal(["audio", "audio-recovery", "audio-level", "pause-cut", "voice-comparison"], SequenceReviewUses.All.Where(uses => uses.SoundOnly).Select(uses => uses.Mode));
        Assert.Equal(["frame", "segment", "board", "comparison", "qc", "export", "color-source", "person-mask"], SequenceReviewUses.All.Where(uses => uses.Weighed).Select(uses => uses.Mode));
    }

    private static IEnumerable<string> Lines()
    {
        var documents = SequenceRecordCases.Labelled();
        var plain = documents["simples"].Document;
        foreach (var (name, (document, prepare)) in documents)
            foreach (var mode in SequenceReviewRequest.Modes)
            {
                yield return Line(name, document, prepare, mode, mode == "comparison" ? plain : null);
                if (mode == "comparison") yield return Line($"simples ao lado de {name}", plain, prepare, mode, document);
            }
    }

    private static string Line(string name, SequenceDocument document, Func<SequenceRenderPlan, SequenceRenderPlan> prepare, string mode, SequenceDocument? other)
    {
        var uses = SequenceReviewUses.Of(mode);
        var spec = new SequenceReviewSpec(mode, 0, document.DurationFrames, [], null, null, null);
        var plan = new SequenceRenderPlan(document, new Dictionary<Guid, EditDocument>());
        // The service only reads the marks of the original for who draws the composition.
        if (uses.Picture) plan = prepare(plan);
        var found = SequenceReviewService.Found.In(uses, spec, plan, other is null ? null : plan with { Document = other }, SequenceReviewRenderer.InPieces(document, spec, 60));
        var tools = SequenceReviewService.Tools(uses, found, "ffmpeg", uses.Detector ? "detector" : null);
        return $"{name} | {mode} | {SequenceReviewService.Recipe(uses, document, found)} | {tools.Replace("\n", " + ")}";
    }
}

internal static partial class SequenceRecordCases
{
    /// <summary>One document for each thing that enters the label, and one with all of them; with what the service reads of the original.</summary>
    internal static Dictionary<string, (SequenceDocument Document, Func<SequenceRenderPlan, SequenceRenderPlan> Prepare)> Labelled()
    {
        var log = new GradeLayer("conversao", "log", Options: new Dictionary<string, string> { ["profile"] = "v-log" });
        var window = Exposure(.3, "janela") with { Mask = new([Part(GradeMasks.Ellipse)]) };
        var person = Exposure(.3, "pessoa") with { Mask = new([Part(GradeMasks.Person)]) };
        SourceColor marked = new("bt709", "tv"), silent = new(null, null) { Silent = true };
        return new()
        {
            ["simples"] = (Of(null), plan => plan),
            ["voz tratada"] = (Voiced(Of(null), new(LowCut: 100)), plan => plan),
            ["voz limpa"] = (Voiced(Of(null), new(Clean: 50)), plan => plan),
            ["música"] = (Scored(Of(null)), plan => plan),
            ["cor"] = (Of(null, Grade(Exposure(.2))), plan => plan with { Color = marked }),
            ["cor de Log sem matriz"] = (Of(null, Grade(log)), plan => plan with { Color = silent }),
            ["máscara"] = (Of(null, Grade(window)), plan => plan with { Color = marked }),
            ["máscara da pessoa"] = (Of(null, Grade(person)), plan => plan with { Color = marked }),
            ["película"] = (Of(null, Grade(Exposure(.1)) with { Halation = new(), Grain = new() }), plan => plan with { Color = marked }),
            ["deitada"] = (Of("horizontal"), plan => plan),
            ["deitada em faixa cheia"] = (Of("horizontal"), plan => plan with { FullRange = true }),
            ["deitada com tudo"] = (Scored(Voiced(Of("horizontal", Grade(log, window, person) with { Halation = new(), Grain = new() }), new(LowCut: 100, Clean: 50))),
                plan => plan with { Color = silent, FullRange = true })
        };

        static SequenceDocument Of(string? format, GradeDocument? grade = null) =>
            Graded("Etiqueta", format, null, grade is null ? null : new VideoFinish("fill", "black", Grade: grade), null, null);
        static SequenceDocument Voiced(SequenceDocument document, VoiceFinish voice) => Assemble(document, null, document.Name, new SetAudioFinish(document.Segments[0].Id, new(Voice: voice)));
        static SequenceDocument Scored(SequenceDocument document) => document with { Assembly = document.Assembly! with { Music = new(new string('1', 32), 0, 60, 0, -12, 0, 0) } };
    }
}
