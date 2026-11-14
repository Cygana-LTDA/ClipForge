using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddEditorialQualityEvaluation : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "CandidateReviewEvents",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    ClipCandidateId = table.Column<Guid>(type: "TEXT", nullable: false),
                    PreviousState = table.Column<string>(type: "TEXT", maxLength: 30, nullable: false),
                    NewState = table.Column<string>(type: "TEXT", maxLength: 30, nullable: false),
                    PreviousStartWordIndex = table.Column<int>(type: "INTEGER", nullable: false),
                    PreviousEndWordIndex = table.Column<int>(type: "INTEGER", nullable: false),
                    NewStartWordIndex = table.Column<int>(type: "INTEGER", nullable: false),
                    NewEndWordIndex = table.Column<int>(type: "INTEGER", nullable: false),
                    PreviousStartSeconds = table.Column<double>(type: "REAL", nullable: false),
                    PreviousEndSeconds = table.Column<double>(type: "REAL", nullable: false),
                    NewStartSeconds = table.Column<double>(type: "REAL", nullable: false),
                    NewEndSeconds = table.Column<double>(type: "REAL", nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_CandidateReviewEvents", x => x.Id);
                    table.ForeignKey(
                        name: "FK_CandidateReviewEvents_ClipCandidates_ClipCandidateId",
                        column: x => x.ClipCandidateId,
                        principalTable: "ClipCandidates",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "EditorialQualityEvaluations",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    ClipCandidateId = table.Column<Guid>(type: "TEXT", nullable: false),
                    SchemaVersion = table.Column<int>(type: "INTEGER", nullable: false),
                    Cohort = table.Column<string>(type: "TEXT", maxLength: 100, nullable: false),
                    Evaluator = table.Column<string>(type: "TEXT", maxLength: 100, nullable: false),
                    CompletenessScore = table.Column<int>(type: "INTEGER", nullable: false),
                    HookStrengthScore = table.Column<int>(type: "INTEGER", nullable: false),
                    PayoffScore = table.Column<int>(type: "INTEGER", nullable: false),
                    BoundaryScore = table.Column<int>(type: "INTEGER", nullable: false),
                    RedundancyState = table.Column<string>(type: "TEXT", maxLength: 20, nullable: false),
                    RedundantWithCandidateId = table.Column<Guid>(type: "TEXT", nullable: true),
                    ReasonCodesJson = table.Column<string>(type: "TEXT", nullable: false),
                    Notes = table.Column<string>(type: "TEXT", maxLength: 2000, nullable: true),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_EditorialQualityEvaluations", x => x.Id);
                    table.ForeignKey(
                        name: "FK_EditorialQualityEvaluations_ClipCandidates_ClipCandidateId",
                        column: x => x.ClipCandidateId,
                        principalTable: "ClipCandidates",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_CandidateReviewEvents_ClipCandidateId_CreatedAt",
                table: "CandidateReviewEvents",
                columns: new[] { "ClipCandidateId", "CreatedAt" });

            migrationBuilder.CreateIndex(
                name: "IX_EditorialQualityEvaluations_ClipCandidateId",
                table: "EditorialQualityEvaluations",
                column: "ClipCandidateId");

            migrationBuilder.CreateIndex(
                name: "IX_EditorialQualityEvaluations_Cohort_ClipCandidateId_Evaluator_CreatedAt",
                table: "EditorialQualityEvaluations",
                columns: new[] { "Cohort", "ClipCandidateId", "Evaluator", "CreatedAt" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "CandidateReviewEvents");

            migrationBuilder.DropTable(
                name: "EditorialQualityEvaluations");
        }
    }
}
