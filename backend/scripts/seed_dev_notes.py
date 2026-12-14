"""Seed local gitignored Field Notes (.local-data/content/) for offline dev preview."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from portfolio_api.config.settings import AppSettings
from portfolio_api.data.notes_models import FieldNoteCreateRequest
from portfolio_api.data.notes_storage import LocalNotesStorage
from portfolio_api.logic.notes_service import NotesService

SAMPLE_NOTES = [
    FieldNoteCreateRequest(
        url="https://youtu.be/CbH_hTv5xfc?si=NH5DjWqZ_v761un9",
        note=(
            "Worth bookmarking — clean walkthrough and ideas worth revisiting "
            "for platform and AI engineering workflows."
        ),
        tags=["AI", "Video", "Engineering"],
    ),
    FieldNoteCreateRequest(
        url="https://modelcontextprotocol.io/introduction",
        title="Model Context Protocol (MCP) Specification",
        summary=(
            "Open protocol for connecting LLM applications to external tools, "
            "data sources, and workflows."
        ),
        note=(
            "Core reference behind our internal Bedrock/FastAPI knowledge MCP server "
            "connecting GitHub & Jira context to Cursor."
        ),
        tags=["AI", "MCP"],
    ),
    FieldNoteCreateRequest(
        url="https://opentofu.org/docs/",
        title="OpenTofu Documentation",
        summary=(
            "Open-source infrastructure-as-code engine and drop-in "
            "Terraform-compatible CLI."
        ),
        note=(
            "Powers our cloud-foundation OpenTofu + Terragrunt layer "
            "with native S3 state locking."
        ),
        tags=["IaC", "Cloud"],
    ),
    FieldNoteCreateRequest(
        url="https://docs.aws.amazon.com/wellarchitected/latest/serverless-applications-lens/welcome.html",
        title="AWS Well-Architected Serverless Applications Lens",
        summary=(
            "Architectural best practices for designing, deploying, and operating "
            "serverless AWS workloads."
        ),
        note=(
            "Great checklist for keeping API Gateway, Lambda, and S3 edge workloads "
            "low-cost and zero-VPC."
        ),
        tags=["AWS", "Serverless"],
    ),
    FieldNoteCreateRequest(
        url="https://sre.google/sre-book/table-of-contents/",
        title="Google Site Reliability Engineering (SRE) Book",
        summary=(
            "Foundational practices on SLOs, error budgets, automation, "
            "and eliminating operational toil."
        ),
        note=(
            "Timeless mental models for treating operations as a software "
            "engineering problem."
        ),
        tags=["SRE", "Ops"],
    ),
    FieldNoteCreateRequest(
        url="https://www.pulumi.com/docs/iac/concepts/",
        title="Pulumi Infrastructure as Code Architecture & Concepts",
        summary=(
            "Declarative infrastructure in general-purpose languages with typed "
            "configs and component abstractions."
        ),
        note=(
            "Clean reference when designing modular Python component resources "
            "over SSM contracts."
        ),
        tags=["IaC", "Pulumi"],
    ),
    FieldNoteCreateRequest(
        url="https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final",
        title="NIST SP 800-53 Rev. 5 Security & Privacy Controls",
        summary=(
            "Catalog of security and privacy controls for federal and regulated "
            "information systems."
        ),
        note=(
            "Everyday baseline for AWS GovCloud hardening, FIPS 140 boundaries, "
            "and automated compliance."
        ),
        tags=["Security", "GovCloud"],
    ),
    FieldNoteCreateRequest(
        url="https://istio.io/latest/docs/concepts/what-is-istio/",
        title="Istio Service Mesh Architecture",
        summary=(
            "Zero-trust mTLS, traffic routing, and observability layer for "
            "Kubernetes clusters."
        ),
        note=(
            "Useful reference when operating multi-cluster EKS service meshes "
            "across staging and production."
        ),
        tags=["Kubernetes", "Security"],
    ),
]


def seed_local_notes() -> None:
    """Populate .local-data/content/ locally (never committed to git)."""
    settings = AppSettings.load("dev")
    storage = LocalNotesStorage(root_dir=settings.resolved_local_content_dir())
    if storage.load_items():
        print(f"Field Notes already seeded at {settings.resolved_local_content_dir()}")
        return

    service = NotesService(settings=settings, storage=storage)
    base_time = datetime.now(UTC)
    for idx, req in enumerate(SAMPLE_NOTES):
        ts = (base_time - timedelta(days=idx)).isoformat()
        note, _ = service.create_note(req, created_at=ts)
        print(f"Seeded [{note.kind}] {note.title} ({note.url}) -> thumb={note.thumbnail_path}")

    print(f"Done! Local Field Notes stored in {settings.resolved_local_content_dir()}")


if __name__ == "__main__":
    seed_local_notes()
