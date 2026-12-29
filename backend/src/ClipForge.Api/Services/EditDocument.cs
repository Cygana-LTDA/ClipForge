using System.Text.Json.Serialization;
using ClipForge.Api.Models;

namespace ClipForge.Api.Services;

public sealed record EditLayout(
    double Scale = 1,
    double PositionX = 0,
    double PositionY = 0,
    double CropX = 0,
    double CropY = 0,
    double CropWidth = 1,
    double CropHeight = 1);
public sealed record EditAudio(double Volume = 1, double FadeInSeconds = 0, double FadeOutSeconds = 0);
/// <param name="WordTimes">The person changed the text and wants each word to keep the time it was spoken at. Without it, a
/// changed cue is lit as a whole, which is how every cue saved before this field renders.</param>
public sealed record EditCaptionCue(string Id, double StartSeconds, double EndSeconds, string Text,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] bool? WordTimes = null);
public sealed record EditCaptions(bool Enabled, IReadOnlyList<EditCaptionCue> Cues,
    string Style = CaptionStyles.Karaoke, CaptionStyleOptions? StyleOptions = null);
public sealed record EditDocument(
    int SchemaVersion,
    double StartSeconds,
    double EndSeconds,
    EditLayout Layout,
    EditAudio Audio,
    EditCaptions Captions,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] ClipAppearance? Appearance = null);
