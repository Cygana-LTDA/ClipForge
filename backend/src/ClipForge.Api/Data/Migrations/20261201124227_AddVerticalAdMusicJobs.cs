using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddVerticalAdMusicJobs : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "VerticalAdMusicWorks",
                columns: table => new
                {
                    JobId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Slug = table.Column<string>(type: "TEXT", maxLength: 100, nullable: false),
                    EditRelativePath = table.Column<string>(type: "TEXT", maxLength: 1000, nullable: false),
                    WorkRelativePath = table.Column<string>(type: "TEXT", maxLength: 1000, nullable: false),
                    TrackId = table.Column<string>(type: "TEXT", maxLength: 200, nullable: false),
                    DropOn = table.Column<string>(type: "TEXT", maxLength: 200, nullable: true),
                    DropAt = table.Column<double>(type: "REAL", nullable: true),
                    OutputName = table.Column<string>(type: "TEXT", maxLength: 180, nullable: false),
                    OutputRelativePath = table.Column<string>(type: "TEXT", maxLength: 1200, nullable: false),
                    IdempotencyKey = table.Column<string>(type: "TEXT", maxLength: 128, nullable: false),
                    Fingerprint = table.Column<string>(type: "TEXT", maxLength: 64, nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false),
                    Lufs = table.Column<double>(type: "REAL", nullable: true),
                    TruePeak = table.Column<double>(type: "REAL", nullable: true),
                    OutputSha256 = table.Column<string>(type: "TEXT", maxLength: 64, nullable: true),
                    OutputBytes = table.Column<long>(type: "INTEGER", nullable: true),
                    OutputRegisteredAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_VerticalAdMusicWorks", x => x.JobId);
                    table.ForeignKey(
                        name: "FK_VerticalAdMusicWorks_Jobs_JobId",
                        column: x => x.JobId,
                        principalTable: "Jobs",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateIndex(
                name: "IX_VerticalAdMusicWorks_IdempotencyKey",
                table: "VerticalAdMusicWorks",
                column: "IdempotencyKey",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_VerticalAdMusicWorks_OutputRelativePath",
                table: "VerticalAdMusicWorks",
                column: "OutputRelativePath");

            migrationBuilder.CreateIndex(
                name: "IX_VerticalAdMusicWorks_Slug_CreatedAt",
                table: "VerticalAdMusicWorks",
                columns: new[] { "Slug", "CreatedAt" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "VerticalAdMusicWorks");
        }
    }
}
