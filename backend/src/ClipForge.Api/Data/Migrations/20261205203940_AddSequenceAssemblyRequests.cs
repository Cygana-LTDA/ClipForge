using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddSequenceAssemblyRequests : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "AssemblyRequestHash",
                table: "EditingSequenceRevisions",
                type: "TEXT",
                nullable: true);

            migrationBuilder.AddColumn<Guid>(
                name: "RestoredFromRevisionId",
                table: "EditingSequenceRevisions",
                type: "TEXT",
                nullable: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "AssemblyRequestHash",
                table: "EditingSequenceRevisions");

            migrationBuilder.DropColumn(
                name: "RestoredFromRevisionId",
                table: "EditingSequenceRevisions");
        }
    }
}
