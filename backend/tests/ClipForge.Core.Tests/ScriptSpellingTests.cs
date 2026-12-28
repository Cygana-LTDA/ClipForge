using ClipForge.Core.Transcripts;

namespace ClipForge.Core.Tests;

/// <summary>The spelling of the script over a transcript (docs/index.html#animacao-legendas): indexes and times never change.</summary>
public sealed class ScriptSpellingTests
{
    private static readonly Guid First = Guid.Parse("10000000-0000-4000-8000-000000000001");
    private static readonly Guid Second = Guid.Parse("10000000-0000-4000-8000-000000000002");

    [Fact]
    public void A_misheard_word_takes_the_spelling_of_the_script()
    {
        var result = Propose("Troque a senha do firewall e teste o backup.", "Troque a senha do fairwall e teste o beckup");

        Assert.Equal([new(4, "firewall"), new(8, "backup.")], result.Fixes);
        Assert.Empty(result.Left);
        Assert.Equal((9, 2, 0), (result.ScriptWords, result.DifferentBefore, result.DifferentAfter));
    }

    [Fact]
    public void Case_accent_and_punctuation_follow_the_script_and_an_equal_word_gets_no_fix() =>
        Assert.Equal([new(0, "Três"), new(1, "mídias."), new(3, "é")], Propose("Três mídias. Uma é fora.", "tres midias Uma e fora.").Fixes);

    /// <summary>The longest of the split words keeps the text, and the others are not written.</summary>
    [Fact]
    public void Words_split_or_joined_by_whisper_become_the_words_of_the_script()
    {
        Assert.Equal([new(1, null), new(2, "ransomware")], Propose("O ransomware entra.", "O ran somware entra.").Fixes);
        Assert.Equal([new(1, "o que")], Propose("Sei o que fazer.", "Sei oque fazer.").Fixes);
    }

    /// <summary>What was said is not a spelling: the caption keeps it, and the person hears the stretch.</summary>
    [Theory]
    [InlineData("Durma cedo. Caminhe devagar. Volte amanhã.", "Durma cedo. Que bacana. Volte amanhã.", 2, 3, "Que bacana.", "Caminhe devagar.")]
    [InlineData("São 2025 casos.", "São 2024 casos.", 1, 1, "2024", "2025")]
    [InlineData("Durma cedo. Volte amanhã.", "Durma cedo. Volte logo amanhã.", 3, 3, "logo", "")]
    [InlineData("Durma cedo. Volte amanhã.", "Durma cedo. amanhã.", null, null, "", "Volte")]
    public void A_stretch_that_does_not_sound_alike_is_left_whole(string script, string heard, int? first, int? last, string left, string wanted)
    {
        var result = Propose(script, heard);

        Assert.Empty(result.Fixes);
        Assert.Equal([new(First, first, last, left, wanted)], result.Left);
        Assert.Equal(result.DifferentBefore, result.DifferentAfter);
    }

    /// <summary>The same word said in another moment is another word: position alone is not enough.</summary>
    [Fact]
    public void A_word_only_meets_the_paragraph_spoken_at_that_moment()
    {
        var words = Words("Um dois", 0).Concat(Words("tres quatro", 10, 2)).ToArray();
        SpokenParagraph[] apart = [new(First, "Um dois três quatro", 0, 2), new(Second, "cinco", 9.8, 12)];

        Assert.DoesNotContain(ScriptSpelling.Propose(apart, words).Fixes, fix => fix.Word >= 2);
        SpokenParagraph[] together = [new(First, "Um dois", 0, 2), new(Second, "três quatro", 9.8, 12)];
        Assert.Equal([new(2, "três")], ScriptSpelling.Propose(together, words).Fixes);
    }

