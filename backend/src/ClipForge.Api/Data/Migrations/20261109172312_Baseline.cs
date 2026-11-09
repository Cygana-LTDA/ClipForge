using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ClipForge.Api.Data.Migrations
{
    /// <inheritdoc />
    public partial class Baseline : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // The MVP used EnsureCreated, so production databases already have
            // these tables but no migration history. IF NOT EXISTS makes this
            // migration a safe bridge for both those databases and fresh ones.
            migrationBuilder.Sql("""
                CREATE TABLE IF NOT EXISTS "Jobs" (
                    "Id" TEXT NOT NULL CONSTRAINT "PK_Jobs" PRIMARY KEY,
                    "Kind" TEXT NOT NULL,
                    "Status" TEXT NOT NULL,
                    "ProjectId" TEXT NULL,
                    "ClipId" TEXT NULL,
                    "Progress" INTEGER NOT NULL,
                    "ErrorMessage" TEXT NULL,
                    "CreatedAt" TEXT NOT NULL,
                    "StartedAt" TEXT NULL,
                    "CompletedAt" TEXT NULL
                );
                """);
            migrationBuilder.Sql("""
                CREATE TABLE IF NOT EXISTS "Projects" (
                    "Id" TEXT NOT NULL CONSTRAINT "PK_Projects" PRIMARY KEY,
                    "Name" TEXT NOT NULL,
                    "OriginalFileName" TEXT NOT NULL,
                    "SourcePath" TEXT NOT NULL,
                    "DurationSeconds" REAL NOT NULL,
                    "Width" INTEGER NOT NULL,
                    "Height" INTEGER NOT NULL,
                    "Fps" REAL NOT NULL,
                    "VideoCodec" TEXT NOT NULL,
                    "AudioCodec" TEXT NULL,
                    "HasAudio" INTEGER NOT NULL,
                    "FileSizeBytes" INTEGER NOT NULL,
                    "OriginalCreator" TEXT NOT NULL,
                    "SourceReference" TEXT NOT NULL,
                    "AuthorizationType" TEXT NOT NULL,
                    "AuthorizationNotes" TEXT NOT NULL,
                    "TranscriptJsonPath" TEXT NULL,
                    "TranscriptSrtPath" TEXT NULL,
                    "CreatedAt" TEXT NOT NULL
                );
                """);
            migrationBuilder.Sql("""
                CREATE TABLE IF NOT EXISTS "Clips" (
                    "Id" TEXT NOT NULL CONSTRAINT "PK_Clips" PRIMARY KEY,
                    "ProjectId" TEXT NOT NULL,
                    "Title" TEXT NOT NULL,
                    "StartSeconds" REAL NOT NULL,
                    "EndSeconds" REAL NOT NULL,
                    "SubtitlesEnabled" INTEGER NOT NULL,
                    "Status" TEXT NOT NULL,
                    "OutputPath" TEXT NULL,
                    "ErrorMessage" TEXT NULL,
                    "CreatedAt" TEXT NOT NULL,
                    CONSTRAINT "FK_Clips_Projects_ProjectId" FOREIGN KEY ("ProjectId") REFERENCES "Projects" ("Id") ON DELETE CASCADE
                );
                """);
            migrationBuilder.Sql("CREATE INDEX IF NOT EXISTS \"IX_Clips_ProjectId\" ON \"Clips\" (\"ProjectId\");");
            migrationBuilder.Sql("CREATE INDEX IF NOT EXISTS \"IX_Jobs_Status_CreatedAt\" ON \"Jobs\" (\"Status\", \"CreatedAt\");");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "Clips");

            migrationBuilder.DropTable(
                name: "Jobs");

            migrationBuilder.DropTable(
                name: "Projects");
        }
    }
}
