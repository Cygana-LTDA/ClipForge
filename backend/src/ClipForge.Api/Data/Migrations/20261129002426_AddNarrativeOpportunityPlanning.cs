using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddNarrativeOpportunityPlanning : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "Opportunities",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    Fingerprint = table.Column<string>(type: "TEXT", maxLength: 64, nullable: false),
                    Source = table.Column<string>(type: "TEXT", maxLength: 20, nullable: false),
                    Term = table.Column<string>(type: "TEXT", maxLength: 200, nullable: false),
                    NormalizedTerm = table.Column<string>(type: "TEXT", maxLength: 500, nullable: false),
                    Region = table.Column<string>(type: "TEXT", maxLength: 6, nullable: true),
                    Language = table.Column<string>(type: "TEXT", maxLength: 32, nullable: true),
                    Status = table.Column<string>(type: "TEXT", maxLength: 20, nullable: false),
                    CreatedAtMs = table.Column<long>(type: "INTEGER", nullable: false),
                    DecidedAtMs = table.Column<long>(type: "INTEGER", nullable: true),
                    ReviewedObservationId = table.Column<Guid>(type: "TEXT", nullable: true),
                    DecisionReason = table.Column<string>(type: "TEXT", maxLength: 1000, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_Opportunities", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "VideoPlans",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false),
                    UpdatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_VideoPlans", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "OpportunityObservations",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    OpportunityId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Fingerprint = table.Column<string>(type: "TEXT", maxLength: 64, nullable: false),
                    ObservedAtMs = table.Column<long>(type: "INTEGER", nullable: false),
                    RecordedAtMs = table.Column<long>(type: "INTEGER", nullable: false),
                    SearchVolume = table.Column<long>(type: "INTEGER", nullable: true),
                    CompetitionScore = table.Column<decimal>(type: "TEXT", nullable: true),
                    ProviderOverallScore = table.Column<decimal>(type: "TEXT", nullable: true),
                    ObservedCredits = table.Column<int>(type: "INTEGER", nullable: true),
                    ObservedCost = table.Column<decimal>(type: "TEXT", nullable: true),
                    Currency = table.Column<string>(type: "TEXT", maxLength: 3, nullable: true),
                    SourceReference = table.Column<string>(type: "TEXT", maxLength: 1000, nullable: true),
                    PayloadSha256 = table.Column<string>(type: "TEXT", maxLength: 64, nullable: true),
                    RankScore = table.Column<int>(type: "INTEGER", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_OpportunityObservations", x => x.Id);
                    table.ForeignKey(
                        name: "FK_OpportunityObservations_Opportunities_OpportunityId",
                        column: x => x.OpportunityId,
                        principalTable: "Opportunities",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "OpportunityOperations",
                columns: table => new
                {
                    IdempotencyKey = table.Column<string>(type: "TEXT", maxLength: 128, nullable: false),
                    Fingerprint = table.Column<string>(type: "TEXT", maxLength: 64, nullable: false),
                    ReceiptJson = table.Column<string>(type: "TEXT", nullable: false),
                    OpportunityId = table.Column<Guid>(type: "TEXT", nullable: true),
                    Action = table.Column<string>(type: "TEXT", maxLength: 20, nullable: false),
                    RequestId = table.Column<string>(type: "TEXT", maxLength: 128, nullable: false),
                    AgentRunId = table.Column<string>(type: "TEXT", maxLength: 128, nullable: true),
                    Skill = table.Column<string>(type: "TEXT", maxLength: 128, nullable: true),
                    SkillVersion = table.Column<string>(type: "TEXT", maxLength: 128, nullable: true),
                    CreatedAtMs = table.Column<long>(type: "INTEGER", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_OpportunityOperations", x => x.IdempotencyKey);
                    table.ForeignKey(
                        name: "FK_OpportunityOperations_Opportunities_OpportunityId",
                        column: x => x.OpportunityId,
                        principalTable: "Opportunities",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "VideoPlanRevisions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    VideoPlanId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Number = table.Column<int>(type: "INTEGER", nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false),
                    DocumentJson = table.Column<string>(type: "TEXT", nullable: false),
                    Title = table.Column<string>(type: "TEXT", nullable: false),
                    Theme = table.Column<string>(type: "TEXT", nullable: false),
                    Series = table.Column<string>(type: "TEXT", nullable: true),
                    Priority = table.Column<string>(type: "TEXT", nullable: true),
                    SearchText = table.Column<string>(type: "TEXT", nullable: false),
                    SeriesKey = table.Column<string>(type: "TEXT", nullable: true),
                    Status = table.Column<string>(type: "TEXT", nullable: false),
                    TargetDate = table.Column<DateOnly>(type: "TEXT", nullable: true),
                    OpportunityId = table.Column<Guid>(type: "TEXT", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_VideoPlanRevisions", x => x.Id);
                    table.UniqueConstraint("AK_VideoPlanRevisions_VideoPlanId_Id", x => new { x.VideoPlanId, x.Id });
                    table.ForeignKey(
                        name: "FK_VideoPlanRevisions_Opportunities_OpportunityId",
                        column: x => x.OpportunityId,
                        principalTable: "Opportunities",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_VideoPlanRevisions_VideoPlans_VideoPlanId",
                        column: x => x.VideoPlanId,
                        principalTable: "VideoPlans",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "VideoPlanOperations",
                columns: table => new
                {
                    Id = table.Column<long>(type: "INTEGER", nullable: false)
                        .Annotation("Sqlite:Autoincrement", true),
                    VideoPlanId = table.Column<Guid>(type: "TEXT", nullable: false),
                    RevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    IdempotencyKey = table.Column<string>(type: "TEXT", nullable: false),
                    Fingerprint = table.Column<string>(type: "TEXT", nullable: false),
                    Action = table.Column<string>(type: "TEXT", nullable: false),
                    RequestId = table.Column<string>(type: "TEXT", nullable: false),
                    AgentRunId = table.Column<string>(type: "TEXT", nullable: true),
                    Skill = table.Column<string>(type: "TEXT", nullable: true),
                    SkillVersion = table.Column<string>(type: "TEXT", nullable: true),
                    Confirmed = table.Column<bool>(type: "INTEGER", nullable: true),
                    Reason = table.Column<string>(type: "TEXT", nullable: true),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_VideoPlanOperations", x => x.Id);
                    table.ForeignKey(
                        name: "FK_VideoPlanOperations_VideoPlanRevisions_VideoPlanId_RevisionId",
                        columns: x => new { x.VideoPlanId, x.RevisionId },
                        principalTable: "VideoPlanRevisions",
                        principalColumns: new[] { "VideoPlanId", "Id" },
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "VideoPlanProductionLinks",
                columns: table => new
                {
                    VideoPlanId = table.Column<Guid>(type: "TEXT", nullable: false),
                    VideoPlanRevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    ProductionProjectId = table.Column<Guid>(type: "TEXT", nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_VideoPlanProductionLinks", x => x.VideoPlanId);
                    table.ForeignKey(
                        name: "FK_VideoPlanProductionLinks_ProductionProjects_ProductionProjectId",
                        column: x => x.ProductionProjectId,
                        principalTable: "ProductionProjects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_VideoPlanProductionLinks_VideoPlanRevisions_VideoPlanId_VideoPlanRevisionId",
                        columns: x => new { x.VideoPlanId, x.VideoPlanRevisionId },
                        principalTable: "VideoPlanRevisions",
                        principalColumns: new[] { "VideoPlanId", "Id" },
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_VideoPlanProductionLinks_VideoPlans_VideoPlanId",
                        column: x => x.VideoPlanId,
                        principalTable: "VideoPlans",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "VideoPlanThemeReviews",
                columns: table => new
                {
                    VideoPlanRevisionId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Decision = table.Column<string>(type: "TEXT", nullable: false),
                    Reason = table.Column<string>(type: "TEXT", nullable: true),
                    ReviewedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_VideoPlanThemeReviews", x => x.VideoPlanRevisionId);
                    table.ForeignKey(
                        name: "FK_VideoPlanThemeReviews_VideoPlanRevisions_VideoPlanRevisionId",
                        column: x => x.VideoPlanRevisionId,
                        principalTable: "VideoPlanRevisions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateIndex(
                name: "IX_Opportunities_Fingerprint",
                table: "Opportunities",
                column: "Fingerprint",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_Opportunities_Status_Source_Region_Language",
                table: "Opportunities",
                columns: new[] { "Status", "Source", "Region", "Language" });

            migrationBuilder.CreateIndex(
                name: "IX_OpportunityObservations_Fingerprint",
                table: "OpportunityObservations",
                column: "Fingerprint",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_OpportunityObservations_OpportunityId_ObservedAtMs_RecordedAtMs",
                table: "OpportunityObservations",
                columns: new[] { "OpportunityId", "ObservedAtMs", "RecordedAtMs" });

            migrationBuilder.CreateIndex(
                name: "IX_OpportunityOperations_OpportunityId",
                table: "OpportunityOperations",
                column: "OpportunityId");

            migrationBuilder.CreateIndex(
                name: "IX_VideoPlanOperations_IdempotencyKey",
                table: "VideoPlanOperations",
                column: "IdempotencyKey",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_VideoPlanOperations_VideoPlanId_Id",
                table: "VideoPlanOperations",
                columns: new[] { "VideoPlanId", "Id" });

            migrationBuilder.CreateIndex(
                name: "IX_VideoPlanOperations_VideoPlanId_RevisionId",
                table: "VideoPlanOperations",
                columns: new[] { "VideoPlanId", "RevisionId" });

            migrationBuilder.CreateIndex(
                name: "IX_VideoPlanProductionLinks_ProductionProjectId",
                table: "VideoPlanProductionLinks",
                column: "ProductionProjectId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_VideoPlanProductionLinks_VideoPlanId_VideoPlanRevisionId",
                table: "VideoPlanProductionLinks",
                columns: new[] { "VideoPlanId", "VideoPlanRevisionId" });

            migrationBuilder.CreateIndex(
                name: "IX_VideoPlanRevisions_OpportunityId",
                table: "VideoPlanRevisions",
                column: "OpportunityId");

            migrationBuilder.CreateIndex(
                name: "IX_VideoPlanRevisions_Status_SeriesKey_TargetDate",
                table: "VideoPlanRevisions",
                columns: new[] { "Status", "SeriesKey", "TargetDate" });

            migrationBuilder.CreateIndex(
                name: "IX_VideoPlanRevisions_VideoPlanId_Number",
                table: "VideoPlanRevisions",
                columns: new[] { "VideoPlanId", "Number" },
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "OpportunityObservations");

            migrationBuilder.DropTable(
                name: "OpportunityOperations");

            migrationBuilder.DropTable(
                name: "VideoPlanOperations");

            migrationBuilder.DropTable(
                name: "VideoPlanProductionLinks");

            migrationBuilder.DropTable(
                name: "VideoPlanThemeReviews");

            migrationBuilder.DropTable(
                name: "VideoPlanRevisions");

            migrationBuilder.DropTable(
                name: "Opportunities");

            migrationBuilder.DropTable(
                name: "VideoPlans");
        }
    }
}
