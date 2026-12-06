using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddSequenceAccountVariants : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "SequenceAccountVariants",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    ProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    RevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    RequestId = table.Column<Guid>(type: "TEXT", nullable: false),
                    RequestSha256 = table.Column<string>(type: "TEXT", nullable: false),
                    ManifestJson = table.Column<string>(type: "TEXT", nullable: false),
                    ManifestSha256 = table.Column<string>(type: "TEXT", nullable: false),
                    CreatedAtUtcTicks = table.Column<long>(type: "INTEGER", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SequenceAccountVariants", x => x.Id);
                    table.ForeignKey(
                        name: "FK_SequenceAccountVariants_EditingSequenceRevisions_RevisionId",
                        column: x => x.RevisionId,
                        principalTable: "EditingSequenceRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_SequenceAccountVariants_ProjectId_RequestId",
                table: "SequenceAccountVariants",
                columns: new[] { "ProjectId", "RequestId" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_SequenceAccountVariants_RevisionId_CreatedAtUtcTicks",
                table: "SequenceAccountVariants",
                columns: new[] { "RevisionId", "CreatedAtUtcTicks" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "SequenceAccountVariants");
        }
    }
}
