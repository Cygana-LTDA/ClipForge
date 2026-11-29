using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddNarrativePublication : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "PublicationEditorialRevisions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    ProductionProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    ScriptRevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Number = table.Column<int>(type: "INTEGER", nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false),
                    DocumentJson = table.Column<string>(type: "TEXT", nullable: false),
                    DocumentSha256 = table.Column<string>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_PublicationEditorialRevisions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_PublicationEditorialRevisions_EnglishScriptRevisions_ScriptRevisionId",
                        column: x => x.ScriptRevisionId,
                        principalTable: "EnglishScriptRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_PublicationEditorialRevisions_ProductionProjects_ProductionProjectId",
                        column: x => x.ProductionProjectId,
                        principalTable: "ProductionProjects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "PublicationEditorialReviews",
                columns: table => new
                {
                    RevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    OutputId = table.Column<Guid>(type: "TEXT", nullable: true),
                    Decision = table.Column<string>(type: "TEXT", nullable: false),
                    ChecklistJson = table.Column<string>(type: "TEXT", nullable: false),
                    Reason = table.Column<string>(type: "TEXT", nullable: true),
                    ReviewedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_PublicationEditorialReviews", x => x.RevisionId);
                    table.ForeignKey(
                        name: "FK_PublicationEditorialReviews_PublicationEditorialRevisions_RevisionId",
                        column: x => x.RevisionId,
                        principalTable: "PublicationEditorialRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "PublicationPackages",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    ProductionProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    RevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    TimelineRevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    OutputId = table.Column<Guid>(type: "TEXT", nullable: false),
                    ArchiveSha256 = table.Column<string>(type: "TEXT", nullable: false),
                    ArchiveLength = table.Column<long>(type: "INTEGER", nullable: false),
                    ManifestJson = table.Column<string>(type: "TEXT", nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_PublicationPackages", x => x.Id);
                    table.ForeignKey(
                        name: "FK_PublicationPackages_ProductionProjects_ProductionProjectId",
                        column: x => x.ProductionProjectId,
                        principalTable: "ProductionProjects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_PublicationPackages_PublicationEditorialRevisions_RevisionId",
                        column: x => x.RevisionId,
                        principalTable: "PublicationEditorialRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "PublicationOperations",
                columns: table => new
                {
                    Id = table.Column<long>(type: "INTEGER", nullable: false)
                        .Annotation("Sqlite:Autoincrement", true),
                    ProductionProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    RevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    PackageId = table.Column<Guid>(type: "TEXT", nullable: true),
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
                    table.PrimaryKey("PK_PublicationOperations", x => x.Id);
                    table.ForeignKey(
                        name: "FK_PublicationOperations_PublicationEditorialRevisions_RevisionId",
                        column: x => x.RevisionId,
                        principalTable: "PublicationEditorialRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_PublicationOperations_PublicationPackages_PackageId",
                        column: x => x.PackageId,
                        principalTable: "PublicationPackages",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateIndex(
                name: "IX_PublicationEditorialRevisions_ProductionProjectId_Number",
                table: "PublicationEditorialRevisions",
                columns: new[] { "ProductionProjectId", "Number" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_PublicationEditorialRevisions_ScriptRevisionId",
                table: "PublicationEditorialRevisions",
                column: "ScriptRevisionId");

            migrationBuilder.CreateIndex(
                name: "IX_PublicationOperations_IdempotencyKey",
                table: "PublicationOperations",
                column: "IdempotencyKey",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_PublicationOperations_PackageId",
                table: "PublicationOperations",
                column: "PackageId");

            migrationBuilder.CreateIndex(
                name: "IX_PublicationOperations_RevisionId",
                table: "PublicationOperations",
                column: "RevisionId");

            migrationBuilder.CreateIndex(
                name: "IX_PublicationPackages_ProductionProjectId",
                table: "PublicationPackages",
                column: "ProductionProjectId");

            migrationBuilder.CreateIndex(
                name: "IX_PublicationPackages_RevisionId_OutputId",
                table: "PublicationPackages",
                columns: new[] { "RevisionId", "OutputId" },
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "PublicationEditorialReviews");

            migrationBuilder.DropTable(
                name: "PublicationOperations");

            migrationBuilder.DropTable(
                name: "PublicationPackages");

            migrationBuilder.DropTable(
                name: "PublicationEditorialRevisions");
        }
    }
}
