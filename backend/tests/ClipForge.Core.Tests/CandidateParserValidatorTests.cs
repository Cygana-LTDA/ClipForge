using System.Text.Json;
using ClipForge.Core.Transcripts;

namespace ClipForge.Core.Tests;

public sealed class CandidateParserValidatorTests
{
    [Fact]
    public async Task Valid_response_maps_only_word_indexes_to_measured_timestamps()
    {
        var (snapshot, chunk) = await Context();

        var result = Parse(Response(Candidate()), snapshot, chunk);

        Assert.True(result.IsValid);
        var candidate = Assert.Single(result.Candidates);
        Assert.Equal(new WordRange(3, 14), candidate.WordRange);
        Assert.Equal(new TimestampRange(4, 13.3), candidate.TimeRange);
        Assert.Equal("Hiker rescue", candidate.Title);
        Assert.Equal("The stranded hiker", candidate.Hook);
        Assert.Equal(CandidateNarrativeRecipe.Storytelling, candidate.NarrativeRecipe);
        Assert.Equal(CandidateNarrativeElementStatus.Present, candidate.NarrativeElements.Payoff);
        Assert.Equal(["The stranded hiker", "brought rescuers before dawn."],
            candidate.Evidence.Select(item => item.Text));
        Assert.Equal([new WordRange(3, 5), new WordRange(11, 14)],
            candidate.Evidence.Select(item => item.WordRange));
        Assert.Equal(12, candidate.SpokenWordCount);
        Assert.InRange(candidate.SpeechCoverageRatio, 0.7, 0.8);
        Assert.Equal(8, candidate.Scores.HookStrength);
    }

    [Fact]
    public void Published_json_schema_is_valid_and_closed()
    {
        using var document = JsonDocument.Parse(CandidateJsonContract.JsonSchema);

        Assert.Equal(CandidateJsonContract.SchemaVersion,
            document.RootElement.GetProperty("properties").GetProperty("schemaVersion").GetProperty("const").GetInt32());
        Assert.False(document.RootElement.GetProperty("additionalProperties").GetBoolean());
        Assert.False(document.RootElement.GetProperty("properties").GetProperty("candidates")
            .GetProperty("items").GetProperty("additionalProperties").GetBoolean());

        using var limited = JsonDocument.Parse(CandidateJsonContract.JsonSchemaForMaximumCandidates(3));
        Assert.Equal(3, limited.RootElement.GetProperty("properties").GetProperty("candidates")
            .GetProperty("maxItems").GetInt32());
    }

    [Theory]
    [InlineData("not json")]
    [InlineData("```json\n{\"schemaVersion\":2,\"candidates\":[]}\n```")]
    [InlineData("{\"schemaVersion\":2,\"candidates\":[]} trailing")]
    [InlineData("{\"schemaVersion\":2,\"candidates\":[],}")]
    [InlineData("{/*comment*/\"schemaVersion\":2,\"candidates\":[]}")]
    public async Task Malformed_wrapped_or_ambiguous_json_is_rejected(string response)
    {
        var (snapshot, chunk) = await Context();

        var result = Parse(response, snapshot, chunk);

        AssertError(result, "invalid_json", "$");
    }

    [Fact]
    public async Task Empty_candidate_array_is_a_valid_result()
    {
        var (snapshot, chunk) = await Context();

        var result = Parse(Response(), snapshot, chunk);

        Assert.True(result.IsValid);
        Assert.Empty(result.Candidates);
    }

    [Theory]
    [InlineData("[]", "invalid_root")]
    [InlineData("{\"schemaVersion\":2}", "missing_property")]
    [InlineData("{\"schemaVersion\":1,\"candidates\":[]}", "unsupported_schema")]
    [InlineData("{\"schemaVersion\":2,\"candidates\":\"nope\"}", "invalid_type")]
    [InlineData("{\"schemaVersion\":2,\"candidates\":[],\"extra\":true}", "unknown_property")]
    [InlineData("{\"schemaVersion\":2,\"candidates\":[],\"candidates\":[]}", "duplicate_property")]
    public async Task Root_contract_is_strict(string response, string errorCode)
    {
        var (snapshot, chunk) = await Context();

        AssertError(Parse(response, snapshot, chunk), errorCode);
    }

