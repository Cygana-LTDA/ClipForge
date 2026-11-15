using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddCaptionStylePresets : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "CaptionStyle",
                table: "Clips",
                type: "TEXT",
                maxLength: 30,
                nullable: false,
                defaultValue: "karaoke");

            migrationBuilder.AddColumn<string>(
                name: "CaptionStyleOptionsJson",
                table: "Clips",
                type: "TEXT",
                maxLength: 1000,
                nullable: false,
                defaultValue: "{}");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "CaptionStyle",
                table: "Clips");

            migrationBuilder.DropColumn(
                name: "CaptionStyleOptionsJson",
                table: "Clips");
        }
    }
}
