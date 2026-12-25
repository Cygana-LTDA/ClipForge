using System.Text.Json;
using static System.FormattableString;

namespace ClipForge.Core.Animation;

/// <summary>
/// A leg of a map.route that the border of the map cuts in two, told before the render (docs/index.html#animacao-caminho).
/// Only when the longitude in the middle of the map is in the document or fixed: the whole world (10° E without
/// centerLongitude) or a centerLongitude. Framing countries without one needs the atlas, and whether a stop falls off the
/// framed map needs the projection: both stay with the render. TypeScript twin: animation/src/validate/route.ts.
/// </summary>
internal static class AnimationRouteCheck
{
    /// <summary>Of fitProjection: the whole world is centered on 10° E.</summary>
    private const double WorldMiddle = 10;

    /// <summary>So close to the border, the side a stop falls on is the drawing's to say.</summary>
    private const double Edge = 179.9;

    /// <summary>Props as written in the document; what the schema refuses is skipped here, it has its own error.</summary>
    internal static IEnumerable<(string Pointer, string Message, string Hint)> Wrong(string id, JsonElement props)
    {
        if (id != "map.route" || props.ValueKind != JsonValueKind.Object ||
            !props.TryGetProperty("stops", out var stops) || stops.ValueKind != JsonValueKind.Array ||
            // Azimuthal has no side border: its edge is the far side of the globe.
            (props.TryGetProperty("projection", out var projection) && projection.ValueKind == JsonValueKind.String && projection.GetString() == "azimuthal-equal-area"))
        {
            yield break;
        }

        var center = WorldMiddle;
        if (props.TryGetProperty("centerLongitude", out var written))
        {
            if (Longitude(written) is not { } value) yield break;
            center = value;
        }
        else if (props.TryGetProperty("focus", out var focus) && focus.ValueKind == JsonValueKind.Array && focus.GetArrayLength() > 0)
        {
            yield break;
        }

        double? before = null;
        var i = 0;
        foreach (var stop in stops.EnumerateArray())
        {
            var lon = stop.ValueKind == JsonValueKind.Object && stop.TryGetProperty("lon", out var element) ? Longitude(element) : null;
            if (before is { } a && lon is { } b)
            {
                var (from, to) = (Wrap(a - center), Wrap(b - center));
                if (Math.Abs(from) <= Edge && Math.Abs(to) <= Edge && Math.Abs(to - from) > 180)
                {
                    var middle = Math.Floor(Wrap(a + Wrap(b - a) / 2) / 10 + 0.5) * 10;
                    yield return (Invariant($"/stops/{i}"),
                        Invariant($"A rota cruza a borda do mapa entre as paradas {i} e {i + 1} e sairia partida em duas."),
                        Invariant($"Gire o mapa: centerLongitude {middle}, o mesmo no map.reveal que estiver por baixo."));
                }
            }

            before = lon;
            i++;
        }
    }

    private static double? Longitude(JsonElement value) =>
        value.ValueKind == JsonValueKind.Number && value.TryGetDouble(out var number) && number is >= -180 and <= 180 ? number : null;

    private static double Wrap(double degrees) => degrees - 360 * Math.Floor((degrees + 180) / 360);
}