    [Fact]
    public async Task Timestamp_fields_are_rejected_as_unknown_instead_of_trusted()
    {
        var (snapshot, chunk) = await Context();
        var candidate = Candidate().Replace("\"startWordIndex\"", "\"startSeconds\":4,\"startWordIndex\"");

        var result = Parse(Response(candidate), snapshot, chunk);

        AssertError(result, "unknown_property", "$.candidates[0].startSeconds");
        Assert.Empty(result.Candidates);
    }

    [Theory]
    [InlineData(4, 3, "index_inverted")]
    [InlineData(2, 14, "index_out_of_chunk")]
    [InlineData(3, 99, "index_out_of_range")]
    public async Task Invalid_or_foreign_indexes_are_rejected(int start, int end, string errorCode)
    {
        var (snapshot, chunk) = await Context();

        var result = Parse(Response(Candidate(start, end)), snapshot, chunk);

        AssertError(result, errorCode, "$.candidates[0]");
    }

    [Fact]
    public async Task Non_integer_indexes_are_rejected()
    {
        var (snapshot, chunk) = await Context();
        var candidate = Candidate().Replace("\"startWordIndex\":3", "\"startWordIndex\":3.5");

        AssertError(Parse(Response(candidate), snapshot, chunk), "invalid_type",
            "$.candidates[0].startWordIndex");
    }

    [Fact]
    public async Task Invented_hook_is_rejected()
    {
        var (snapshot, chunk) = await Context();

        var result = Parse(Response(Candidate(hook: "A helicopter appeared")), snapshot, chunk);

        AssertError(result, "hook_not_found", "$.candidates[0].hook");
    }

    [Fact]
    public async Task Model_cannot_supply_invented_editorial_evidence_text()
    {
        var (snapshot, chunk) = await Context();
        var candidate = Candidate().Replace(
            "{\"startWordIndex\":3,\"endWordIndex\":5}",
            "{\"startWordIndex\":3,\"endWordIndex\":5,\"text\":\"a helicopter landed\"}");

        var result = Parse(Response(candidate), snapshot, chunk);

        AssertError(result, "unknown_property", "$.candidates[0].evidence[0].text");
    }

    [Fact]
    public async Task Evidence_word_range_must_stay_inside_the_candidate()
    {
        var (snapshot, chunk) = await Context();
        var candidate = Candidate().Replace(
            "{\"startWordIndex\":11,\"endWordIndex\":14}",
            "{\"startWordIndex\":15,\"endWordIndex\":18}");

        var result = Parse(Response(candidate), snapshot, chunk);

        AssertError(result, "evidence_out_of_candidate", "$.candidates[0].evidence[1]");
    }

    [Theory]
    [InlineData("mystery", "narrativeRecipe")]
    [InlineData("unknown", "narrativeElements.payoff")]
    public async Task Narrative_recipe_and_element_states_are_closed_enums(string value, string path)
    {
        var (snapshot, chunk) = await Context();
        var candidate = path == "narrativeRecipe"
            ? Candidate().Replace("\"storytelling\"", JsonSerializer.Serialize(value))
            : Candidate().Replace("\"payoff\":\"present\"", $"\"payoff\":{JsonSerializer.Serialize(value)}");

        AssertError(Parse(Response(candidate), snapshot, chunk), "invalid_enum", $"$.candidates[0].{path}");
    }

