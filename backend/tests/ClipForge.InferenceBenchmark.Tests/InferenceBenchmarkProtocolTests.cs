using System.Text;
using System.Text.Json;
using ClipForge.InferenceBenchmarking;

namespace ClipForge.InferenceBenchmark.Tests;

public sealed class InferenceBenchmarkProtocolTests
{
    [Fact]
    public void Valid_manifest_requires_reproducible_files_and_cold_warm_cycles()
    {
        var folder = Directory.CreateTempSubdirectory("clipforge-inference-test-");
        try
        {
            var payload = "{\"system\":\"fixed synthetic system\",\"user\":\"fixed synthetic input\"}";
            File.WriteAllText(Path.Combine(folder.FullName, "payload.json"), payload);
            var manifest = Manifest(InferenceBenchmarkProtocol.Sha256(Encoding.UTF8.GetBytes(payload)));

            Assert.Empty(InferenceBenchmarkProtocol.Validate(manifest, folder.FullName));
        }
        finally { folder.Delete(true); }
    }

    [Fact]
    public void Manifest_rejects_context_drift_and_single_cycle()
    {
        var manifest = Manifest(new string('a', 64)) with
        {
            Cycles = 1,
            Runner = Manifest(new string('a', 64)).Runner with { ContextTokens = 4096 }
        };

        var errors = InferenceBenchmarkProtocol.Validate(manifest);

        Assert.Contains(errors, error => error.Contains("cycles", StringComparison.Ordinal));
        Assert.Contains(errors, error => error.Contains("8192", StringComparison.Ordinal));
    }

    [Fact]
    public void Compare_enforces_one_variable_per_arm()
    {
        var baseline = Manifest(new string('a', 64));
        var oneVariable = baseline with
        {
            ArmId = "batch-512",
            Runner = baseline.Runner with { BatchSize = 512 }
        };
        var twoVariables = oneVariable with
        {
            ArmId = "batch-512-predict-1536",
            Runner = oneVariable.Runner with { NumPredict = 1536 }
        };

        Assert.Equal(["runner.batchSize"], InferenceBenchmarkProtocol.ChangedDimensions(baseline, oneVariable));
        Assert.Equal(2, InferenceBenchmarkProtocol.ChangedDimensions(baseline, twoVariables).Count);
    }

    [Fact]
    public void Direct_llama_cpp_decode_arm_does_not_require_a_cold_case()
    {
        var baseline = Manifest(new string('a', 64));
        var direct = baseline with
        {
            Cases = [baseline.Cases.Single(item => item.State == BenchmarkStates.Warm)],
            Engine = new(BenchmarkEngineKinds.LlamaCppOpenAi, "http://127.0.0.1:59321")
        };

        Assert.Empty(InferenceBenchmarkProtocol.Validate(direct));
    }

    [Fact]
    public void Distribution_uses_median_and_nearest_rank_p95()
    {
        var summary = InferenceBenchmarkProtocol.Distribution(Enumerable.Range(1, 20).Select(value => (double)value));

        Assert.NotNull(summary);
        Assert.Equal(10.5, summary.Median);
        Assert.Equal(19, summary.P95);
        Assert.Equal(1, summary.Minimum);
        Assert.Equal(20, summary.Maximum);
    }

    [Fact]
    public void Canonical_response_hash_is_property_order_independent()
    {
        Assert.Equal(
            InferenceBenchmarkProtocol.CanonicalJsonHash("{\"b\":2,\"a\":1}"),
            InferenceBenchmarkProtocol.CanonicalJsonHash("{\"a\":1,\"b\":2}"));
    }

    [Fact]
    public void Summary_counts_deterministic_semantic_failures()
    {
        var measurement = new InferenceRequestMeasurement(
            "decode-fixed", "warm", new string('a', 64), 1, 1,
            1, 1, 0, 0, 1, 0, 1, 0, 1, 1, 0, null, 1, 1,
            200, true, "stop", true, false, new string('b', 64), null,
            DateTimeOffset.UtcNow, DateTimeOffset.UtcNow, false);

        Assert.Equal(1, InferenceBenchmarkProtocol.Summarize("decode-fixed", "warm", [measurement]).SemanticInvalidCount);
    }

