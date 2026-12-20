"""Typed Pulumi configuration loader and naming convention helpers."""

import pulumi
import pulumi_aws as aws
from pydantic import BaseModel, ConfigDict


class AppInfraConfig(BaseModel):
    """Strictly typed configuration for the Portfolio Pulumi stack."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    environment: str
    aws_region: str = "us-east-1"
    aws_account_id: str
    project_name: str = "portfolio"
    enable_custom_domain: bool = False
    domain_name: str = "pavel.stsefanovich.com"
    ses_domain_name: str = "stsefanovich.com"
    ses_sender_email: str = "noreply@stsefanovich.com"
    foundation_dns_zone_ssm_path: str = (
        "/global/us-east-1/cloud-foundation/dns/stsefanovich.com/zone_id"
    )
    foundation_cert_arn_ssm_path: str = (
        "/global/us-east-1/cloud-foundation/acm/stsefanovich.com/wildcard_cert_arn"
    )
    cognito_domain_prefix: str = ""
    contact_recipient_email: pulumi.Output[str] | None = None
    owner_email: pulumi.Output[str] | None = None
    pow_hmac_secret: pulumi.Output[str] | None = None
    log_retention_days: int = 7
    api_throttle_rate_limit: float = 2.0
    api_throttle_burst_limit: int = 5
    protect_stateful_resources: bool = True

    def resolved_cognito_domain_prefix(self) -> str:
        """Return configured Cognito Hosted UI prefix or default without AWS account ID."""
        return (
            self.cognito_domain_prefix.strip()
            or f"stsefanovich-{self.project_name}-{self.environment}"
        )

    def bucket_name(self, purpose: str) -> str:
        """Enforce ${aws_account_id}-${aws_region}-${env}-portfolio-<purpose> S3 convention."""
        return (
            f"{self.aws_account_id}-{self.aws_region}-"
            f"{self.environment}-{self.project_name}-{purpose}"
        )

    def resource_name(self, group: str, purpose: str) -> str:
        """Enforce ${env}-${aws_region}-<class_or_group>-portfolio-<purpose_or_name>."""
        return f"{self.environment}-{self.aws_region}-{group}-{self.project_name}-{purpose}"

    def ssm_path(self, category: str, purpose: str) -> str:
        """Enforce /${env}/${aws_region}/portfolio/<category>/<parameter_name>."""
        return f"/{self.environment}/{self.aws_region}/{self.project_name}/{category}/{purpose}"

    def default_tags(self) -> dict[str, str]:
        """Standard AWS resource tags."""
        return {
            "ManagedBy": "Pulumi-Python",
            "Project": self.project_name,
            "Environment": self.environment,
        }


def load_infra_config() -> AppInfraConfig:
    """Read Pulumi stack config and current AWS caller identity."""
    cfg = pulumi.Config()
    aws_cfg = pulumi.Config("aws")
    caller = aws.get_caller_identity()
    environment = cfg.get("environment") or pulumi.get_stack()
    protect_stateful = cfg.get_bool("protectStatefulResources")
    if protect_stateful is None:
        protect_stateful = environment == "prod"

    rate_limit_raw = cfg.get_float("apiThrottleRateLimit")
    burst_limit_raw = cfg.get_int("apiThrottleBurstLimit")

    return AppInfraConfig(
        environment=environment,
        aws_region=aws_cfg.get("region") or "us-east-1",
        aws_account_id=caller.account_id,
        enable_custom_domain=cfg.get_bool("enableCustomDomain") or False,
        domain_name=cfg.get("domainName") or "pavel.stsefanovich.com",
        ses_domain_name=cfg.get("sesDomainName") or "stsefanovich.com",
        ses_sender_email=cfg.get("sesSenderEmail") or "noreply@stsefanovich.com",
        foundation_dns_zone_ssm_path=cfg.get("foundationDnsZoneSsmPath")
        or "/global/us-east-1/cloud-foundation/dns/stsefanovich.com/zone_id",
        foundation_cert_arn_ssm_path=cfg.get("foundationCertArnSsmPath")
        or "/global/us-east-1/cloud-foundation/acm/stsefanovich.com/wildcard_cert_arn",
        cognito_domain_prefix=cfg.get("cognitoDomainPrefix") or "",
        contact_recipient_email=cfg.get_secret("contactRecipientEmail"),
        owner_email=cfg.get_secret("ownerEmail"),
        pow_hmac_secret=cfg.get_secret("powHmacSecret"),
        log_retention_days=cfg.get_int("logRetentionDays") or 7,
        api_throttle_rate_limit=rate_limit_raw if rate_limit_raw is not None else 2.0,
        api_throttle_burst_limit=burst_limit_raw if burst_limit_raw is not None else 5,
        protect_stateful_resources=protect_stateful,
    )