    /// <summary>With the script as a hint Whisper writes the script over a voice mistake: only the pass without it tells.</summary>
    [Fact]
    public void Where_the_pass_without_a_hint_heard_something_else_nothing_is_fixed_and_a_person_listens()
    {
        const string script = "Respire fundo. Beba água. Caminhe devagar.";
        var result = Propose(script, "Respiri fundo. Beba agoa. caminhe devagár.", "Spair fundo, beba água, que bacana.");

        // The case of a word that is already the one of the script says nothing about the voice.
        Assert.Equal([new(3, "água."), new(4, "Caminhe"), new(5, "devagar.")], result.Fixes);
        Assert.Equal([new(First, 0, 0, "Spair", "Respire"), new(First, 4, 5, "que bacana.", "Caminhe devagar.")], result.Left);
        // The same mistake heard by both is told once, and the misspelling of the other pass alone is no doubt.
        Assert.Single(Propose(script, "Respire fundo. Beba água. Que bacana.", "Respire fundo. Beba agoa. Que bacana.").Left);
        Assert.Equal([new(3, "água.")], Propose(script, "Respire fundo. Beba agoa. Caminhe devagar.", "Respiri fundo beba água caminha devagar").Fixes);
        // One number for another is never a spelling, however alike.
        Assert.Equal([new(First, 1, 1, "seis", "sete")], Propose("São sete horas.", "São sete horas.", "São seis horas.").Left);
        // Something said on top of the script is told too, even if the hint made it vanish.
        Assert.Equal([new(First, null, null, "logo", "")], Propose(script, script, "Respire fundo. Beba logo água. Caminhe devagar.").Left);
        Assert.Equal([new(First, 3, 3, "logo", "")],
            Propose(script, "Respire fundo. Beba logo água. Caminhe devagar.", "Respire fundo. Beba logo água. Caminhe devagar.").Left);
    }

    [Fact]
    public void Without_a_pass_that_checks_no_word_is_changed()
    {
        var result = ScriptSpelling.Propose([new(First, "Teste o backup.", 0, 60)], Words("teste o beckup", 0), null);

        Assert.Equal([new(0, "Teste")], result.Fixes);
        Assert.Equal([new(First, 2, 2, "beckup", "backup.")], result.Left);
    }

    /// <summary>A fix longer than the document accepts would make it invalid.</summary>
    [Theory]
    [InlineData(80, 1)]
    [InlineData(81, 0)]
    public void A_fix_is_never_longer_than_the_document_takes(int letters, int fixes) =>
        Assert.Equal(fixes, Propose(new string('a', letters), new string('a', letters - 1) + "b").Fixes.Count);

    [Fact]
    public void Words_that_differ_from_the_script_are_counted_whatever_the_writing() =>
        Assert.Equal(3, ScriptSpelling.DifferentWords([new(First, "Respire fundo. Beba água.", 0, 9), new(Second, "Durma cedo.", 9, 12)],
            Words("respire FUNDO beba agora cedo sim", 0)));

    [Fact]
    public void Nothing_heard_and_nothing_written_are_not_errors()
    {
        Assert.Equal([new(First, null, null, "", "Só isto.")], Propose("Só isto.", "").Left);
        Assert.Empty(ScriptSpelling.Propose([], Words("algo", 0)).Fixes);
    }

    private static ScriptSpellingResult Propose(string script, string heard) =>
        ScriptSpelling.Propose([new(First, script, 0, 60)], Words(heard, 0));

    private static ScriptSpellingResult Propose(string script, string heard, string spoken) =>
        ScriptSpelling.Propose([new(First, script, 0, 60)], Words(heard, 0), Words(spoken, 0));

    /// <summary>One word each half second, as long as its letters.</summary>
    private static TranscriptWordSnapshot[] Words(string text, double start, int index = 0) => text.Split(' ', StringSplitOptions.RemoveEmptyEntries)
        .Select((word, at) => new TranscriptWordSnapshot(index + at, start + at * 0.5, start + at * 0.5 + word.Length * 0.02, word, 1)).ToArray();
}
