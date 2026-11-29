using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddNarrativeMedia : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "NarrationProfiles",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    ProductionProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Number = table.Column<int>(type: "INTEGER", nullable: false),
                    DocumentJson = table.Column<string>(type: "TEXT", nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_NarrationProfiles", x => x.Id);
                    table.ForeignKey(
                        name: "FK_NarrationProfiles_ProductionProjects_ProductionProjectId",
                        column: x => x.ProductionProjectId,
                        principalTable: "ProductionProjects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "VisualAssets",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    ProductionProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Kind = table.Column<string>(type: "TEXT", maxLength: 10, nullable: false),
                    Title = table.Column<string>(type: "TEXT", maxLength: 200, nullable: false),
                    Provider = table.Column<string>(type: "TEXT", maxLength: 10, nullable: false),
                    Creator = table.Column<string>(type: "TEXT", maxLength: 200, nullable: false),
                    SourceUrl = table.Column<string>(type: "TEXT", nullable: true),
                    License = table.Column<string>(type: "TEXT", nullable: false),
                    LicenseUrl = table.Column<string>(type: "TEXT", nullable: true),
                    AccessedAt = table.Column<DateOnly>(type: "TEXT", nullable: false),
                    Authorization = table.Column<string>(type: "TEXT", nullable: false),
                    Restrictions = table.Column<string>(type: "TEXT", nullable: true),
                    ReviewFlagsJson = table.Column<string>(type: "TEXT", nullable: false),
                    Sha256 = table.Column<string>(type: "TEXT", maxLength: 64, nullable: false),
                    Extension = table.Column<string>(type: "TEXT", maxLength: 6, nullable: false),
                    ByteLength = table.Column<long>(type: "INTEGER", nullable: false),
                    Width = table.Column<int>(type: "INTEGER", nullable: false),
                    Height = table.Column<int>(type: "INTEGER", nullable: false),
                    DurationSeconds = table.Column<double>(type: "REAL", nullable: true),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_VisualAssets", x => x.Id);
                    table.ForeignKey(
                        name: "FK_VisualAssets_ProductionProjects_ProductionProjectId",
                        column: x => x.ProductionProjectId,
                        principalTable: "ProductionProjects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "VisualAssetSearchCache",
                columns: table => new
                {
                    Id = table.Column<string>(type: "TEXT", maxLength: 64, nullable: false),
                    CachedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false),
                    ResultsJson = table.Column<string>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_VisualAssetSearchCache", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "NarrationRevisions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    ProductionProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    ScriptRevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    ProfileId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Number = table.Column<int>(type: "INTEGER", nullable: false),
                    AudioSha256 = table.Column<string>(type: "TEXT", nullable: false),
                    Frames = table.Column<long>(type: "INTEGER", nullable: false),
                    SampleRate = table.Column<int>(type: "INTEGER", nullable: false),
                    LoudnessLufs = table.Column<decimal>(type: "TEXT", nullable: false),
                    TruePeakDb = table.Column<decimal>(type: "TEXT", nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_NarrationRevisions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_NarrationRevisions_EnglishScriptRevisions_ScriptRevisionId",
                        column: x => x.ScriptRevisionId,
                        principalTable: "EnglishScriptRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_NarrationRevisions_NarrationProfiles_ProfileId",
                        column: x => x.ProfileId,
                        principalTable: "NarrationProfiles",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_NarrationRevisions_ProductionProjects_ProductionProjectId",
                        column: x => x.ProductionProjectId,
                        principalTable: "ProductionProjects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "VisualSceneSelections",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    ScriptRevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    SceneId = table.Column<Guid>(type: "TEXT", nullable: false),
                    AssetId = table.Column<Guid>(type: "TEXT", nullable: true),
                    Number = table.Column<int>(type: "INTEGER", nullable: false),
                    SelectedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false),
                    Reason = table.Column<string>(type: "TEXT", maxLength: 1000, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_VisualSceneSelections", x => x.Id);
                    table.ForeignKey(
                        name: "FK_VisualSceneSelections_EnglishScriptRevisions_ScriptRevisionId",
                        column: x => x.ScriptRevisionId,
                        principalTable: "EnglishScriptRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_VisualSceneSelections_VisualAssets_AssetId",
                        column: x => x.AssetId,
                        principalTable: "VisualAssets",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "NarrationRevisionReviews",
                columns: table => new
                {
                    NarrationRevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Decision = table.Column<string>(type: "TEXT", nullable: false),
                    Reason = table.Column<string>(type: "TEXT", nullable: true),
                    ReviewedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_NarrationRevisionReviews", x => x.NarrationRevisionId);
                    table.ForeignKey(
                        name: "FK_NarrationRevisionReviews_NarrationRevisions_NarrationRevisionId",
                        column: x => x.NarrationRevisionId,
                        principalTable: "NarrationRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "NarrationSegments",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    NarrationRevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    ParagraphId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Number = table.Column<int>(type: "INTEGER", nullable: false),
                    Text = table.Column<string>(type: "TEXT", nullable: false),
                    PauseAfterMilliseconds = table.Column<int>(type: "INTEGER", nullable: false),
                    InputSha256 = table.Column<string>(type: "TEXT", nullable: false),
                    AudioSha256 = table.Column<string>(type: "TEXT", nullable: false),
                    Frames = table.Column<long>(type: "INTEGER", nullable: false),
                    SampleRate = table.Column<int>(type: "INTEGER", nullable: false),
                    Reused = table.Column<bool>(type: "INTEGER", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_NarrationSegments", x => x.Id);
                    table.ForeignKey(
                        name: "FK_NarrationSegments_NarrationRevisions_NarrationRevisionId",
                        column: x => x.NarrationRevisionId,
                        principalTable: "NarrationRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "NarrationWork",
                columns: table => new
                {
                    JobId = table.Column<Guid>(type: "TEXT", nullable: false),
                    ProductionProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    ScriptRevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    ProfileId = table.Column<Guid>(type: "TEXT", nullable: false),
                    ExpectedRevisionId = table.Column<Guid>(type: "TEXT", nullable: true),
                    RegenerateParagraphIdsJson = table.Column<string>(type: "TEXT", nullable: false),
                    ResultRevisionId = table.Column<Guid>(type: "TEXT", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_NarrationWork", x => x.JobId);
                    table.ForeignKey(
                        name: "FK_NarrationWork_EnglishScriptRevisions_ScriptRevisionId",
                        column: x => x.ScriptRevisionId,
                        principalTable: "EnglishScriptRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_NarrationWork_Jobs_JobId",
                        column: x => x.JobId,
                        principalTable: "Jobs",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_NarrationWork_NarrationProfiles_ProfileId",
                        column: x => x.ProfileId,
                        principalTable: "NarrationProfiles",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_NarrationWork_NarrationRevisions_ExpectedRevisionId",
                        column: x => x.ExpectedRevisionId,
                        principalTable: "NarrationRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_NarrationWork_NarrationRevisions_ResultRevisionId",
                        column: x => x.ResultRevisionId,
                        principalTable: "NarrationRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_NarrationWork_ProductionProjects_ProductionProjectId",
                        column: x => x.ProductionProjectId,
                        principalTable: "ProductionProjects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "VisualAssetOperations",
                columns: table => new
                {
                    IdempotencyKey = table.Column<string>(type: "TEXT", maxLength: 128, nullable: false),
                    Fingerprint = table.Column<string>(type: "TEXT", maxLength: 64, nullable: false),
                    ProductionProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    AssetId = table.Column<Guid>(type: "TEXT", nullable: true),
                    SelectionId = table.Column<Guid>(type: "TEXT", nullable: true),
                    Action = table.Column<string>(type: "TEXT", maxLength: 24, nullable: false),
                    RequestId = table.Column<string>(type: "TEXT", maxLength: 128, nullable: false),
                    AgentRunId = table.Column<string>(type: "TEXT", maxLength: 128, nullable: true),
                    Skill = table.Column<string>(type: "TEXT", maxLength: 128, nullable: true),
                    SkillVersion = table.Column<string>(type: "TEXT", maxLength: 128, nullable: true),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_VisualAssetOperations", x => x.IdempotencyKey);
                    table.ForeignKey(
                        name: "FK_VisualAssetOperations_ProductionProjects_ProductionProjectId",
                        column: x => x.ProductionProjectId,
                        principalTable: "ProductionProjects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_VisualAssetOperations_VisualAssets_AssetId",
                        column: x => x.AssetId,
                        principalTable: "VisualAssets",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_VisualAssetOperations_VisualSceneSelections_SelectionId",
                        column: x => x.SelectionId,
                        principalTable: "VisualSceneSelections",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "NarrationSegmentReviews",
                columns: table => new
                {
                    SegmentId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Decision = table.Column<string>(type: "TEXT", nullable: false),
                    Reason = table.Column<string>(type: "TEXT", nullable: true),
                    ReviewedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false),
                    InheritedFromSegmentId = table.Column<Guid>(type: "TEXT", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_NarrationSegmentReviews", x => x.SegmentId);
                    table.ForeignKey(
                        name: "FK_NarrationSegmentReviews_NarrationSegments_InheritedFromSegmentId",
                        column: x => x.InheritedFromSegmentId,
                        principalTable: "NarrationSegments",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_NarrationSegmentReviews_NarrationSegments_SegmentId",
                        column: x => x.SegmentId,
                        principalTable: "NarrationSegments",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "NarrationOperations",
                columns: table => new
                {
                    Id = table.Column<long>(type: "INTEGER", nullable: false)
                        .Annotation("Sqlite:Autoincrement", true),
                    ProductionProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    RevisionId = table.Column<Guid>(type: "TEXT", nullable: true),
                    SegmentId = table.Column<Guid>(type: "TEXT", nullable: true),
                    JobId = table.Column<Guid>(type: "TEXT", nullable: true),
                    ProfileId = table.Column<Guid>(type: "TEXT", nullable: true),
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
                    table.PrimaryKey("PK_NarrationOperations", x => x.Id);
                    table.ForeignKey(
                        name: "FK_NarrationOperations_NarrationProfiles_ProfileId",
                        column: x => x.ProfileId,
                        principalTable: "NarrationProfiles",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_NarrationOperations_NarrationRevisions_RevisionId",
                        column: x => x.RevisionId,
                        principalTable: "NarrationRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_NarrationOperations_NarrationSegments_SegmentId",
                        column: x => x.SegmentId,
                        principalTable: "NarrationSegments",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_NarrationOperations_NarrationWork_JobId",
                        column: x => x.JobId,
                        principalTable: "NarrationWork",
                        principalColumn: "JobId",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_NarrationOperations_ProductionProjects_ProductionProjectId",
                        column: x => x.ProductionProjectId,
                        principalTable: "ProductionProjects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateIndex(
                name: "IX_NarrationOperations_IdempotencyKey",
                table: "NarrationOperations",
                column: "IdempotencyKey",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_NarrationOperations_JobId",
                table: "NarrationOperations",
                column: "JobId");

            migrationBuilder.CreateIndex(
                name: "IX_NarrationOperations_ProductionProjectId_Id",
                table: "NarrationOperations",
                columns: new[] { "ProductionProjectId", "Id" });

            migrationBuilder.CreateIndex(
                name: "IX_NarrationOperations_ProfileId",
                table: "NarrationOperations",
                column: "ProfileId");

            migrationBuilder.CreateIndex(
                name: "IX_NarrationOperations_RevisionId",
                table: "NarrationOperations",
                column: "RevisionId");

            migrationBuilder.CreateIndex(
                name: "IX_NarrationOperations_SegmentId",
                table: "NarrationOperations",
                column: "SegmentId");

            migrationBuilder.CreateIndex(
                name: "IX_NarrationProfiles_ProductionProjectId_Number",
                table: "NarrationProfiles",
                columns: new[] { "ProductionProjectId", "Number" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_NarrationRevisions_ProductionProjectId_Number",
                table: "NarrationRevisions",
                columns: new[] { "ProductionProjectId", "Number" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_NarrationRevisions_ProfileId",
                table: "NarrationRevisions",
                column: "ProfileId");

            migrationBuilder.CreateIndex(
                name: "IX_NarrationRevisions_ScriptRevisionId",
                table: "NarrationRevisions",
                column: "ScriptRevisionId");

            migrationBuilder.CreateIndex(
                name: "IX_NarrationSegmentReviews_InheritedFromSegmentId",
                table: "NarrationSegmentReviews",
                column: "InheritedFromSegmentId");

            migrationBuilder.CreateIndex(
                name: "IX_NarrationSegments_InputSha256",
                table: "NarrationSegments",
                column: "InputSha256");

            migrationBuilder.CreateIndex(
                name: "IX_NarrationSegments_NarrationRevisionId_Number",
                table: "NarrationSegments",
                columns: new[] { "NarrationRevisionId", "Number" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_NarrationSegments_NarrationRevisionId_ParagraphId",
                table: "NarrationSegments",
                columns: new[] { "NarrationRevisionId", "ParagraphId" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_NarrationWork_ExpectedRevisionId",
                table: "NarrationWork",
                column: "ExpectedRevisionId");

            migrationBuilder.CreateIndex(
                name: "IX_NarrationWork_ProductionProjectId",
                table: "NarrationWork",
                column: "ProductionProjectId");

            migrationBuilder.CreateIndex(
                name: "IX_NarrationWork_ProfileId",
                table: "NarrationWork",
                column: "ProfileId");

            migrationBuilder.CreateIndex(
                name: "IX_NarrationWork_ResultRevisionId",
                table: "NarrationWork",
                column: "ResultRevisionId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_NarrationWork_ScriptRevisionId",
                table: "NarrationWork",
                column: "ScriptRevisionId");

            migrationBuilder.CreateIndex(
                name: "IX_VisualAssetOperations_AssetId",
                table: "VisualAssetOperations",
                column: "AssetId");

            migrationBuilder.CreateIndex(
                name: "IX_VisualAssetOperations_ProductionProjectId",
                table: "VisualAssetOperations",
                column: "ProductionProjectId");

            migrationBuilder.CreateIndex(
                name: "IX_VisualAssetOperations_SelectionId",
                table: "VisualAssetOperations",
                column: "SelectionId");

            migrationBuilder.CreateIndex(
                name: "IX_VisualAssets_ProductionProjectId_Sha256",
                table: "VisualAssets",
                columns: new[] { "ProductionProjectId", "Sha256" });

            migrationBuilder.CreateIndex(
                name: "IX_VisualSceneSelections_AssetId",
                table: "VisualSceneSelections",
                column: "AssetId");

            migrationBuilder.CreateIndex(
                name: "IX_VisualSceneSelections_ScriptRevisionId_SceneId_Number",
                table: "VisualSceneSelections",
                columns: new[] { "ScriptRevisionId", "SceneId", "Number" },
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "NarrationOperations");

            migrationBuilder.DropTable(
                name: "NarrationRevisionReviews");

            migrationBuilder.DropTable(
                name: "NarrationSegmentReviews");

            migrationBuilder.DropTable(
                name: "VisualAssetOperations");

            migrationBuilder.DropTable(
                name: "VisualAssetSearchCache");

            migrationBuilder.DropTable(
                name: "NarrationWork");

            migrationBuilder.DropTable(
                name: "NarrationSegments");

            migrationBuilder.DropTable(
                name: "VisualSceneSelections");

            migrationBuilder.DropTable(
                name: "NarrationRevisions");

            migrationBuilder.DropTable(
                name: "VisualAssets");

            migrationBuilder.DropTable(
                name: "NarrationProfiles");
        }
    }
}
