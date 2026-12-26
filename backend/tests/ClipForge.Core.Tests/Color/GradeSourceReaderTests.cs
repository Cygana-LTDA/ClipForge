using ClipForge.Core.Color;

namespace ClipForge.Core.Tests.Color;

/// <summary>What ffprobe answers, read by the Edição and by the vertical ad.</summary>
public sealed class GradeSourceReaderTests
{
    [Fact]
    public void TheMarksOfARecordingAreReadAsTheFileGivesThem()
    {
        var phone = GradeSourceReader.Read("""
            {"frames":[{"side_data_list":[{"side_data_type":"Content light level metadata","max_content":1200,"max_average":300},{"side_data_type":"Mastering display metadata","max_luminance":"10000000/10000"}]}],
             "streams":[{"pix_fmt":"yuv420p10le","color_range":"tv","color_space":"bt2020nc","color_transfer":"smpte2084","color_primaries":"bt2020","tags":{"handler_name":"x"}}],
             "format":{"tags":{"com.apple.quicktime.make":"Apple","com.apple.quicktime.model":"iPhone"}}}
            """);
        Assert.Equal(new GradeSource("smpte2084", "bt2020", "bt2020nc", "tv", 10, "Apple", "iPhone", 1200, 1000), phone);
        Assert.Equal("hdr", GradeSources.Detect(phone)!.Type);
        // An Alpha names itself only by the format of its file.
        var alpha = GradeSourceReader.Read("""{"streams":[{"pix_fmt":"yuv422p10le","color_range":"pc","color_space":"unknown"}],"format":{"tags":{"major_brand":"XAVC"}}}""");
        Assert.Equal("XAVC", alpha.Brand);
        Assert.Contains("s-log3-cine", GradeSources.Detect(alpha)!.Profiles);
        // Nothing said, or said wrongly, is not known: it is not ordinary colour either.
        Assert.Equal(new GradeSource(null, null, null, null, 8, null, null, null, null), GradeSourceReader.Read(
            """{"streams":[{"pix_fmt":"yuv420p","color_space":"unknown","side_data_list":[{"max_content":"1/0"},{"max_luminance":"muita"}]}]}"""));
        Assert.Null(GradeSourceReader.Read("{}").BitDepth);
    }
}
