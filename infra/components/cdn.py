"""Pulumi component for CloudFront CDN, JS 2.0 edge functions, S3 OAC, and Route 53 aliases."""

import json
from dataclasses import dataclass

import pulumi
import pulumi_aws as aws

from components.api import ApiResources
from components.storage import StorageResources
from config import AppInfraConfig

# AWS-managed CloudFront cache, origin request, and response headers policy IDs.
CACHE_POLICY_CACHING_OPTIMIZED = "658327ea-f89d-4fab-a63d-7e88639e58f6"
CACHE_POLICY_CACHING_DISABLED = "4135ea2d-6df8-44a3-9df3-4b5a84be39ad"
ORIGIN_REQUEST_POLICY_ALL_VIEWER_EXCEPT_HOST = "b689b0a8-53d0-40ab-baf2-68738e2966ac"
RESPONSE_HEADERS_POLICY_SECURITY_HEADERS = "67f7725c-6f97-4210-82d7-5512b31e9d03"

_SPA_REWRITE_JS = """
function handler(event) {
  var request = event.request;
  var uri = request.uri || "/";
  var lastSegment = uri.substring(uri.lastIndexOf("/") + 1);
  if (lastSegment.indexOf(".") === -1) {
    request.uri = "/index.html";
  }
  return request;
}
""".strip()

_FEED_GUARD_JS = """
function handler(event) {
  var request = event.request;
  var uri = request.uri || "";
  if (/^\\/feed\\/(manifest|page-[1-9][0-9]*)\\.json$/.test(uri)) {
    return request;
  }
  return {
    statusCode: 404,
    statusDescription: "Not Found",
    headers: {
      "content-type": { value: "application/json" },
      "cache-control": { value: "no-store" }
    },
    body: '{"detail":"Not found"}'
  };
}
""".strip()


@dataclass
class CdnResources:
    """Provisioned CloudFront distribution and resolved public site URL."""

    distribution: aws.cloudfront.Distribution
    site_url: pulumi.Output[str]


