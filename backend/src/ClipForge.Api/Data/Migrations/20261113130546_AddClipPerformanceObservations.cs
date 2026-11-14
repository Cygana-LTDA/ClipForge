using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddClipPerformanceObservations : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "PerformanceImportBatches",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    Provider = table.Column<string>(type: "TEXT", maxLength: 50, nullable: false),
                    AccountReference = table.Column<string>(type: "TEXT", maxLength: 200, nullable: false),
                    AuthorizationReference = table.Column<string>(type: "TEXT", maxLength: 500, nullable: false),
                    Fingerprint = table.Column<string>(type: "TEXT", maxLength: 64, nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_PerformanceImportBatches", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "ClipPerformanceObservations",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    PerformanceImportBatchId = table.Column<Guid>(type: "TEXT", nullable: false),
                    ClipId = table.Column<Guid>(type: "TEXT", nullable: false),
                    CampaignId = table.Column<string>(type: "TEXT", maxLength: 200, nullable: true),
                    AssetId = table.Column<string>(type: "TEXT", maxLength: 200, nullable: true),
                    ObservedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false),
                    Views = table.Column<long>(type: "INTEGER", nullable: false),
                    Impressions = table.Column<long>(type: "INTEGER", nullable: false),
                    Clicks = table.Column<long>(type: "INTEGER", nullable: false),
                    Likes = table.Column<long>(type: "INTEGER", nullable: false),
                    Comments = table.Column<long>(type: "INTEGER", nullable: false),
                    Shares = table.Column<long>(type: "INTEGER", nullable: false),
                    WatchTimeSeconds = table.Column<double>(type: "REAL", nullable: true),
                    Spend = table.Column<decimal>(type: "TEXT", nullable: true),
                    Currency = table.Column<string>(type: "TEXT", maxLength: 3, nullable: true),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ClipPerformanceObservations", x => x.Id);
                    table.ForeignKey(
                        name: "FK_ClipPerformanceObservations_Clips_ClipId",
                        column: x => x.ClipId,
                        principalTable: "Clips",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_ClipPerformanceObservations_PerformanceImportBatches_PerformanceImportBatchId",
                        column: x => x.PerformanceImportBatchId,
                        principalTable: "PerformanceImportBatches",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_ClipPerformanceObservations_ClipId_ObservedAt",
                table: "ClipPerformanceObservations",
                columns: new[] { "ClipId", "ObservedAt" });

            migrationBuilder.CreateIndex(
                name: "IX_ClipPerformanceObservations_PerformanceImportBatchId",
                table: "ClipPerformanceObservations",
                column: "PerformanceImportBatchId");

            migrationBuilder.CreateIndex(
                name: "IX_PerformanceImportBatches_Fingerprint",
                table: "PerformanceImportBatches",
                column: "Fingerprint",
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "ClipPerformanceObservations");

            migrationBuilder.DropTable(
                name: "PerformanceImportBatches");
        }
    }
}
