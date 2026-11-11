using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddInferenceAttemptTelemetry : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<long>(
                name: "EvalDurationNanoseconds",
                table: "AnalysisChunks",
                type: "INTEGER",
                nullable: false,
                defaultValue: 0L);

            migrationBuilder.AddColumn<long>(
                name: "PromptEvalDurationNanoseconds",
                table: "AnalysisChunks",
                type: "INTEGER",
                nullable: false,
                defaultValue: 0L);

            migrationBuilder.CreateTable(
                name: "AnalysisInferenceAttempts",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    AnalysisChunkId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Attempt = table.Column<int>(type: "INTEGER", nullable: false),
                    Kind = table.Column<string>(type: "TEXT", maxLength: 30, nullable: false),
                    DoneReason = table.Column<string>(type: "TEXT", maxLength: 50, nullable: true),
                    TotalDurationNanoseconds = table.Column<long>(type: "INTEGER", nullable: false),
                    LoadDurationNanoseconds = table.Column<long>(type: "INTEGER", nullable: false),
                    PromptEvalDurationNanoseconds = table.Column<long>(type: "INTEGER", nullable: false),
                    EvalDurationNanoseconds = table.Column<long>(type: "INTEGER", nullable: false),
                    OverheadDurationNanoseconds = table.Column<long>(type: "INTEGER", nullable: false),
                    PromptTokens = table.Column<int>(type: "INTEGER", nullable: false),
                    CachedPromptTokens = table.Column<int>(type: "INTEGER", nullable: false),
                    UncachedPromptTokens = table.Column<int>(type: "INTEGER", nullable: false),
                    OutputTokens = table.Column<int>(type: "INTEGER", nullable: false),
                    CacheHitRatio = table.Column<double>(type: "REAL", nullable: true),
                    PrefillTokensPerSecond = table.Column<double>(type: "REAL", nullable: true),
                    DecodeTokensPerSecond = table.Column<double>(type: "REAL", nullable: true),
                    DecodeMillisecondsPerToken = table.Column<double>(type: "REAL", nullable: true),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_AnalysisInferenceAttempts", x => x.Id);
                    table.ForeignKey(
                        name: "FK_AnalysisInferenceAttempts_AnalysisChunks_AnalysisChunkId",
                        column: x => x.AnalysisChunkId,
                        principalTable: "AnalysisChunks",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_AnalysisInferenceAttempts_AnalysisChunkId_Attempt",
                table: "AnalysisInferenceAttempts",
                columns: new[] { "AnalysisChunkId", "Attempt" },
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "AnalysisInferenceAttempts");

            migrationBuilder.DropColumn(
                name: "EvalDurationNanoseconds",
                table: "AnalysisChunks");

            migrationBuilder.DropColumn(
                name: "PromptEvalDurationNanoseconds",
                table: "AnalysisChunks");
        }
    }
}
