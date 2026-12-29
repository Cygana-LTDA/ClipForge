using System.Security.Cryptography;

namespace ClipForge.Api.Services.Base;

/// <summary>The hash that identifies a stored content or a repeated request.</summary>
internal static class ContentDigest
{
    internal static string GetHash(byte[] content) => Convert.ToHexStringLower(SHA256.HashData(content));
}