    [Fact]
    public async Task Informative_candidate_can_mark_conflict_as_not_applicable()
    {
        var (snapshot, chunk) = await Context();
        var candidate = Candidate()
            .Replace("\"storytelling\"", "\"informative\"")
            .Replace("\"development\":\"present\"", "\"development\":\"notApplicable\"");

        var result = Parse(Response(candidate), snapshot, chunk);

        Assert.True(result.IsValid);
        Assert.Equal(CandidateNarrativeRecipe.Informative, result.Candidates[0].NarrativeRecipe);
        Assert.Equal(CandidateNarrativeElementStatus.NotApplicable,
            result.Candidates[0].NarrativeElements.Development);
    }

    [Fact]
    public async Task Real_hook_too_far_from_the_start_is_rejected()
    {
        var (snapshot, chunk) = await Context();
        var options = TestOptions() with { HookSearchWindowWords = 3 };

        var result = Parse(Response(Candidate(hook: "That signal")), snapshot, chunk, options);

        AssertError(result, "hook_not_found");
    }

    [Fact]
    public async Task Hook_matching_normalizes_case_accents_and_punctuation()
    {
        var (snapshot, chunk) = await Context();

        var result = Parse(Response(Candidate(hook: "THE, STRÁNDED HIKER!")), snapshot, chunk);

        Assert.True(result.IsValid);
    }

    [Theory]
    [InlineData(10, 20)]
    [InlineData(0, 8)]
    public async Task Duration_limits_use_derived_timestamps(double minimum, double maximum)
    {
        var (snapshot, chunk) = await Context();
        var options = TestOptions() with { MinimumDurationSeconds = minimum, MaximumDurationSeconds = maximum };

        var result = Parse(Response(Candidate()), snapshot, chunk, options);

        AssertError(result, "duration_out_of_range");
        Assert.Contains("9.3 segundos", result.Errors.Single(error => error.Code == "duration_out_of_range").Message);
    }

    [Fact]
    public async Task Minimum_spoken_word_count_is_enforced()
    {
        var (snapshot, chunk) = await Context();
        var options = TestOptions() with { MinimumSpokenWordCount = 13 };

        AssertError(Parse(Response(Candidate()), snapshot, chunk, options), "insufficient_words");
    }

    [Fact]
    public void Pause_dominated_interval_is_rejected_by_speech_coverage()
    {
        var words = new[]
        {
            new TranscriptWordSnapshot(0, 0, 0.1, "First", 1),
            new TranscriptWordSnapshot(1, 9.9, 10, "ending", 1)
        };
        var snapshot = new TranscriptSnapshot(1, "en", 10, [], words, "hash", true, null);
        var chunk = new TranscriptChunk(0, 0, 1, 0, 10, 2, words);
        var options = TestOptions() with
        {
            MinimumDurationSeconds = 0,
            MaximumDurationSeconds = 20,
            MinimumSpokenWordCount = 2,
            MinimumSpeechCoverageRatio = 0.5
        };

        var result = Parse(Response(Candidate(0, 1, hook: "First")), snapshot, chunk, options);

        AssertError(result, "insufficient_speech");
    }

    [Fact]
    public async Task Score_outside_zero_to_ten_is_rejected()
    {
        var (snapshot, chunk) = await Context();
        var candidate = Candidate().Replace("\"hookStrength\":8", "\"hookStrength\":11");

        AssertError(Parse(Response(candidate), snapshot, chunk), "score_out_of_range",
            "$.candidates[0].scores.hookStrength");
    }

    [Fact]
    public async Task Score_object_rejects_missing_unknown_and_wrong_types()
    {
        var (snapshot, chunk) = await Context();
        var missing = Candidate().Replace("\"pacing\":7,", "");
        var unknown = Candidate().Replace("\"pacing\":7", "\"energy\":7,\"pacing\":7");
        var wrongType = Candidate().Replace("\"pacing\":7", "\"pacing\":\"fast\"");

        AssertError(Parse(Response(missing), snapshot, chunk), "missing_property",
            "$.candidates[0].scores.pacing");
        AssertError(Parse(Response(unknown), snapshot, chunk), "unknown_property",
            "$.candidates[0].scores.energy");
        AssertError(Parse(Response(wrongType), snapshot, chunk), "invalid_type",
            "$.candidates[0].scores.pacing");
    }

