"""Pulumi component for Amazon SES domain identity and Route 53 DKIM verification."""

from dataclasses import dataclass

import pulumi_aws as aws

from config import AppInfraConfig


@dataclass
class EmailResources:
    """Provisioned SES domain identity, DKIM config, and optional Route 53 DNS records."""

    domain_identity: aws.ses.DomainIdentity
    domain_dkim: aws.ses.DomainDkim
    verification_record: aws.route53.Record | None
    dkim_records: list[aws.route53.Record]


def create_email_resources(cfg: AppInfraConfig) -> EmailResources:
    """Provision Amazon SES domain identity (stsefanovich.com) and Route 53 DKIM records."""
    domain_identity = aws.ses.DomainIdentity(
        cfg.resource_name("ses", "domain"),
        domain=cfg.ses_domain_name,
    )
    domain_dkim = aws.ses.DomainDkim(
        cfg.resource_name("ses", "dkim"),
        domain=domain_identity.domain,
    )

    verification_record: aws.route53.Record | None = None
    dkim_records: list[aws.route53.Record] = []

    if cfg.enable_custom_domain:
        zone_param = aws.ssm.get_parameter(name=cfg.foundation_dns_zone_ssm_path)
        zone_id = zone_param.value

        verification_record = aws.route53.Record(
            f"{cfg.environment}-ses-verification",
            zone_id=zone_id,
            name=f"_amazonses.{cfg.ses_domain_name}",
            type="TXT",
            ttl=600,
            records=[domain_identity.verification_token],
        )

        for idx in range(3):
            token = domain_dkim.dkim_tokens[idx]
            dkim_records.append(
                aws.route53.Record(
                    f"{cfg.environment}-ses-dkim-{idx + 1}",
                    zone_id=zone_id,
                    name=token.apply(lambda t: f"{t}._domainkey.{cfg.ses_domain_name}"),
                    type="CNAME",
                    ttl=600,
                    records=[token.apply(lambda t: f"{t}.dkim.amazonses.com")],
                )
            )

    return EmailResources(
        domain_identity=domain_identity,
        domain_dkim=domain_dkim,
        verification_record=verification_record,
        dkim_records=dkim_records,
    )
