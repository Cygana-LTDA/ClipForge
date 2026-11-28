using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddNarrativeProductionFoundation : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "ProductionProjects",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    Status = table.Column<string>(type: "TEXT", maxLength: 20, nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false),
                    UpdatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ProductionProjects", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "ProductionRevisions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    ProductionProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Number = table.Column<int>(type: "INTEGER", nullable: false),
                    Title = table.Column<string>(type: "TEXT", maxLength: 160, nullable: false),
                    Language = table.Column<string>(type: "TEXT", maxLength: 10, nullable: false),
                    Audience = table.Column<string>(type: "TEXT", maxLength: 400, nullable: false),
                    Format = table.Column<string>(type: "TEXT", maxLength: 10, nullable: false),
                    TargetDurationSeconds = table.Column<int>(type: "INTEGER", nullable: false),
                    ArtifactSha256 = table.Column<string>(type: "TEXT", maxLength: 64, nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ProductionRevisions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_ProductionRevisions_ProductionProjects_ProductionProjectId",
                        column: x => x.ProductionProjectId,
                        principalTable: "ProductionProjects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "ProductionOperations",
                columns: table => new
                {
                    Id = table.Column<long>(type: "INTEGER", nullable: false)
                        .Annotation("Sqlite:Autoincrement", true),
                    ProductionProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    RevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    IdempotencyKey = table.Column<string>(type: "TEXT", maxLength: 128, nullable: false),
                    Fingerprint = table.Column<string>(type: "TEXT", maxLength: 64, nullable: false),
                    Action = table.Column<string>(type: "TEXT", maxLength: 30, nullable: false),
                    RequestId = table.Column<string>(type: "TEXT", maxLength: 128, nullable: false),
                    AgentRunId = table.Column<string>(type: "TEXT", maxLength: 128, nullable: true),
                    Skill = table.Column<string>(type: "TEXT", maxLength: 128, nullable: true),
                    SkillVersion = table.Column<string>(type: "TEXT", maxLength: 128, nullable: true),
                    Confirmed = table.Column<bool>(type: "INTEGER", nullable: true),
                    Reason = table.Column<string>(type: "TEXT", maxLength: 1000, nullable: true),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ProductionOperations", x => x.Id);
                    table.ForeignKey(
                        name: "FK_ProductionOperations_ProductionProjects_ProductionProjectId",
                        column: x => x.ProductionProjectId,
                        principalTable: "ProductionProjects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_ProductionOperations_ProductionRevisions_RevisionId",
                        column: x => x.RevisionId,
                        principalTable: "ProductionRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "ProductionRevisionReviews",
                columns: table => new
                {
                    ProductionRevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Decision = table.Column<string>(type: "TEXT", maxLength: 20, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ProductionRevisionReviews", x => x.ProductionRevisionId);
                    table.ForeignKey(
                        name: "FK_ProductionRevisionReviews_ProductionRevisions_ProductionRevisionId",
                        column: x => x.ProductionRevisionId,
                        principalTable: "ProductionRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateIndex(
                name: "IX_ProductionOperations_IdempotencyKey",
                table: "ProductionOperations",
                column: "IdempotencyKey",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_ProductionOperations_ProductionProjectId_Id",
                table: "ProductionOperations",
                columns: new[] { "ProductionProjectId", "Id" });

            migrationBuilder.CreateIndex(
                name: "IX_ProductionOperations_RevisionId",
                table: "ProductionOperations",
                column: "RevisionId");

            migrationBuilder.CreateIndex(
                name: "IX_ProductionRevisions_ProductionProjectId_Number",
                table: "ProductionRevisions",
                columns: new[] { "ProductionProjectId", "Number" },
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "ProductionOperations");

            migrationBuilder.DropTable(
                name: "ProductionRevisionReviews");

            migrationBuilder.DropTable(
                name: "ProductionRevisions");

            migrationBuilder.DropTable(
                name: "ProductionProjects");
        }
    }
}