    [Fact]
    public async Task Missing_unknown_and_duplicate_candidate_fields_are_reported()
    {
        var (snapshot, chunk) = await Context();
        var missing = Candidate().Replace("\"title\":\"Hiker rescue\",", "");
        var unknown = Candidate().Replace("\"title\"", "\"summary\":\"x\",\"title\"");
        var duplicate = Candidate().Replace("\"title\":\"Hiker rescue\"",
            "\"title\":\"first\",\"title\":\"Hiker rescue\"");

        AssertError(Parse(Response(missing), snapshot, chunk), "missing_property", "$.candidates[0].title");
        AssertError(Parse(Response(unknown), snapshot, chunk), "unknown_property", "$.candidates[0].summary");
        AssertError(Parse(Response(duplicate), snapshot, chunk), "duplicate_property", "$.candidates[0].title");
    }

    [Theory]
    [InlineData("title")]
    [InlineData("hook")]
    [InlineData("justification")]
    public async Task Required_text_cannot_be_blank(string field)
    {
        var (snapshot, chunk) = await Context();
        var candidate = Candidate().Replace($"\"{field}\":\"{FieldValue(field)}\"", $"\"{field}\":\"   \"");

        AssertError(Parse(Response(candidate), snapshot, chunk), "invalid_text", $"$.candidates[0].{field}");
    }

    [Fact]
    public async Task Text_length_limits_are_enforced()
    {
        var (snapshot, chunk) = await Context();

        var result = Parse(Response(Candidate(title: new string('x', CandidateJsonContract.MaximumTitleLength + 1))),
            snapshot, chunk);

        AssertError(result, "invalid_text", "$.candidates[0].title");
    }

    [Fact]
    public async Task Candidate_and_response_size_limits_are_enforced()
    {
        var (snapshot, chunk) = await Context();
        var twoCandidates = Response(Candidate(), Candidate());
        var candidateLimit = TestOptions() with { MaximumCandidates = 1 };
        var responseLimit = TestOptions() with { MaximumResponseCharacters = 10 };

        AssertError(Parse(twoCandidates, snapshot, chunk, candidateLimit), "candidate_limit", "$.candidates");
        AssertError(Parse(Response(), snapshot, chunk, responseLimit), "response_too_large", "$");
    }

    [Fact]
    public async Task Evidence_array_is_required_bounded_and_strict()
    {
        var (snapshot, chunk) = await Context();
        var empty = Candidate().Replace(
            "\"evidence\":[{\"startWordIndex\":3,\"endWordIndex\":5},{\"startWordIndex\":11,\"endWordIndex\":14}]",
            "\"evidence\":[]");
        var wrongType = Candidate().Replace(
            "\"evidence\":[{\"startWordIndex\":3,\"endWordIndex\":5},{\"startWordIndex\":11,\"endWordIndex\":14}]",
            "\"evidence\":\"The stranded hiker\"");

        AssertError(Parse(Response(empty), snapshot, chunk), "evidence_limit", "$.candidates[0].evidence");
        AssertError(Parse(Response(wrongType), snapshot, chunk), "invalid_type", "$.candidates[0].evidence");
    }

    [Fact]
    public async Task Invalid_validation_options_fail_fast()
    {
        var (snapshot, chunk) = await Context();
        var options = TestOptions() with { MaximumDurationSeconds = 1, MinimumDurationSeconds = 2 };

        Assert.Throws<ArgumentOutOfRangeException>(() =>
            new CandidateParserValidator().ParseAndValidate(Response(), snapshot, chunk, options));
    }

    [Fact]
    public async Task Invalid_candidate_keeps_verified_siblings_available_but_response_invalid()
    {
        var (snapshot, chunk) = await Context();

        var result = Parse(Response(Candidate(), Candidate(hook: "invented words")), snapshot, chunk);

        Assert.False(result.IsValid);
        Assert.True(result.HasUsableCandidateSubset);
        Assert.Single(result.Candidates);
        AssertError(result, "hook_not_found", "$.candidates[1].hook");
    }

