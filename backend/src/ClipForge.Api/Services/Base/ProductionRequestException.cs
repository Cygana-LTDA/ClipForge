namespace ClipForge.Api.Services.Base;

public sealed class ProductionRequestException(int statusCode, string code, string message) : Exception(message)
{
    public int StatusCode { get; } = statusCode;
    public string Code { get; } = code;
}
