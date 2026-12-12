<#
.SYNOPSIS
    Manage the local PostgreSQL + pgvector development database on Windows/PowerShell.
.EXAMPLE
    .\scripts\db.ps1 start
    .\scripts\db.ps1 migrate
    .\scripts\db.ps1 seed -IssueTokens
    .\scripts\db.ps1 reset
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [ValidateSet("start", "stop", "reset", "migrate", "seed", "status")]
    [string]$Action,

    [switch]$IssueTokens
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$BackendDir = Join-Path $RepoRoot "backend"

function Assert-EnvFile {
    $envFile = Join-Path $RepoRoot ".env"
    if (-not (Test-Path $envFile)) {
        throw "Missing .env file at '$envFile'. Copy .env.example to .env and set POSTGRES_PASSWORD."
    }
}

Push-Location $RepoRoot
try {
    switch ($Action) {
        "start" {
            Assert-EnvFile
            docker compose up -d --wait
        }
        "stop" {
            docker compose down
        }
        "status" {
            docker compose ps
        }
        "migrate" {
            Assert-EnvFile
            Push-Location $BackendDir
            try {
                uv run python -m alembic upgrade head
            } finally {
                Pop-Location
            }
        }
        "seed" {
            Assert-EnvFile
            Push-Location $BackendDir
            try {
                if ($IssueTokens) {
                    uv run python -m app.devtools.seed --issue-tokens
                } else {
                    uv run python -m app.devtools.seed
                }
            } finally {
                Pop-Location
            }
        }
        "reset" {
            Assert-EnvFile
            docker compose down -v
            docker compose up -d --wait
            Push-Location $BackendDir
            try {
                uv run python -m alembic upgrade head
                uv run python -m app.devtools.seed
            } finally {
                Pop-Location
            }
        }
    }
} finally {
    Pop-Location
}
