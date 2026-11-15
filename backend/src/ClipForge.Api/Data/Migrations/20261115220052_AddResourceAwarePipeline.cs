using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddResourceAwarePipeline : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "StageTimingsJson",
                table: "Jobs",
                type: "TEXT",
                maxLength: 4000,
                nullable: false,
                defaultValue: "{}");

            migrationBuilder.AddColumn<string>(
                name: "ProductionKey",
                table: "Clips",
                type: "TEXT",
                maxLength: 64,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "StageTimingsJson",
                table: "AnalysisRuns",
                type: "TEXT",
                maxLength: 4000,
                nullable: false,
                defaultValue: "{}");

            migrationBuilder.CreateIndex(
                name: "IX_Clips_ProductionKey",
                table: "Clips",
                column: "ProductionKey",
                unique: true,
                filter: "\"ProductionKey\" IS NOT NULL");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropIndex(
                name: "IX_Clips_ProductionKey",
                table: "Clips");

            migrationBuilder.DropColumn(
                name: "StageTimingsJson",
                table: "Jobs");

            migrationBuilder.DropColumn(
                name: "ProductionKey",
                table: "Clips");

            migrationBuilder.DropColumn(
                name: "StageTimingsJson",
                table: "AnalysisRuns");
        }
    }
}
