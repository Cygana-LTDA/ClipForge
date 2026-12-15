using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddNarrationTranscripts : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "NarrationTranscripts",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    ProductionProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    NarrationRevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    SourceSha256 = table.Column<string>(type: "TEXT", maxLength: 64, nullable: false),
                    SchemaVersion = table.Column<int>(type: "INTEGER", nullable: false),
                    ContentHash = table.Column<string>(type: "TEXT", maxLength: 64, nullable: false),
                    JsonPath = table.Column<string>(type: "TEXT", nullable: false),
                    SrtPath = table.Column<string>(type: "TEXT", nullable: false),
                    Language = table.Column<string>(type: "TEXT", maxLength: 20, nullable: false),
                    Model = table.Column<string>(type: "TEXT", maxLength: 100, nullable: false),
                    ModelConfigurationJson = table.Column<string>(type: "TEXT", nullable: false),
                    DurationSeconds = table.Column<double>(type: "REAL", nullable: false),
                    WordCount = table.Column<int>(type: "INTEGER", nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_NarrationTranscripts", x => x.Id);
                    table.ForeignKey(
                        name: "FK_NarrationTranscripts_NarrationRevisions_NarrationRevisionId",
                        column: x => x.NarrationRevisionId,
                        principalTable: "NarrationRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_NarrationTranscripts_ProductionProjects_ProductionProjectId",
                        column: x => x.ProductionProjectId,
                        principalTable: "ProductionProjects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "NarrationTranscriptionWork",
                columns: table => new
                {
                    JobId = table.Column<Guid>(type: "TEXT", nullable: false),
                    ProductionProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    NarrationRevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    ResultTranscriptId = table.Column<Guid>(type: "TEXT", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_NarrationTranscriptionWork", x => x.JobId);
                    table.ForeignKey(
                        name: "FK_NarrationTranscriptionWork_Jobs_JobId",
                        column: x => x.JobId,
                        principalTable: "Jobs",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_NarrationTranscriptionWork_NarrationRevisions_NarrationRevisionId",
                        column: x => x.NarrationRevisionId,
                        principalTable: "NarrationRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_NarrationTranscriptionWork_NarrationTranscripts_ResultTranscriptId",
                        column: x => x.ResultTranscriptId,
                        principalTable: "NarrationTranscripts",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_NarrationTranscriptionWork_ProductionProjects_ProductionProjectId",
                        column: x => x.ProductionProjectId,
                        principalTable: "ProductionProjects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateIndex(
                name: "IX_NarrationTranscriptionWork_NarrationRevisionId",
                table: "NarrationTranscriptionWork",
                column: "NarrationRevisionId");

            migrationBuilder.CreateIndex(
                name: "IX_NarrationTranscriptionWork_ProductionProjectId",
                table: "NarrationTranscriptionWork",
                column: "ProductionProjectId");

            migrationBuilder.CreateIndex(
                name: "IX_NarrationTranscriptionWork_ResultTranscriptId",
                table: "NarrationTranscriptionWork",
                column: "ResultTranscriptId");

            migrationBuilder.CreateIndex(
                name: "IX_NarrationTranscripts_NarrationRevisionId",
                table: "NarrationTranscripts",
                column: "NarrationRevisionId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_NarrationTranscripts_ProductionProjectId",
                table: "NarrationTranscripts",
                column: "ProductionProjectId");

            migrationBuilder.CreateIndex(
                name: "IX_NarrationTranscripts_SourceSha256",
                table: "NarrationTranscripts",
                column: "SourceSha256");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "NarrationTranscriptionWork");

            migrationBuilder.DropTable(
                name: "NarrationTranscripts");
        }
    }
}
