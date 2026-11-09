using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddMonitoredDiscovery : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "Creators",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    Name = table.Column<string>(type: "TEXT", maxLength: 200, nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_Creators", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "MonitoredChannels",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    CreatorId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Provider = table.Column<string>(type: "TEXT", maxLength: 30, nullable: false),
                    ExternalChannelId = table.Column<string>(type: "TEXT", maxLength: 200, nullable: false),
                    CanonicalUrl = table.Column<string>(type: "TEXT", nullable: false),
                    Name = table.Column<string>(type: "TEXT", maxLength: 200, nullable: false),
                    IsActive = table.Column<bool>(type: "INTEGER", nullable: false),
                    PollIntervalMinutes = table.Column<int>(type: "INTEGER", nullable: false),
                    IncludeShorts = table.Column<bool>(type: "INTEGER", nullable: false),
                    MinimumDurationSeconds = table.Column<int>(type: "INTEGER", nullable: false),
                    NextPollAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false),
                    LastAttemptAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: true),
                    LastSuccessAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: true),
                    LastReconciledAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: true),
                    LastError = table.Column<string>(type: "TEXT", maxLength: 1000, nullable: true),
                    ConsecutiveFailures = table.Column<int>(type: "INTEGER", nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_MonitoredChannels", x => x.Id);
                    table.ForeignKey(
                        name: "FK_MonitoredChannels_Creators_CreatorId",
                        column: x => x.CreatorId,
                        principalTable: "Creators",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "DiscoveredMedia",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    MonitoredChannelId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Provider = table.Column<string>(type: "TEXT", maxLength: 30, nullable: false),
                    ExternalMediaId = table.Column<string>(type: "TEXT", maxLength: 200, nullable: false),
                    Url = table.Column<string>(type: "TEXT", nullable: false),
                    Title = table.Column<string>(type: "TEXT", maxLength: 500, nullable: false),
                    ThumbnailUrl = table.Column<string>(type: "TEXT", nullable: true),
                    DurationSeconds = table.Column<double>(type: "REAL", nullable: true),
                    PublishedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: true),
                    MediaType = table.Column<string>(type: "TEXT", maxLength: 30, nullable: false),
                    LiveStatus = table.Column<string>(type: "TEXT", maxLength: 30, nullable: false),
                    EditorialState = table.Column<string>(type: "TEXT", maxLength: 30, nullable: false),
                    Priority = table.Column<int>(type: "INTEGER", nullable: false),
                    PriorityReason = table.Column<string>(type: "TEXT", nullable: false),
                    FirstDiscoveredAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false),
                    LastSeenAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false),
                    DecidedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: true),
                    ProjectId = table.Column<Guid>(type: "TEXT", nullable: true),
                    LastJobId = table.Column<Guid>(type: "TEXT", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_DiscoveredMedia", x => x.Id);
                    table.ForeignKey(
                        name: "FK_DiscoveredMedia_Jobs_LastJobId",
                        column: x => x.LastJobId,
                        principalTable: "Jobs",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.SetNull);
                    table.ForeignKey(
                        name: "FK_DiscoveredMedia_MonitoredChannels_MonitoredChannelId",
                        column: x => x.MonitoredChannelId,
                        principalTable: "MonitoredChannels",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_DiscoveredMedia_Projects_ProjectId",
                        column: x => x.ProjectId,
                        principalTable: "Projects",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.SetNull);
                });

            migrationBuilder.CreateTable(
                name: "DiscoveryPolls",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "TEXT", nullable: false),
                    MonitoredChannelId = table.Column<Guid>(type: "TEXT", nullable: false),
                    Source = table.Column<string>(type: "TEXT", maxLength: 30, nullable: false),
                    Status = table.Column<string>(type: "TEXT", maxLength: 30, nullable: false),
                    StartedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: false),
                    CompletedAt = table.Column<DateTimeOffset>(type: "TEXT", nullable: true),
                    ItemsFound = table.Column<int>(type: "INTEGER", nullable: false),
                    ItemsAdded = table.Column<int>(type: "INTEGER", nullable: false),
                    ItemsUpdated = table.Column<int>(type: "INTEGER", nullable: false),
                    ErrorMessage = table.Column<string>(type: "TEXT", maxLength: 1000, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_DiscoveryPolls", x => x.Id);
                    table.ForeignKey(
                        name: "FK_DiscoveryPolls_MonitoredChannels_MonitoredChannelId",
                        column: x => x.MonitoredChannelId,
                        principalTable: "MonitoredChannels",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_DiscoveredMedia_EditorialState_Priority",
                table: "DiscoveredMedia",
                columns: new[] { "EditorialState", "Priority" });

            migrationBuilder.CreateIndex(
                name: "IX_DiscoveredMedia_LastJobId",
                table: "DiscoveredMedia",
                column: "LastJobId");

            migrationBuilder.CreateIndex(
                name: "IX_DiscoveredMedia_MonitoredChannelId",
                table: "DiscoveredMedia",
                column: "MonitoredChannelId");

            migrationBuilder.CreateIndex(
                name: "IX_DiscoveredMedia_ProjectId",
                table: "DiscoveredMedia",
                column: "ProjectId");

            migrationBuilder.CreateIndex(
                name: "IX_DiscoveredMedia_Provider_ExternalMediaId",
                table: "DiscoveredMedia",
                columns: new[] { "Provider", "ExternalMediaId" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_DiscoveryPolls_MonitoredChannelId_StartedAt",
                table: "DiscoveryPolls",
                columns: new[] { "MonitoredChannelId", "StartedAt" });

            migrationBuilder.CreateIndex(
                name: "IX_MonitoredChannels_CreatorId",
                table: "MonitoredChannels",
                column: "CreatorId");

            migrationBuilder.CreateIndex(
                name: "IX_MonitoredChannels_IsActive_NextPollAt",
                table: "MonitoredChannels",
                columns: new[] { "IsActive", "NextPollAt" });

            migrationBuilder.CreateIndex(
                name: "IX_MonitoredChannels_Provider_ExternalChannelId",
                table: "MonitoredChannels",
                columns: new[] { "Provider", "ExternalChannelId" },
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "DiscoveredMedia");

            migrationBuilder.DropTable(
                name: "DiscoveryPolls");

            migrationBuilder.DropTable(
                name: "MonitoredChannels");

            migrationBuilder.DropTable(
                name: "Creators");
        }
    }
}
