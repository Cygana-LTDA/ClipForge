using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddEditorialRanking : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "RankingExplanationJson",
                table: "ClipCandidates",
                type: "TEXT",
                nullable: false,
                defaultValue: "{}");

            migrationBuilder.AddColumn<string>(
                name: "RankingPolicyFingerprint",
                table: "ClipCandidates",
                type: "TEXT",
                maxLength: 64,
                nullable: false,
                defaultValue: "");

            migrationBuilder.AddColumn<string>(
                name: "RankingPolicyVersion",
                table: "ClipCandidates",
                type: "TEXT",
                maxLength: 100,
                nullable: false,
                defaultValue: "");

            migrationBuilder.AddColumn<int>(
                name: "RankingPosition",
                table: "ClipCandidates",
                type: "INTEGER",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "RankingState",
                table: "ClipCandidates",
                type: "TEXT",
                maxLength: 30,
                nullable: false,
                defaultValue: "pending");

            migrationBuilder.AddColumn<string>(
                name: "AudioSignalError",
                table: "AnalysisRuns",
                type: "TEXT",
                maxLength: 1000,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "AudioSignalStatus",
                table: "AnalysisRuns",
                type: "TEXT",
                maxLength: 30,
                nullable: false,
                defaultValue: "pending");

            migrationBuilder.AddColumn<string>(
                name: "ContentTypeSource",
                table: "AnalysisRuns",
                type: "TEXT",
                maxLength: 30,
                nullable: false,
                defaultValue: "automatic_suggestion");

            migrationBuilder.AddColumn<string>(
                name: "EffectiveContentType",
                table: "AnalysisRuns",
                type: "TEXT",
                maxLength: 50,
                nullable: false,
                defaultValue: "generic");

            migrationBuilder.AddColumn<string>(
                name: "ObjectiveSignalVersion",
                table: "AnalysisRuns",
                type: "TEXT",
                maxLength: 100,
                nullable: false,
                defaultValue: "");

            migrationBuilder.AddColumn<string>(
                name: "RankingPolicyFingerprint",
                table: "AnalysisRuns",
                type: "TEXT",
                maxLength: 64,
                nullable: false,
                defaultValue: "");

            migrationBuilder.AddColumn<string>(
                name: "RankingPolicyVersion",
                table: "AnalysisRuns",
                type: "TEXT",
                maxLength: 100,
                nullable: false,
                defaultValue: "");

            migrationBuilder.AddColumn<string>(
                name: "RankingRubricVersion",
                table: "AnalysisRuns",
                type: "TEXT",
                maxLength: 100,
                nullable: false,
                defaultValue: "");

            migrationBuilder.CreateIndex(
                name: "IX_ClipCandidates_AnalysisRunId_RankingState_RankingPosition",
                table: "ClipCandidates",
                columns: new[] { "AnalysisRunId", "RankingState", "RankingPosition" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropIndex(
                name: "IX_ClipCandidates_AnalysisRunId_RankingState_RankingPosition",
                table: "ClipCandidates");

            migrationBuilder.DropColumn(
                name: "RankingExplanationJson",
                table: "ClipCandidates");

            migrationBuilder.DropColumn(
                name: "RankingPolicyFingerprint",
                table: "ClipCandidates");

            migrationBuilder.DropColumn(
                name: "RankingPolicyVersion",
                table: "ClipCandidates");

            migrationBuilder.DropColumn(
                name: "RankingPosition",
                table: "ClipCandidates");

            migrationBuilder.DropColumn(
                name: "RankingState",
                table: "ClipCandidates");

            migrationBuilder.DropColumn(
                name: "AudioSignalError",
                table: "AnalysisRuns");

            migrationBuilder.DropColumn(
                name: "AudioSignalStatus",
                table: "AnalysisRuns");

            migrationBuilder.DropColumn(
                name: "ContentTypeSource",
                table: "AnalysisRuns");

            migrationBuilder.DropColumn(
                name: "EffectiveContentType",
                table: "AnalysisRuns");

            migrationBuilder.DropColumn(
                name: "ObjectiveSignalVersion",
                table: "AnalysisRuns");

            migrationBuilder.DropColumn(
                name: "RankingPolicyFingerprint",
                table: "AnalysisRuns");

            migrationBuilder.DropColumn(
                name: "RankingPolicyVersion",
                table: "AnalysisRuns");

            migrationBuilder.DropColumn(
                name: "RankingRubricVersion",
                table: "AnalysisRuns");
        }
    }
}
