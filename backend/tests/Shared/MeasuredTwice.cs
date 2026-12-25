using Xunit.Abstractions;
using Xunit.Sdk;

namespace ClipForge.Tests.Shared;

/// <summary>
/// With CLIPFORGE_TESTS_TWICE, runs the chosen tests twice in the same process: scripts/run_tests.py times a slow new test
/// again by itself, and the first pass pays for the JIT, the database and the libraries that the others had already
/// loaded in the whole suite (docs/index.html#tempo-dos-testes-novos). Without it, the order is that of xUnit.
/// </summary>
public sealed class MeasuredTwice(IMessageSink diagnostics) : ITestCaseOrderer
{
    private readonly DefaultTestCaseOrderer _xunit = new(diagnostics);

    public IEnumerable<TTestCase> OrderTestCases<TTestCase>(IEnumerable<TTestCase> testCases) where TTestCase : ITestCase =>
        Passes([.. _xunit.OrderTestCases(testCases)], Environment.GetEnvironmentVariable("CLIPFORGE_TESTS_TWICE") == "1");

    internal static List<T> Passes<T>(List<T> ordered, bool twice) => twice ? [.. ordered, .. ordered] : ordered;
}
