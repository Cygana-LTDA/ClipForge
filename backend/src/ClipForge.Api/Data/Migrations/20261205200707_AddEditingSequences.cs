using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddEditingSequences : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "EditingSequences",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    ProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    CurrentRevisionId = table.Column<Guid>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_EditingSequences", x => x.Id);
                    table.ForeignKey(
                        name: "FK_EditingSequences_Projects_ProjectId",
                        column: x => x.ProjectId,
                        principalTable: "Projects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "EditingSequenceRevisions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    SequenceId = table.Column<Guid>(type: "TEXT", nullable: false),
                    ParentRevisionId = table.Column<Guid>(type: "TEXT", nullable: true),
                    RequestId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Number = table.Column<int>(type: "INTEGER", nullable: false),
                    Name = table.Column<string>(type: "TEXT", maxLength: 120, nullable: false),
                    DocumentJson = table.Column<string>(type: "TEXT", nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_EditingSequenceRevisions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_EditingSequenceRevisions_EditingSequences_SequenceId",
                        column: x => x.SequenceId,
                        principalTable: "EditingSequences",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_EditingSequenceRevisions_SequenceId_Number",
                table: "EditingSequenceRevisions",
                columns: new[] { "SequenceId", "Number" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_EditingSequenceRevisions_SequenceId_RequestId",
                table: "EditingSequenceRevisions",
                columns: new[] { "SequenceId", "RequestId" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_EditingSequences_ProjectId",
                table: "EditingSequences",
                column: "ProjectId",
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "EditingSequenceRevisions");

            migrationBuilder.DropTable(
                name: "EditingSequences");
        }
    }
}
