using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddExternalMediaIdentity : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "ExternalMediaId",
                table: "Projects",
                type: "TEXT",
                maxLength: 200,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "ExternalProvider",
                table: "Projects",
                type: "TEXT",
                maxLength: 30,
                nullable: true);

            migrationBuilder.CreateIndex(
                name: "IX_Projects_ExternalProvider_ExternalMediaId",
                table: "Projects",
                columns: new[] { "ExternalProvider", "ExternalMediaId" },
                unique: true,
                filter: "\"ExternalMediaId\" IS NOT NULL");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropIndex(
                name: "IX_Projects_ExternalProvider_ExternalMediaId",
                table: "Projects");

            migrationBuilder.DropColumn(
                name: "ExternalMediaId",
                table: "Projects");

            migrationBuilder.DropColumn(
                name: "ExternalProvider",
                table: "Projects");
        }
    }
}