    [Fact]
    public async Task Root_contract_error_never_exposes_a_usable_subset()
    {
        var (snapshot, chunk) = await Context();
        var response = Response(Candidate()).Replace(
            "{\"schemaVersion\":2,",
            "{\"schemaVersion\":2,\"unexpected\":true,");

        var result = Parse(response, snapshot, chunk);

        Assert.False(result.IsValid);
        Assert.False(result.HasUsableCandidateSubset);
        Assert.Empty(result.Candidates);
        AssertError(result, "unknown_property", "$.unexpected");
    }

    [Fact]
    public async Task Errors_are_deterministic_and_suitable_for_a_repair_prompt()
    {
        var (snapshot, chunk) = await Context();
        var response = Response(Candidate(4, 3, hook: "invented"));
        var validator = new CandidateParserValidator();

        var first = validator.ParseAndValidate(response, snapshot, chunk, TestOptions());
        var second = validator.ParseAndValidate(response, snapshot, chunk, TestOptions());

        Assert.Equal(first.Errors, second.Errors);
    }

    private static CandidateValidationResult Parse(
        string response,
        TranscriptSnapshot snapshot,
        TranscriptChunk chunk,
        CandidateValidationOptions? options = null) =>
        new CandidateParserValidator().ParseAndValidate(response, snapshot, chunk, options ?? TestOptions());

    private static CandidateValidationOptions TestOptions() => new(
        MinimumDurationSeconds: 5,
        MaximumDurationSeconds: 20,
        MinimumSpokenWordCount: 8,
        MinimumSpeechCoverageRatio: 0.3,
        HookSearchWindowWords: 6);

    private static string Response(params string[] candidates) =>
        $$$"""{"schemaVersion":2,"candidates":[{{{string.Join(',', candidates)}}}]}""";

    private static string Candidate(
        int start = 3,
        int end = 14,
        string title = "Hiker rescue",
        string hook = "The stranded hiker",
        string justification = "A complete rescue story with a clear payoff.") =>
        $$$"""
        {"startWordIndex":{{{start}}},"endWordIndex":{{{end}}},"title":{{{JsonSerializer.Serialize(title)}}},"hook":{{{JsonSerializer.Serialize(hook)}}},"narrativeRecipe":"storytelling","narrativeElements":{"hook":"present","context":"present","development":"present","payoff":"present","selfContainment":"present","clarity":"present"},"evidence":[{"startWordIndex":3,"endWordIndex":5},{"startWordIndex":11,"endWordIndex":14}],"justification":{{{JsonSerializer.Serialize(justification)}}},"scores":{"hookStrength":8,"selfContainment":9,"payoff":8,"clarity":9,"value":8,"pacing":7,"contentFit":9}}
        """;

    private static string FieldValue(string field) => field switch
    {
        "title" => "Hiker rescue",
        "hook" => "The stranded hiker",
        "justification" => "A complete rescue story with a clear payoff.",
        _ => throw new ArgumentOutOfRangeException(nameof(field))
    };

    private static void AssertError(CandidateValidationResult result, string code, string? path = null)
    {
        Assert.False(result.IsValid);
        Assert.Contains(result.Errors, error => error.Code == code && (path is null || error.Path == path));
    }

    private static async Task<(TranscriptSnapshot Snapshot, TranscriptChunk Chunk)> Context()
    {
        var path = TranscriptSnapshotReaderTests.Fixture("transcript-current.json");
        var snapshot = await new TranscriptSnapshotReader().ReadAsync(
            await TranscriptSnapshotReaderTests.CurrentSource(path));
        var chunk = new TranscriptChunker().Chunk(snapshot, new(10, 4, 100, 2, 0.6))[1];
        return (snapshot, chunk);
    }
}
