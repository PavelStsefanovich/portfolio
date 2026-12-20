"""Pulumi component for private S3 buckets (static web assets & Field Notes content)."""

from dataclasses import dataclass

import pulumi
import pulumi_aws as aws

from config import AppInfraConfig


@dataclass
class StorageResources:
    """Provisioned S3 buckets for frontend SPA assets and Field Notes feed/thumbs."""

    web_bucket: aws.s3.Bucket
    content_bucket: aws.s3.Bucket


def create_storage_resources(cfg: AppInfraConfig) -> StorageResources:
    """Provision private S3 buckets with PublicAccessBlock and content versioning."""
    stateful_opts = pulumi.ResourceOptions(
        protect=cfg.protect_stateful_resources,
        retain_on_delete=cfg.protect_stateful_resources,
    )

    web_bucket = aws.s3.Bucket(
        cfg.bucket_name("web-assets"),
        bucket=cfg.bucket_name("web-assets"),
        tags=cfg.default_tags(),
    )
    aws.s3.BucketPublicAccessBlock(
        f"{cfg.environment}-web-assets-pab",
        bucket=web_bucket.id,
        block_public_acls=True,
        block_public_policy=True,
        ignore_public_acls=True,
        restrict_public_buckets=True,
    )

    content_bucket = aws.s3.Bucket(
        cfg.bucket_name("content"),
        bucket=cfg.bucket_name("content"),
        tags=cfg.default_tags(),
        opts=stateful_opts,
    )
    aws.s3.BucketPublicAccessBlock(
        f"{cfg.environment}-content-pab",
        bucket=content_bucket.id,
        block_public_acls=True,
        block_public_policy=True,
        ignore_public_acls=True,
        restrict_public_buckets=True,
    )
    aws.s3.BucketVersioning(
        f"{cfg.environment}-content-versioning",
        bucket=content_bucket.id,
        versioning_configuration=aws.s3.BucketVersioningVersioningConfigurationArgs(
            status="Enabled"
        ),
    )

    aws.ssm.Parameter(
        f"{cfg.environment}-ssm-web-bucket",
        name=cfg.ssm_path("storage", "web_bucket_name"),
        type="String",
        value=web_bucket.bucket,
        tags=cfg.default_tags(),
    )
    aws.ssm.Parameter(
        f"{cfg.environment}-ssm-content-bucket",
        name=cfg.ssm_path("storage", "content_bucket_name"),
        type="String",
        value=content_bucket.bucket,
        tags=cfg.default_tags(),
    )

    return StorageResources(web_bucket=web_bucket, content_bucket=content_bucket)
