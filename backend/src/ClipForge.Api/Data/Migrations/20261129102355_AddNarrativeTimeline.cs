using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddNarrativeTimeline : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "TimelineMusicAssets",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    ProductionProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Title = table.Column<string>(type: "TEXT", nullable: false),
                    Creator = table.Column<string>(type: "TEXT", nullable: false),
                    License = table.Column<string>(type: "TEXT", nullable: false),
                    Authorization = table.Column<string>(type: "TEXT", nullable: false),
                    SourceUrl = table.Column<string>(type: "TEXT", nullable: true),
                    Sha256 = table.Column<string>(type: "TEXT", nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TimelineMusicAssets", x => x.Id);
                    table.ForeignKey(
                        name: "FK_TimelineMusicAssets_ProductionProjects_ProductionProjectId",
                        column: x => x.ProductionProjectId,
                        principalTable: "ProductionProjects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "TimelineRevisions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    ProductionProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    NarrationRevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    ScriptRevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Number = table.Column<int>(type: "INTEGER", nullable: false),
                    DocumentJson = table.Column<string>(type: "TEXT", nullable: false),
                    DocumentSha256 = table.Column<string>(type: "TEXT", nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TimelineRevisions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_TimelineRevisions_EnglishScriptRevisions_ScriptRevisionId",
                        column: x => x.ScriptRevisionId,
                        principalTable: "EnglishScriptRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_TimelineRevisions_NarrationRevisions_NarrationRevisionId",
                        column: x => x.NarrationRevisionId,
                        principalTable: "NarrationRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_TimelineRevisions_ProductionProjects_ProductionProjectId",
                        column: x => x.ProductionProjectId,
                        principalTable: "ProductionProjects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "TimelineOutputs",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    RevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Mode = table.Column<string>(type: "TEXT", nullable: false),
                    VideoSha256 = table.Column<string>(type: "TEXT", nullable: false),
                    RelativePath = table.Column<string>(type: "TEXT", nullable: false),
                    DurationFrames = table.Column<int>(type: "INTEGER", nullable: false),
                    Width = table.Column<int>(type: "INTEGER", nullable: false),
                    Height = table.Column<int>(type: "INTEGER", nullable: false),
                    ReusedScenes = table.Column<int>(type: "INTEGER", nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TimelineOutputs", x => x.Id);
                    table.ForeignKey(
                        name: "FK_TimelineOutputs_TimelineRevisions_RevisionId",
                        column: x => x.RevisionId,
                        principalTable: "TimelineRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "TimelineOutputReviews",
                columns: table => new
                {
                    OutputId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Decision = table.Column<string>(type: "TEXT", nullable: false),
                    Reason = table.Column<string>(type: "TEXT", nullable: true),
                    ReviewedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TimelineOutputReviews", x => x.OutputId);
                    table.ForeignKey(
                        name: "FK_TimelineOutputReviews_TimelineOutputs_OutputId",
                        column: x => x.OutputId,
                        principalTable: "TimelineOutputs",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "TimelineWorks",
                columns: table => new
                {
                    JobId = table.Column<Guid>(type: "TEXT", nullable: false),
                    RevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Mode = table.Column<string>(type: "TEXT", nullable: false),
                    OutputId = table.Column<Guid>(type: "TEXT", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TimelineWorks", x => x.JobId);
                    table.ForeignKey(
                        name: "FK_TimelineWorks_Jobs_JobId",
                        column: x => x.JobId,
                        principalTable: "Jobs",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_TimelineWorks_TimelineOutputs_OutputId",
                        column: x => x.OutputId,
                        principalTable: "TimelineOutputs",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_TimelineWorks_TimelineRevisions_RevisionId",
                        column: x => x.RevisionId,
                        principalTable: "TimelineRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "TimelineOperations",
                columns: table => new
                {
                    Id = table.Column<long>(type: "INTEGER", nullable: false)
                        .Annotation("Sqlite:Autoincrement", true),
                    ProductionProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    RevisionId = table.Column<Guid>(type: "TEXT", nullable: true),
                    JobId = table.Column<Guid>(type: "TEXT", nullable: true),
                    OutputId = table.Column<Guid>(type: "TEXT", nullable: true),
                    MusicId = table.Column<Guid>(type: "TEXT", nullable: true),
                    IdempotencyKey = table.Column<string>(type: "TEXT", nullable: false),
                    Fingerprint = table.Column<string>(type: "TEXT", nullable: false),
                    Action = table.Column<string>(type: "TEXT", nullable: false),
                    RequestId = table.Column<string>(type: "TEXT", nullable: false),
                    AgentRunId = table.Column<string>(type: "TEXT", nullable: true),
                    Skill = table.Column<string>(type: "TEXT", nullable: true),
                    SkillVersion = table.Column<string>(type: "TEXT", nullable: true),
                    Confirmed = table.Column<bool>(type: "INTEGER", nullable: true),
                    Reason = table.Column<string>(type: "TEXT", nullable: true),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TimelineOperations", x => x.Id);
                    table.ForeignKey(
                        name: "FK_TimelineOperations_ProductionProjects_ProductionProjectId",
                        column: x => x.ProductionProjectId,
                        principalTable: "ProductionProjects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_TimelineOperations_TimelineMusicAssets_MusicId",
                        column: x => x.MusicId,
                        principalTable: "TimelineMusicAssets",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_TimelineOperations_TimelineOutputs_OutputId",
                        column: x => x.OutputId,
                        principalTable: "TimelineOutputs",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_TimelineOperations_TimelineRevisions_RevisionId",
                        column: x => x.RevisionId,
                        principalTable: "TimelineRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_TimelineOperations_TimelineWorks_JobId",
                        column: x => x.JobId,
                        principalTable: "TimelineWorks",
                        principalColumn: "JobId",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateIndex(
                name: "IX_TimelineMusicAssets_ProductionProjectId",
                table: "TimelineMusicAssets",
                column: "ProductionProjectId");

            migrationBuilder.CreateIndex(
                name: "IX_TimelineOperations_IdempotencyKey",
                table: "TimelineOperations",
                column: "IdempotencyKey",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_TimelineOperations_JobId",
                table: "TimelineOperations",
                column: "JobId");

            migrationBuilder.CreateIndex(
                name: "IX_TimelineOperations_MusicId",
                table: "TimelineOperations",
                column: "MusicId");

            migrationBuilder.CreateIndex(
                name: "IX_TimelineOperations_OutputId",
                table: "TimelineOperations",
                column: "OutputId");

            migrationBuilder.CreateIndex(
                name: "IX_TimelineOperations_ProductionProjectId_Id",
                table: "TimelineOperations",
                columns: new[] { "ProductionProjectId", "Id" });

            migrationBuilder.CreateIndex(
                name: "IX_TimelineOperations_RevisionId",
                table: "TimelineOperations",
                column: "RevisionId");

            migrationBuilder.CreateIndex(
                name: "IX_TimelineOutputs_RevisionId_Mode",
                table: "TimelineOutputs",
                columns: new[] { "RevisionId", "Mode" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_TimelineRevisions_NarrationRevisionId",
                table: "TimelineRevisions",
                column: "NarrationRevisionId");

            migrationBuilder.CreateIndex(
                name: "IX_TimelineRevisions_ProductionProjectId_Number",
                table: "TimelineRevisions",
                columns: new[] { "ProductionProjectId", "Number" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_TimelineRevisions_ScriptRevisionId",
                table: "TimelineRevisions",
                column: "ScriptRevisionId");

            migrationBuilder.CreateIndex(
                name: "IX_TimelineWorks_OutputId",
                table: "TimelineWorks",
                column: "OutputId");

            migrationBuilder.CreateIndex(
                name: "IX_TimelineWorks_RevisionId",
                table: "TimelineWorks",
                column: "RevisionId");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "TimelineOperations");

            migrationBuilder.DropTable(
                name: "TimelineOutputReviews");

            migrationBuilder.DropTable(
                name: "TimelineMusicAssets");

            migrationBuilder.DropTable(
                name: "TimelineWorks");

            migrationBuilder.DropTable(
                name: "TimelineOutputs");

            migrationBuilder.DropTable(
                name: "TimelineRevisions");
        }
    }
}
