using System.Reflection;
using ClipForge.Tests.Shared;

namespace ClipForge.Core.Tests;

public sealed class MeasuredTwiceTests
{
    [Fact]
    public void The_second_measurement_runs_every_case_again_after_the_first_pass()
    {
        Assert.Equal(["a", "b", "a", "b"], MeasuredTwice.Passes(["a", "b"], twice: true));
        Assert.Equal(["a", "b"], MeasuredTwice.Passes(["a", "b"], twice: false));

        // xUnit only warns when it does not find the orderer, and the measurement would be a cold one again.
        var names = GetType().Assembly.GetCustomAttributesData().Single(data => data.AttributeType == typeof(TestCaseOrdererAttribute));
        Assert.Equal([typeof(MeasuredTwice).FullName, GetType().Assembly.GetName().Name],
            names.ConstructorArguments.Select(argument => (string?)argument.Value));
    }
}
