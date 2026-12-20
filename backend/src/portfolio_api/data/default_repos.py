"""Default Featured Repositories matching frontend/src/data/siteContent.ts."""

from __future__ import annotations

from portfolio_api.data.repos_models import FeaturedRepo


def default_featured_repos() -> list[FeaturedRepo]:
    """Return baseline Featured Repositories ordered newest-first (top-left)."""
    return [
        FeaturedRepo(
            id="portfolio",
            name="portfolio",
            language="Python / TypeScript",
            description=(
                "This site's full source and Pulumi Python 3.13 stack: edge-cached React "
                "Bento Hub + ARM64 serverless contact & Field Notes API with self-hosted "
                "SHA-256 Proof-of-Work."
            ),
            url="https://github.com/PavelStsefanovich/portfolio",
            icon="zap",
            highlights=["CloudFront OAC", "ARM64 Lambda", "Self-Hosted PoW"],
            pinned=False,
            created_at="2026-04-04T00:00:00+00:00",
            updated_at="2026-04-04T00:00:00+00:00",
        ),
        FeaturedRepo(
            id="cloud-foundation",
            name="cloud-foundation",
            language="OpenTofu / Terragrunt",
            description=(
                "Multi-account AWS foundational infrastructure publishing Route 53, wildcard "
                "ACM, KMS Pulumi state, and least-privilege GitHub OIDC contracts via SSM."
            ),
            url="https://github.com/PavelStsefanovich/cloud-foundation",
            icon="layers",
            highlights=["Terragrunt DAG", "SSM Contracts", "GitHub OIDC"],
            pinned=False,
            created_at="2026-04-03T00:00:00+00:00",
            updated_at="2026-04-03T00:00:00+00:00",
        ),
        FeaturedRepo(
            id="password-manager",
            name="password-manager",
            language="Go / Crypto",
            description=(
                "Offline, zero-trust password manager storing secrets in a single encrypted "
                ".spmv vault (Argon2id + XChaCha20-Poly1305) across desktop GUI, CLI & Android."
            ),
            url="https://github.com/PavelStsefanovich/password-manager",
            icon="shield",
            highlights=["Argon2id", "XChaCha20-Poly1305", "Zero Network"],
            pinned=False,
            created_at="2026-04-02T00:00:00+00:00",
            updated_at="2026-04-02T00:00:00+00:00",
        ),
        FeaturedRepo(
            id="lib_powershell",
            name="lib_powershell",
            language="PowerShell",
            description=(
                "Modular PowerShell automation library and reusable operational helpers built "
                "for fleet configuration, release engineering, and Windows/hybrid workflows."
            ),
            url="https://github.com/PavelStsefanovich/lib_powershell",
            icon="terminal",
            highlights=["Automation", "Fleet Ops", "Reusable Modules"],
            pinned=False,
            created_at="2026-04-01T00:00:00+00:00",
            updated_at="2026-04-01T00:00:00+00:00",
        ),
    ]
