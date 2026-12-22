using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddEditRevisionClient : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "Client",
                table: "EditRevisions",
                type: "TEXT",
                maxLength: 20,
                nullable: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "Client",
                table: "EditRevisions");
        }
    }
}
