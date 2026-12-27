using System.Reflection.Metadata;
using System.Reflection.PortableExecutable;
using ClipForge.Core.Transcripts;

namespace ClipForge.Core.Tests;

/// <summary>The Core receives what it needs already read (docs/index.html#arquitetura). The compiled program is what is looked at, so
/// neither a comment nor a full name in the middle of a line gets in the way.</summary>
public sealed class CoreBoundaryTests
{
    private static readonly string[] Closed = ["System.IO.File", "System.IO.FileStream", "System.IO.FileInfo", "System.IO.Directory", "System.IO.DirectoryInfo",
        "System.IO.DriveInfo", "System.IO.StreamReader", "System.IO.StreamWriter", "System.Diagnostics.Process"];

    [Fact]
    public void The_core_opens_no_file_program_or_connection()
    {
        using var program = new PEReader(File.OpenRead(typeof(TranscriptSnapshot).Assembly.Location));
        var metadata = program.GetMetadataReader();
        var used = metadata.TypeReferences.Select(metadata.GetTypeReference)
            .Select(type => $"{metadata.GetString(type.Namespace)}.{metadata.GetString(type.Name)}").ToArray();
        Assert.Contains("System.Text.Json.JsonSerializer", used);
        var opened = used.Where(name => Closed.Contains(name) || name.StartsWith("System.Net.") || name.StartsWith("Microsoft.")).ToArray();
        Assert.True(opened.Length == 0, $"O Core passou a usar {string.Join(", ", opened)}. Quem lê e abre é a API: receba o conteúdo já lido.");
    }
}