    [Fact]
    public void Structured_report_validates_without_prompt_or_raw_response()
    {
        var manifest = Manifest(new string('a', 64));
        var measurement = new InferenceRequestMeasurement(
            "decode-fixed", "warm", new string('a', 64), 1, 1,
            1_000_000_000, 900_000_000, 0, 100_000_000, 700_000_000, 100_000_000,
            100, 20, 80, 70, 0.2, 800, 100, 10, 200, true, "stop", true, false,
            new string('b', 64), null);
        var report = new InferenceBenchmarkReport(
            InferenceBenchmarkProtocol.CurrentVersion, DateTimeOffset.UtcNow,
            InferenceBenchmarkProtocol.Fingerprint(manifest), manifest.ArmId, manifest.ClipForgeCommit,
            "0.40.16", manifest.Environment, manifest.Model, manifest.Runner,
            Resource(), Resource(), Resource(), [measurement],
            [InferenceBenchmarkProtocol.Summarize("decode-fixed", "warm", [measurement])]);

        Assert.Empty(InferenceBenchmarkProtocol.ValidateReport(report));
        var json = JsonSerializer.Serialize(report, InferenceBenchmarkProtocol.JsonOptions);
        Assert.DoesNotContain("fixed synthetic input", json, StringComparison.Ordinal);
        Assert.DoesNotContain("message.content", json, StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public void Telemetry_report_records_unavailable_counters_without_sensitive_text()
    {
        var capture = new SystemTelemetryCapture(
            "test", 1000,
            [
                new("gpu.engine_utilization_percent", true, "WDDM", null),
                new("gpu.dedicated_bytes", true, "WDDM", null),
                new("gpu.clock_mhz", false, "unavailable", "no provider"),
                new("gpu.power_watts", false, "unavailable", "no provider"),
                new("gpu.temperature_celsius", false, "unavailable", "no provider"),
                new("gpu.thermal_limit_celsius", false, "unavailable", "no provider"),
                new("gpu.power_limit_watts", false, "unavailable", "no provider"),
                new("memory.available_bytes", true, "CIM", null),
                new("memory.committed_bytes", true, "CIM", null),
                new("memory.pages_per_second", true, "CIM", null)
            ],
            [new(DateTimeOffset.UtcNow, new(1, 2, 3, 0, 0, 0), [], [], [new(123, "llama-server", 50, 4, 5)])]);
        var json = JsonSerializer.Serialize(capture, InferenceBenchmarkProtocol.JsonOptions);

        Assert.Contains("gpu.clock_mhz", json, StringComparison.Ordinal);
        Assert.DoesNotContain("commandLine", json, StringComparison.OrdinalIgnoreCase);
        Assert.DoesNotContain("Return the integers", json, StringComparison.Ordinal);
    }

    [Fact]
    public void Committed_measurement_artifacts_are_valid_and_do_not_embed_payload_text()
    {
        var root = FindRepositoryRoot();
        var results = Path.Combine(root, "docs", "inference-benchmark", "results");
        var reports = Directory.GetFiles(results, "*.json");

        Assert.NotEmpty(reports);
        foreach (var path in reports)
        {
            var json = File.ReadAllText(path);
            var report = JsonSerializer.Deserialize<InferenceBenchmarkReport>(
                json, InferenceBenchmarkProtocol.JsonOptions);
            Assert.NotNull(report);
            Assert.Empty(InferenceBenchmarkProtocol.ValidateReport(report));
            Assert.DoesNotContain("timer drifted because two clocks", json, StringComparison.Ordinal);
            Assert.DoesNotContain("Return the integers from 0 through 255", json, StringComparison.Ordinal);
            Assert.DoesNotContain("<sample>", json, StringComparison.Ordinal);
        }
    }

    private static ResourceSnapshot Resource() => new(1, 1, 1, 1, 1, null);

    private static string FindRepositoryRoot()
    {
        var directory = new DirectoryInfo(AppContext.BaseDirectory);
        while (directory is not null && !File.Exists(Path.Combine(directory.FullName, "ClipForge.slnx")))
            directory = directory.Parent;
        return directory?.FullName ?? throw new DirectoryNotFoundException("ClipForge repository root not found.");
    }

    private static InferenceBenchmarkManifest Manifest(string payloadHash) => new(
        InferenceBenchmarkProtocol.CurrentVersion,
        "baseline",
        new string('1', 40),
        new("Windows 11", "ROCm/HIP gfx1200", "driver-1", "RX 9060 XT", "runner-1",
            16L * 1024 * 1024 * 1024, 8L * 1024 * 1024 * 1024, null, null,
            "counter unavailable in test", []),
        new("qwen3.5:4b", "digest", "qwen3.5", "Q4_K_M", 0),
        new("auto", "F16", 8192, null, 1024, 1, 1, "5m", 2048, 0, false, 33, 0),
        [
            new("cold-load", "cold", "payload.json", payloadHash, 3),
            new("decode-fixed", "warm", "payload.json", payloadHash, 5)
        ]);
}
