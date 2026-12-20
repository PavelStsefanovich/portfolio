"""Default profile, Current Craft, and Featured Repos matching siteContent.ts."""

from __future__ import annotations

from portfolio_api.data.craft_models import CraftItem
from portfolio_api.data.default_repos import default_featured_repos
from portfolio_api.data.profile_models import ProfileConfig

__all__ = ["default_craft_items", "default_featured_repos", "default_profile"]


def default_profile() -> ProfileConfig:
    """Return baseline PROFILE metadata."""
    return ProfileConfig(
        name="Pavel Stsefanovich",
        domain="pavel.stsefanovich.com",
        city="Austin, TX",
        location="Austin, TX · Hybrid & Remote (US)",
        roleLine="Cloud, DevSecOps & AI Platform Engineer",
        bio=(
            "I build calm, self-healing cloud foundations across AWS Commercial & GovCloud, "
            "automated FedRAMP/NIST security pipelines, and Bedrock agentic and MCP developer "
            "platforms that help teams ship faster."
        ),
        experienceTagline="13+ yrs shipping resilient systems",
        githubUrl="https://github.com/PavelStsefanovich",
        linkedinUrl="https://www.linkedin.com/in/pavel-stsefanovich",
    )


def default_craft_items() -> list[CraftItem]:
    """Return baseline 4-item Current Craft list."""
    return [
        CraftItem(
            tag="AI",
            tone="sky",
            summary="Amazon Bedrock (Claude), MCP servers & Agentic SDLC",
        ),
        CraftItem(
            tag="IaC",
            tone="indigo",
            summary="OpenTofu, Terragrunt & Pulumi (Python)",
        ),
        CraftItem(
            tag="Sec",
            tone="emerald",
            summary="AWS GovCloud, FedRAMP, NIST 800-53 & FIPS 140",
        ),
        CraftItem(
            tag="Ops",
            tone="amber",
            summary="Amazon EKS (Istio), ECS & ARM64 Serverless",
        ),
    ]
