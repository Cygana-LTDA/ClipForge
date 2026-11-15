using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddAutomaticClipProductionMetadata : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropIndex(
                name: "IX_Clips_ProjectId",
                table: "Clips");

            migrationBuilder.AddColumn<string>(
                name: "Description",
                table: "Clips",
                type: "TEXT",
                maxLength: 1000,
                nullable: false,
                defaultValue: "");

            migrationBuilder.AddColumn<int>(
                name: "SequenceNumber",
                table: "Clips",
                type: "INTEGER",
                nullable: false,
                defaultValue: 0);

            migrationBuilder.Sql("""
                UPDATE "Clips" AS current
                SET "SequenceNumber" = (
                    SELECT COUNT(*)
                    FROM "Clips" AS ordered
                    WHERE ordered."ProjectId" = current."ProjectId"
                      AND (ordered."CreatedAt" < current."CreatedAt"
                           OR (ordered."CreatedAt" = current."CreatedAt" AND ordered.rowid <= current.rowid))
                );
                """);

            migrationBuilder.CreateIndex(
                name: "IX_Clips_ProjectId_SequenceNumber",
                table: "Clips",
                columns: new[] { "ProjectId", "SequenceNumber" },
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropIndex(
                name: "IX_Clips_ProjectId_SequenceNumber",
                table: "Clips");

            migrationBuilder.DropColumn(
                name: "Description",
                table: "Clips");

            migrationBuilder.DropColumn(
                name: "SequenceNumber",
                table: "Clips");

            migrationBuilder.CreateIndex(
                name: "IX_Clips_ProjectId",
                table: "Clips",
                column: "ProjectId");
        }
    }
}