def create_cdn_resources(
    cfg: AppInfraConfig,
    storage: StorageResources,
    api: ApiResources,
) -> CdnResources:
    """Provision CloudFront CDN, JS 2.0 edge functions, S3 OAC policies, and Route 53 aliases."""
    oac = aws.cloudfront.OriginAccessControl(
        cfg.resource_name("cdn", "s3-oac"),
        name=cfg.resource_name("cdn", "s3-oac"),
        origin_access_control_origin_type="s3",
        signing_behavior="always",
        signing_protocol="sigv4",
    )

    spa_fn_name = cfg.resource_name("cdn", "spa-rewrite")
    feed_fn_name = cfg.resource_name("cdn", "feed-guard")

    # CloudFront Function logs always land in us-east-1 regardless of edge POP.
    spa_fn_logs = aws.cloudwatch.LogGroup(
        cfg.resource_name("logs", "cf-spa-rewrite"),
        name=f"/aws/cloudfront/function/{spa_fn_name}",
        retention_in_days=cfg.log_retention_days,
        region="us-east-1",
        tags=cfg.default_tags(),
    )
    feed_fn_logs = aws.cloudwatch.LogGroup(
        cfg.resource_name("logs", "cf-feed-guard"),
        name=f"/aws/cloudfront/function/{feed_fn_name}",
        retention_in_days=cfg.log_retention_days,
        region="us-east-1",
        tags=cfg.default_tags(),
    )

    spa_rewrite_fn = aws.cloudfront.Function(
        spa_fn_name,
        name=spa_fn_name,
        runtime="cloudfront-js-2.0",
        comment="Rewrite extensionless SPA routes to /index.html without masking /api/* errors",
        publish=True,
        code=_SPA_REWRITE_JS,
        opts=pulumi.ResourceOptions(depends_on=[spa_fn_logs]),
    )
    feed_guard_fn = aws.cloudfront.Function(
        feed_fn_name,
        name=feed_fn_name,
        runtime="cloudfront-js-2.0",
        comment="Allowlist /feed/manifest.json & /feed/page-N.json and block /feed/items.json",
        publish=True,
        code=_FEED_GUARD_JS,
        opts=pulumi.ResourceOptions(depends_on=[feed_fn_logs]),
    )

    api_domain = api.api_endpoint.apply(lambda ep: ep.replace("https://", "").rstrip("/"))

    aliases: list[str] = []
    viewer_cert = aws.cloudfront.DistributionViewerCertificateArgs(
        cloudfront_default_certificate=True
    )
    route53_zone_id: str | None = None

    if cfg.enable_custom_domain:
        zone_param = aws.ssm.get_parameter(name=cfg.foundation_dns_zone_ssm_path)
        cert_param = aws.ssm.get_parameter(name=cfg.foundation_cert_arn_ssm_path)
        route53_zone_id = zone_param.value
        aliases = [cfg.domain_name]
        viewer_cert = aws.cloudfront.DistributionViewerCertificateArgs(
            acm_certificate_arn=cert_param.value,
            ssl_support_method="sni-only",
            minimum_protocol_version="TLSv1.2_2021",
        )

    distribution = aws.cloudfront.Distribution(
        cfg.resource_name("cdn", "distribution"),
        enabled=True,
        is_ipv6_enabled=True,
        default_root_object="index.html",
        aliases=aliases,
        origins=[
            aws.cloudfront.DistributionOriginArgs(
                origin_id="s3-web-assets",
                domain_name=storage.web_bucket.bucket_regional_domain_name,
                origin_access_control_id=oac.id,
            ),
            aws.cloudfront.DistributionOriginArgs(
                origin_id="s3-content",
                domain_name=storage.content_bucket.bucket_regional_domain_name,
                origin_access_control_id=oac.id,
            ),
            aws.cloudfront.DistributionOriginArgs(
                origin_id="http-api",
                domain_name=api_domain,
                custom_origin_config=aws.cloudfront.DistributionOriginCustomOriginConfigArgs(
                    http_port=80,
                    https_port=443,
                    origin_protocol_policy="https-only",
                    origin_ssl_protocols=["TLSv1.2"],
                ),
            ),
        ],
        default_cache_behavior=aws.cloudfront.DistributionDefaultCacheBehaviorArgs(
            target_origin_id="s3-web-assets",
            viewer_protocol_policy="redirect-to-https",
            allowed_methods=["GET", "HEAD", "OPTIONS"],
            cached_methods=["GET", "HEAD"],
            compress=True,
            cache_policy_id=CACHE_POLICY_CACHING_OPTIMIZED,
            response_headers_policy_id=RESPONSE_HEADERS_POLICY_SECURITY_HEADERS,
            function_associations=[
                aws.cloudfront.DistributionDefaultCacheBehaviorFunctionAssociationArgs(
                    event_type="viewer-request",
                    function_arn=spa_rewrite_fn.arn,
                )
            ],
        ),
        ordered_cache_behaviors=[
            aws.cloudfront.DistributionOrderedCacheBehaviorArgs(
                path_pattern="/api/*",
                target_origin_id="http-api",
                viewer_protocol_policy="redirect-to-https",
                allowed_methods=[
                    "DELETE",
                    "GET",
                    "HEAD",
                    "OPTIONS",
                    "PATCH",
                    "POST",
                    "PUT",
                ],
                cached_methods=["GET", "HEAD"],
                cache_policy_id=CACHE_POLICY_CACHING_DISABLED,
                origin_request_policy_id=ORIGIN_REQUEST_POLICY_ALL_VIEWER_EXCEPT_HOST,
                response_headers_policy_id=RESPONSE_HEADERS_POLICY_SECURITY_HEADERS,
            ),
            aws.cloudfront.DistributionOrderedCacheBehaviorArgs(
                path_pattern="/feed/*",
                target_origin_id="s3-content",
                viewer_protocol_policy="redirect-to-https",
                allowed_methods=["GET", "HEAD"],
                cached_methods=["GET", "HEAD"],
                compress=True,
                cache_policy_id=CACHE_POLICY_CACHING_OPTIMIZED,
                response_headers_policy_id=RESPONSE_HEADERS_POLICY_SECURITY_HEADERS,
                function_associations=[
                    aws.cloudfront.DistributionOrderedCacheBehaviorFunctionAssociationArgs(
                        event_type="viewer-request",
                        function_arn=feed_guard_fn.arn,
                    )
                ],
            ),
            aws.cloudfront.DistributionOrderedCacheBehaviorArgs(
                path_pattern="/thumbs/*",
                target_origin_id="s3-content",
                viewer_protocol_policy="redirect-to-https",
                allowed_methods=["GET", "HEAD"],
                cached_methods=["GET", "HEAD"],
                compress=True,
                cache_policy_id=CACHE_POLICY_CACHING_OPTIMIZED,
                response_headers_policy_id=RESPONSE_HEADERS_POLICY_SECURITY_HEADERS,
            ),
        ],
        restrictions=aws.cloudfront.DistributionRestrictionsArgs(
            geo_restriction=aws.cloudfront.DistributionRestrictionsGeoRestrictionArgs(
                restriction_type="none"
            )
        ),
        viewer_certificate=viewer_cert,
        tags=cfg.default_tags(),
    )

    web_oac_policy = pulumi.Output.all(storage.web_bucket.arn, distribution.arn).apply(
        lambda args: json.dumps(
            {
                "Version": "2012-10-17",
                "Statement": [
                    {
                        "Effect": "Allow",
                        "Principal": {"Service": "cloudfront.amazonaws.com"},
                        "Action": "s3:GetObject",
                        "Resource": f"{args[0]}/*",
                        "Condition": {"StringEquals": {"AWS:SourceArn": args[1]}},
                    }
                ],
            }
        )
    )
    aws.s3.BucketPolicy(
        f"{cfg.environment}-web-oac-policy",
        bucket=storage.web_bucket.id,
        policy=web_oac_policy,
    )

    # Defense in depth: only public feed manifests/pages and thumbs are readable via OAC.
    content_oac_policy = pulumi.Output.all(storage.content_bucket.arn, distribution.arn).apply(
        lambda args: json.dumps(
            {
                "Version": "2012-10-17",
                "Statement": [
                    {
                        "Effect": "Allow",
                        "Principal": {"Service": "cloudfront.amazonaws.com"},
                        "Action": "s3:GetObject",
                        "Resource": [
                            f"{args[0]}/feed/manifest.json",
                            f"{args[0]}/feed/page-*.json",
                            f"{args[0]}/thumbs/*",
                        ],
                        "Condition": {"StringEquals": {"AWS:SourceArn": args[1]}},
                    }
                ],
            }
        )
    )
    aws.s3.BucketPolicy(
        f"{cfg.environment}-content-oac-policy",
        bucket=storage.content_bucket.id,
        policy=content_oac_policy,
    )

    if cfg.enable_custom_domain and route53_zone_id:
        for record_type in ("A", "AAAA"):
            aws.route53.Record(
                f"{cfg.environment}-portfolio-alias-{record_type.lower()}",
                zone_id=route53_zone_id,
                name=cfg.domain_name,
                type=record_type,
                aliases=[
                    aws.route53.RecordAliasArgs(
                        name=distribution.domain_name,
                        zone_id=distribution.hosted_zone_id,
                        evaluate_target_health=False,
                    )
                ],
            )
        site_url = pulumi.Output.from_input(f"https://{cfg.domain_name}")
    else:
        site_url = distribution.domain_name.apply(lambda d: f"https://{d}")

    aws.ssm.Parameter(
        f"{cfg.environment}-ssm-cdn-distribution-id",
        name=cfg.ssm_path("cdn", "distribution_id"),
        type="String",
        value=distribution.id,
        tags=cfg.default_tags(),
    )

    # Attached here rather than in api.py to avoid an api <-> cdn Pulumi dependency cycle.
    aws.iam.RolePolicy(
        cfg.resource_name("iam", "lambda-cdn-invalidation"),
        role=api.lambda_role.id,
        policy=distribution.arn.apply(
            lambda dist_arn: json.dumps(
                {
                    "Version": "2012-10-17",
                    "Statement": [
                        {
                            "Sid": "CloudFrontFeedInvalidation",
                            "Effect": "Allow",
                            "Action": ["cloudfront:CreateInvalidation"],
                            "Resource": dist_arn,
                        }
                    ],
                }
            )
        ),
    )

    return CdnResources(distribution=distribution, site_url=site_url)
