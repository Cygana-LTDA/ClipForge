using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddAnalysisPipeline : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<Guid>(
                name: "AnalysisRunId",
                table: "Jobs",
                type: "TEXT",
                nullable: true);

            migrationBuilder.CreateTable(
                name: "AnalysisRuns",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    ProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    TranscriptRevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Status = table.Column<string>(type: "TEXT", maxLength: 30, nullable: false),
                    Provider = table.Column<string>(type: "TEXT", maxLength: 50, nullable: false),
                    Model = table.Column<string>(type: "TEXT", maxLength: 150, nullable: false),
                    PromptVersion = table.Column<string>(type: "TEXT", maxLength: 100, nullable: false),
                    RubricVersion = table.Column<string>(type: "TEXT", maxLength: 100, nullable: false),
                    CandidateSchemaVersion = table.Column<int>(type: "INTEGER", nullable: false),
                    ContentType = table.Column<string>(type: "TEXT", maxLength: 50, nullable: false),
                    ConfigurationJson = table.Column<string>(type: "TEXT", nullable: false),
                    RequestedCandidateCount = table.Column<int>(type: "INTEGER", nullable: false),
                    TranscriptFingerprint = table.Column<string>(type: "TEXT", maxLength: 64, nullable: false),
                    PromptFingerprint = table.Column<string>(type: "TEXT", maxLength: 64, nullable: false),
                    ModelFingerprint = table.Column<string>(type: "TEXT", maxLength: 64, nullable: false),
                    ChunkingFingerprint = table.Column<string>(type: "TEXT", maxLength: 64, nullable: false),
                    ConfigurationFingerprint = table.Column<string>(type: "TEXT", maxLength: 64, nullable: false),
                    AnalysisFingerprint = table.Column<string>(type: "TEXT", maxLength: 64, nullable: false),
                    RawResponsePolicy = table.Column<string>(type: "TEXT", maxLength: 50, nullable: false),
                    ErrorMessage = table.Column<string>(type: "TEXT", maxLength: 2000, nullable: true),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false),
                    StartedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: true),
                    CompletedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: true),
                    UpdatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_AnalysisRuns", x => x.Id);
                    table.ForeignKey(
                        name: "FK_AnalysisRuns_Projects_ProjectId",
                        column: x => x.ProjectId,
                        principalTable: "Projects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_AnalysisRuns_TranscriptRevisions_TranscriptRevisionId",
                        column: x => x.TranscriptRevisionId,
                        principalTable: "TranscriptRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "AnalysisChunks",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    AnalysisRunId = table.Column<Guid>(type: "TEXT", nullable: false),
                    WindowIndex = table.Column<int>(type: "INTEGER", nullable: false),
                    StartWordIndex = table.Column<int>(type: "INTEGER", nullable: false),
                    EndWordIndex = table.Column<int>(type: "INTEGER", nullable: false),
                    Status = table.Column<string>(type: "TEXT", maxLength: 30, nullable: false),
                    Attempts = table.Column<int>(type: "INTEGER", nullable: false),
                    Checksum = table.Column<string>(type: "TEXT", maxLength: 64, nullable: false),
                    CandidateCount = table.Column<int>(type: "INTEGER", nullable: false),
                    ValidationErrorsJson = table.Column<string>(type: "TEXT", nullable: true),
                    ErrorMessage = table.Column<string>(type: "TEXT", maxLength: 2000, nullable: true),
                    TotalDurationNanoseconds = table.Column<long>(type: "INTEGER", nullable: false),
                    LoadDurationNanoseconds = table.Column<long>(type: "INTEGER", nullable: false),
                    PromptTokens = table.Column<int>(type: "INTEGER", nullable: false),
                    CachedPromptTokens = table.Column<int>(type: "INTEGER", nullable: false),
                    OutputTokens = table.Column<int>(type: "INTEGER", nullable: false),
                    StartedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: true),
                    CompletedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_AnalysisChunks", x => x.Id);
                    table.ForeignKey(
                        name: "FK_AnalysisChunks_AnalysisRuns_AnalysisRunId",
                        column: x => x.AnalysisRunId,
                        principalTable: "AnalysisRuns",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "ClipCandidates",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    AnalysisRunId = table.Column<Guid>(type: "TEXT", nullable: false),
                    TranscriptRevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    SourceChunkIndex = table.Column<int>(type: "INTEGER", nullable: false),
                    SourceCandidateIndex = table.Column<int>(type: "INTEGER", nullable: false),
                    StartWordIndex = table.Column<int>(type: "INTEGER", nullable: false),
                    EndWordIndex = table.Column<int>(type: "INTEGER", nullable: false),
                    StartSeconds = table.Column<double>(type: "REAL", nullable: false),
                    EndSeconds = table.Column<double>(type: "REAL", nullable: false),
                    Title = table.Column<string>(type: "TEXT", maxLength: 120, nullable: false),
                    Hook = table.Column<string>(type: "TEXT", maxLength: 400, nullable: false),
                    Justification = table.Column<string>(type: "TEXT", maxLength: 500, nullable: false),
                    NarrativeRecipe = table.Column<string>(type: "TEXT", maxLength: 30, nullable: false),
                    NarrativeElementsJson = table.Column<string>(type: "TEXT", nullable: false),
                    EvidenceJson = table.Column<string>(type: "TEXT", nullable: false),
                    EditorialScore = table.Column<double>(type: "REAL", nullable: true),
                    HookStrengthScore = table.Column<double>(type: "REAL", nullable: false),
                    SelfContainmentScore = table.Column<double>(type: "REAL", nullable: false),
                    PayoffScore = table.Column<double>(type: "REAL", nullable: false),
                    ClarityScore = table.Column<double>(type: "REAL", nullable: false),
                    ValueScore = table.Column<double>(type: "REAL", nullable: false),
                    PacingScore = table.Column<double>(type: "REAL", nullable: false),
                    ContentFitScore = table.Column<double>(type: "REAL", nullable: false),
                    ObjectiveSignalsJson = table.Column<string>(type: "TEXT", nullable: false),
                    SpokenWordCount = table.Column<int>(type: "INTEGER", nullable: false),
                    SpeechCoverageRatio = table.Column<double>(type: "REAL", nullable: false),
                    DeduplicationGroupId = table.Column<Guid>(type: "TEXT", nullable: true),
                    DeduplicationState = table.Column<string>(type: "TEXT", maxLength: 30, nullable: false),
                    DeduplicationReason = table.Column<string>(type: "TEXT", maxLength: 200, nullable: true),
                    ReviewState = table.Column<string>(type: "TEXT", maxLength: 30, nullable: false),
                    PromotedClipId = table.Column<Guid>(type: "TEXT", nullable: true),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ClipCandidates", x => x.Id);
                    table.ForeignKey(
                        name: "FK_ClipCandidates_AnalysisRuns_AnalysisRunId",
                        column: x => x.AnalysisRunId,
                        principalTable: "AnalysisRuns",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_ClipCandidates_Clips_PromotedClipId",
                        column: x => x.PromotedClipId,
                        principalTable: "Clips",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.SetNull);
                    table.ForeignKey(
                        name: "FK_ClipCandidates_TranscriptRevisions_TranscriptRevisionId",
                        column: x => x.TranscriptRevisionId,
                        principalTable: "TranscriptRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateIndex(
                name: "IX_Jobs_AnalysisRunId",
                table: "Jobs",
                column: "AnalysisRunId",
                unique: true,
                filter: "\"AnalysisRunId\" IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "IX_AnalysisChunks_AnalysisRunId_WindowIndex",
                table: "AnalysisChunks",
                columns: new[] { "AnalysisRunId", "WindowIndex" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_AnalysisRuns_AnalysisFingerprint",
                table: "AnalysisRuns",
                column: "AnalysisFingerprint",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_AnalysisRuns_ProjectId_CreatedAt",
                table: "AnalysisRuns",
                columns: new[] { "ProjectId", "CreatedAt" });

            migrationBuilder.CreateIndex(
                name: "IX_AnalysisRuns_TranscriptRevisionId",
                table: "AnalysisRuns",
                column: "TranscriptRevisionId");

            migrationBuilder.CreateIndex(
                name: "IX_ClipCandidates_AnalysisRunId_DeduplicationState",
                table: "ClipCandidates",
                columns: new[] { "AnalysisRunId", "DeduplicationState" });

            migrationBuilder.CreateIndex(
                name: "IX_ClipCandidates_AnalysisRunId_SourceChunkIndex_SourceCandidateIndex",
                table: "ClipCandidates",
                columns: new[] { "AnalysisRunId", "SourceChunkIndex", "SourceCandidateIndex" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_ClipCandidates_PromotedClipId",
                table: "ClipCandidates",
                column: "PromotedClipId",
                unique: true,
                filter: "\"PromotedClipId\" IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "IX_ClipCandidates_TranscriptRevisionId",
                table: "ClipCandidates",
                column: "TranscriptRevisionId");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "AnalysisChunks");

            migrationBuilder.DropTable(
                name: "ClipCandidates");

            migrationBuilder.DropTable(
                name: "AnalysisRuns");

            migrationBuilder.DropIndex(
                name: "IX_Jobs_AnalysisRunId",
                table: "Jobs");

            migrationBuilder.DropColumn(
                name: "AnalysisRunId",
                table: "Jobs");
        }
    }
}
