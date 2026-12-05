
using System.Text.Json;
using System.Text.Json.Serialization;

namespace ClipForge.Api.Services.Radar;

internal sealed class RadarDateTimeJsonConverter : JsonConverter<DateTimeOffset>
{
    public override DateTimeOffset Read(ref Utf8JsonReader reader, Type type, JsonSerializerOptions options)
    {
        // Historical research dates must round-trip independently of the API host's time zone.
        if (reader.TokenType == JsonTokenType.String && reader.TryGetDateTimeOffset(out var timestamp))
        {
            var value = reader.GetString()!;
            if (value.EndsWith('Z') || value.Length > 6 && value[^6] is '+' or '-' && value[^3] == ':')
                return timestamp;
        }
        throw new JsonException("Use data ISO 8601 com fuso na pesquisa e em suas consultas.");
    }

    public override void Write(Utf8JsonWriter writer, DateTimeOffset value, JsonSerializerOptions options) =>
        writer.WriteStringValue(value);
}
