using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddNarrativeResearchAndScript : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "ResearchDossierRevisions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    ProductionProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    BriefRevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Number = table.Column<int>(type: "INTEGER", nullable: false),
                    DocumentJson = table.Column<string>(type: "TEXT", nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ResearchDossierRevisions", x => x.Id);
                    table.UniqueConstraint("AK_ResearchDossierRevisions_ProductionProjectId_Id", x => new { x.ProductionProjectId, x.Id });
                    table.ForeignKey(
                        name: "FK_ResearchDossierRevisions_ProductionProjects_ProductionProjectId",
                        column: x => x.ProductionProjectId,
                        principalTable: "ProductionProjects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_ResearchDossierRevisions_ProductionRevisions_BriefRevisionId",
                        column: x => x.BriefRevisionId,
                        principalTable: "ProductionRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "EnglishScriptRevisions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    ProductionProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    BriefRevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    ResearchRevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Number = table.Column<int>(type: "INTEGER", nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false),
                    DocumentJson = table.Column<string>(type: "TEXT", nullable: false),
                    DocumentSha256 = table.Column<string>(type: "TEXT", maxLength: 64, nullable: false),
                    DurationJson = table.Column<string>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_EnglishScriptRevisions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_EnglishScriptRevisions_ProductionProjects_ProductionProjectId",
                        column: x => x.ProductionProjectId,
                        principalTable: "ProductionProjects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_EnglishScriptRevisions_ProductionRevisions_BriefRevisionId",
                        column: x => x.BriefRevisionId,
                        principalTable: "ProductionRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_EnglishScriptRevisions_ResearchDossierRevisions_ResearchRevisionId",
                        column: x => x.ResearchRevisionId,
                        principalTable: "ResearchDossierRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "ResearchDossierOperations",
                columns: table => new
                {
                    Id = table.Column<long>(type: "INTEGER", nullable: false)
                        .Annotation("Sqlite:Autoincrement", true),
                    ProductionProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    RevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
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
                    table.PrimaryKey("PK_ResearchDossierOperations", x => x.Id);
                    table.ForeignKey(
                        name: "FK_ResearchDossierOperations_ResearchDossierRevisions_ProductionProjectId_RevisionId",
                        columns: x => new { x.ProductionProjectId, x.RevisionId },
                        principalTable: "ResearchDossierRevisions",
                        principalColumns: new[] { "ProductionProjectId", "Id" },
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "ResearchDossierReviews",
                columns: table => new
                {
                    ResearchRevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Decision = table.Column<string>(type: "TEXT", nullable: false),
                    Reason = table.Column<string>(type: "TEXT", nullable: true),
                    ReviewedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ResearchDossierReviews", x => x.ResearchRevisionId);
                    table.ForeignKey(
                        name: "FK_ResearchDossierReviews_ResearchDossierRevisions_ResearchRevisionId",
                        column: x => x.ResearchRevisionId,
                        principalTable: "ResearchDossierRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "EnglishScriptOperations",
                columns: table => new
                {
                    Id = table.Column<long>(type: "INTEGER", nullable: false)
                        .Annotation("Sqlite:Autoincrement", true),
                    RevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    IdempotencyKey = table.Column<string>(type: "TEXT", maxLength: 128, nullable: false),
                    Fingerprint = table.Column<string>(type: "TEXT", maxLength: 64, nullable: false),
                    Action = table.Column<string>(type: "TEXT", maxLength: 30, nullable: false),
                    RequestId = table.Column<string>(type: "TEXT", maxLength: 128, nullable: false),
                    AgentRunId = table.Column<string>(type: "TEXT", maxLength: 128, nullable: true),
                    Skill = table.Column<string>(type: "TEXT", maxLength: 128, nullable: true),
                    SkillVersion = table.Column<string>(type: "TEXT", maxLength: 128, nullable: true),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false),
                    Confirmed = table.Column<bool>(type: "INTEGER", nullable: true),
                    Reason = table.Column<string>(type: "TEXT", maxLength: 1000, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_EnglishScriptOperations", x => x.Id);
                    table.ForeignKey(
                        name: "FK_EnglishScriptOperations_EnglishScriptRevisions_RevisionId",
                        column: x => x.RevisionId,
                        principalTable: "EnglishScriptRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "EnglishScriptReviews",
                columns: table => new
                {
                    EnglishScriptRevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Decision = table.Column<string>(type: "TEXT", maxLength: 20, nullable: false),
                    Reason = table.Column<string>(type: "TEXT", maxLength: 1000, nullable: true),
                    ReviewedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_EnglishScriptReviews", x => x.EnglishScriptRevisionId);
                    table.ForeignKey(
                        name: "FK_EnglishScriptReviews_EnglishScriptRevisions_EnglishScriptRevisionId",
                        column: x => x.EnglishScriptRevisionId,
                        principalTable: "EnglishScriptRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateIndex(
                name: "IX_EnglishScriptOperations_IdempotencyKey",
                table: "EnglishScriptOperations",
                column: "IdempotencyKey",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_EnglishScriptOperations_RevisionId",
                table: "EnglishScriptOperations",
                column: "RevisionId");

            migrationBuilder.CreateIndex(
                name: "IX_EnglishScriptRevisions_BriefRevisionId",
                table: "EnglishScriptRevisions",
                column: "BriefRevisionId");

            migrationBuilder.CreateIndex(
                name: "IX_EnglishScriptRevisions_ProductionProjectId_Number",
                table: "EnglishScriptRevisions",
                columns: new[] { "ProductionProjectId", "Number" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_EnglishScriptRevisions_ResearchRevisionId",
                table: "EnglishScriptRevisions",
                column: "ResearchRevisionId");

            migrationBuilder.CreateIndex(
                name: "IX_ResearchDossierOperations_IdempotencyKey",
                table: "ResearchDossierOperations",
                column: "IdempotencyKey",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_ResearchDossierOperations_ProductionProjectId_Id",
                table: "ResearchDossierOperations",
                columns: new[] { "ProductionProjectId", "Id" });

            migrationBuilder.CreateIndex(
                name: "IX_ResearchDossierOperations_ProductionProjectId_RevisionId",
                table: "ResearchDossierOperations",
                columns: new[] { "ProductionProjectId", "RevisionId" });

            migrationBuilder.CreateIndex(
                name: "IX_ResearchDossierRevisions_BriefRevisionId",
                table: "ResearchDossierRevisions",
                column: "BriefRevisionId");

            migrationBuilder.CreateIndex(
                name: "IX_ResearchDossierRevisions_ProductionProjectId_Number",
                table: "ResearchDossierRevisions",
                columns: new[] { "ProductionProjectId", "Number" },
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "EnglishScriptOperations");

            migrationBuilder.DropTable(
                name: "EnglishScriptReviews");

            migrationBuilder.DropTable(
                name: "ResearchDossierOperations");

            migrationBuilder.DropTable(
                name: "ResearchDossierReviews");

            migrationBuilder.DropTable(
                name: "EnglishScriptRevisions");

            migrationBuilder.DropTable(
                name: "ResearchDossierRevisions");
        }
    }
}
