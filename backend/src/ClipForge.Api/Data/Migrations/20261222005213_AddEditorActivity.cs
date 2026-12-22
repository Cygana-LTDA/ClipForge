using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddEditorActivity : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "Client",
                table: "EditingSequenceRevisions",
                type: "TEXT",
                maxLength: 20,
                nullable: true);

            migrationBuilder.CreateTable(
                name: "EditorActivitySessions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    Surface = table.Column<string>(type: "TEXT", maxLength: 20, nullable: false),
                    ProjectId = table.Column<Guid>(type: "TEXT", nullable: true),
                    ProductionProjectId = table.Column<Guid>(type: "TEXT", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_EditorActivitySessions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_EditorActivitySessions_ProductionProjects_ProductionProjectId",
                        column: x => x.ProductionProjectId,
                        principalTable: "ProductionProjects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_EditorActivitySessions_Projects_ProjectId",
                        column: x => x.ProjectId,
                        principalTable: "Projects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "EditorActivityEvents",
                columns: table => new
                {
                    SessionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Sequence = table.Column<int>(type: "INTEGER", nullable: false),
                    AtUtcTicks = table.Column<long>(type: "INTEGER", nullable: false),
                    Kind = table.Column<string>(type: "TEXT", maxLength: 20, nullable: false),
                    Command = table.Column<string>(type: "TEXT", maxLength: 40, nullable: true),
                    RevisionId = table.Column<Guid>(type: "TEXT", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_EditorActivityEvents", x => new { x.SessionId, x.Sequence });
                    table.ForeignKey(
                        name: "FK_EditorActivityEvents_EditorActivitySessions_SessionId",
                        column: x => x.SessionId,
                        principalTable: "EditorActivitySessions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_EditorActivitySessions_ProductionProjectId",
                table: "EditorActivitySessions",
                column: "ProductionProjectId");

            migrationBuilder.CreateIndex(
                name: "IX_EditorActivitySessions_ProjectId",
                table: "EditorActivitySessions",
                column: "ProjectId");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "EditorActivityEvents");

            migrationBuilder.DropTable(
                name: "EditorActivitySessions");

            migrationBuilder.DropColumn(
                name: "Client",
                table: "EditingSequenceRevisions");
        }
    }
}
