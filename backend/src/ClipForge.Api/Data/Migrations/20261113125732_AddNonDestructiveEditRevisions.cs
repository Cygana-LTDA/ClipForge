using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddNonDestructiveEditRevisions : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<Guid>(
                name: "EditRevisionId",
                table: "Jobs",
                type: "TEXT",
                nullable: true);

            migrationBuilder.AddColumn<Guid>(
                name: "CurrentEditRevisionId",
                table: "Clips",
                type: "TEXT",
                nullable: true);

            migrationBuilder.CreateTable(
                name: "EditRevisions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    ClipId = table.Column<Guid>(type: "TEXT", nullable: false),
                    ParentRevisionId = table.Column<Guid>(type: "TEXT", nullable: true),
                    RevisionNumber = table.Column<int>(type: "INTEGER", nullable: false),
                    DocumentSchemaVersion = table.Column<int>(type: "INTEGER", nullable: false),
                    DocumentJson = table.Column<string>(type: "TEXT", nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_EditRevisions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_EditRevisions_Clips_ClipId",
                        column: x => x.ClipId,
                        principalTable: "Clips",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_EditRevisions_EditRevisions_ParentRevisionId",
                        column: x => x.ParentRevisionId,
                        principalTable: "EditRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateIndex(
                name: "IX_Jobs_EditRevisionId",
                table: "Jobs",
                column: "EditRevisionId");

            migrationBuilder.CreateIndex(
                name: "IX_Clips_CurrentEditRevisionId",
                table: "Clips",
                column: "CurrentEditRevisionId");

            migrationBuilder.CreateIndex(
                name: "IX_EditRevisions_ClipId_ParentRevisionId",
                table: "EditRevisions",
                columns: new[] { "ClipId", "ParentRevisionId" });

            migrationBuilder.CreateIndex(
                name: "IX_EditRevisions_ClipId_RevisionNumber",
                table: "EditRevisions",
                columns: new[] { "ClipId", "RevisionNumber" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_EditRevisions_ParentRevisionId",
                table: "EditRevisions",
                column: "ParentRevisionId");

            migrationBuilder.AddForeignKey(
                name: "FK_Clips_EditRevisions_CurrentEditRevisionId",
                table: "Clips",
                column: "CurrentEditRevisionId",
                principalTable: "EditRevisions",
                principalColumn: "Id",
                onDelete: ReferentialAction.SetNull);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_Clips_EditRevisions_CurrentEditRevisionId",
                table: "Clips");

            migrationBuilder.DropTable(
                name: "EditRevisions");

            migrationBuilder.DropIndex(
                name: "IX_Jobs_EditRevisionId",
                table: "Jobs");

            migrationBuilder.DropIndex(
                name: "IX_Clips_CurrentEditRevisionId",
                table: "Clips");

            migrationBuilder.DropColumn(
                name: "EditRevisionId",
                table: "Jobs");

            migrationBuilder.DropColumn(
                name: "CurrentEditRevisionId",
                table: "Clips");
        }
    }
}
