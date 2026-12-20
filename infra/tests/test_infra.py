"""Pulumi mock unit tests verifying Portfolio infrastructure invariants and naming."""

from __future__ import annotations

import json
from typing import Any

import pulumi

from components.api import create_api_resources
from components.auth import create_auth_resources
from components.cdn import (
    CACHE_POLICY_CACHING_DISABLED,
    CACHE_POLICY_CACHING_OPTIMIZED,
    ORIGIN_REQUEST_POLICY_ALL_VIEWER_EXCEPT_HOST,
    RESPONSE_HEADERS_POLICY_SECURITY_HEADERS,
    create_cdn_resources,
)
from components.email import create_email_resources
from components.storage import create_storage_resources
from config import AppInfraConfig


class _PortfolioMocks(pulumi.runtime.Mocks):
    def __init__(self) -> None:
        self.resources: list[tuple[str, str, dict[str, Any]]] = []

    def new_resource(
        self, args: pulumi.runtime.MockResourceArgs
    ) -> tuple[str | None, dict[str, Any]]:
        outputs = dict(args.inputs)
        res_id = f"{args.name}-id"

        if args.typ == "aws:s3/bucket:Bucket":
            bucket_name = outputs.get("bucket", args.name)
            res_id = bucket_name
            outputs.setdefault("arn", f"arn:aws:s3:::{bucket_name}")
            outputs.setdefault(
                "bucketRegionalDomainName",
                f"{bucket_name}.s3.us-east-1.amazonaws.com",
            )
        elif args.typ == "aws:cognito/userPool:UserPool":
            res_id = "us-east-1_MockPool123"
            outputs.setdefault(
                "arn",
                "arn:aws:cognito-idp:us-east-1:123456789012:userpool/us-east-1_MockPool123",
            )
        elif args.typ == "aws:cognito/userPoolClient:UserPoolClient":
            res_id = "mock-client-id-123"
        elif args.typ == "aws:cognito/userPoolDomain:UserPoolDomain":
            res_id = outputs.get("domain", "stsefanovich-portfolio-prod")
        elif args.typ == "aws:ses/domainIdentity:DomainIdentity":
            domain = outputs.get("domain", "stsefanovich.com")
            res_id = domain
            outputs.setdefault(
                "arn",
                f"arn:aws:ses:us-east-1:123456789012:identity/{domain}",
            )
            outputs.setdefault("verificationToken", "mock-ses-verification-token==")
        elif args.typ == "aws:ses/domainDkim:DomainDkim":
            res_id = outputs.get("domain", "stsefanovich.com")
            outputs.setdefault("dkimTokens", ["dkimtok1", "dkimtok2", "dkimtok3"])
        elif args.typ == "aws:cloudwatch/logGroup:LogGroup":
            name = outputs.get("name", args.name)
            res_id = name
            outputs.setdefault(
                "arn",
                f"arn:aws:logs:us-east-1:123456789012:log-group:{name}",
            )
        elif args.typ == "aws:iam/role:Role":
            name = outputs.get("name", args.name)
            res_id = name
            outputs.setdefault("arn", f"arn:aws:iam::123456789012:role/{name}")
        elif args.typ == "aws:lambda/function:Function":
            name = outputs.get("name", args.name)
            res_id = name
            outputs.setdefault(
                "arn",
                f"arn:aws:lambda:us-east-1:123456789012:function:{name}",
            )
            outputs.setdefault(
                "invokeArn",
                f"arn:aws:apigateway:us-east-1:lambda:path/2015-03-31/functions/"
                f"arn:aws:lambda:us-east-1:123456789012:function:{name}/invocations",
            )
        elif args.typ == "aws:apigatewayv2/api:Api":
            res_id = "mockapi123"
            outputs.setdefault(
                "apiEndpoint", "https://mockapi123.execute-api.us-east-1.amazonaws.com"
            )
            outputs.setdefault(
                "executionArn",
                "arn:aws:execute-api:us-east-1:123456789012:mockapi123",
            )
        elif args.typ == "aws:cloudfront/function:Function":
            name = outputs.get("name", args.name)
            res_id = name
            outputs.setdefault(
                "arn",
                f"arn:aws:cloudfront::123456789012:function/{name}",
            )
        elif args.typ == "aws:cloudfront/distribution:Distribution":
            res_id = "E123MOCKDIST"
            outputs.setdefault(
                "arn",
                "arn:aws:cloudfront::123456789012:distribution/E123MOCKDIST",
            )
            outputs.setdefault("domainName", "d111111abcdef8.cloudfront.net")
            outputs.setdefault("hostedZoneId", "Z2FDTNDATAQYW2")

        self.resources.append((args.typ, args.name, outputs))
        return res_id, outputs

    def call(self, args: pulumi.runtime.MockCallArgs) -> dict[str, Any]:
        if args.token == "aws:index/getCallerIdentity:getCallerIdentity":
            return {
                "accountId": "123456789012",
                "arn": "arn:aws:iam::123456789012:root",
                "id": "123456789012",
                "userId": "123456789012",
            }
        if args.token == "aws:ssm/getParameter:getParameter":
            name = str(args.args.get("name", ""))
            if name.endswith("/zone_id"):
                return {"name": name, "value": "Z00000000000000000000"}
            if name.endswith("/wildcard_cert_arn"):
                return {
                    "name": name,
                    "value": "arn:aws:acm:us-east-1:123456789012:certificate/mock-cert-id",
                }
            return {"name": name, "value": "mock-ssm-value"}
        return {}


def _build_config() -> AppInfraConfig:
    return AppInfraConfig(
        environment="prod",
        aws_region="us-east-1",
        aws_account_id="123456789012",
        enable_custom_domain=True,
        domain_name="pavel.stsefanovich.com",
        ses_domain_name="stsefanovich.com",
        ses_sender_email="noreply@stsefanovich.com",
        cognito_domain_prefix="stsefanovich-portfolio-prod",
        contact_recipient_email=pulumi.Output.secret("recipient@example.com"),
        owner_email=pulumi.Output.secret("owner@example.com"),
        pow_hmac_secret=pulumi.Output.secret("super-secret-hmac-key"),
        log_retention_days=7,
        api_throttle_rate_limit=2.0,
        api_throttle_burst_limit=5,
        protect_stateful_resources=True,
    )


def test_config_naming_helpers() -> None:
    cfg = AppInfraConfig(
        environment="prod",
        aws_region="us-east-1",
        aws_account_id="123456789012",
        cognito_domain_prefix="stsefanovich-portfolio-prod",
    )
    assert cfg.bucket_name("web-assets") == "123456789012-us-east-1-prod-portfolio-web-assets"
    assert cfg.bucket_name("content") == "123456789012-us-east-1-prod-portfolio-content"
    assert cfg.resource_name("api", "fastapi") == "prod-us-east-1-api-portfolio-fastapi"
    assert cfg.ssm_path("cdn", "distribution_id") == "/prod/us-east-1/portfolio/cdn/distribution_id"
    assert cfg.resolved_cognito_domain_prefix() == "stsefanovich-portfolio-prod"


def test_full_portfolio_infra_stack_invariants() -> None:
    mocks = _PortfolioMocks()

    @pulumi.runtime.test
    def _build_stack() -> pulumi.Output[Any]:
        pulumi.runtime.set_mocks(mocks, preview=False)
        cfg = _build_config()
        storage = create_storage_resources(cfg)
        auth = create_auth_resources(cfg)
        email = create_email_resources(cfg)
        api = create_api_resources(
            cfg,
            storage=storage,
            auth=auth,
            email=email,
            lambda_code=pulumi.StringAsset("stub"),
        )
        cdn = create_cdn_resources(cfg, storage=storage, api=api)
        return pulumi.Output.all(
            storage.web_bucket.bucket,
            storage.content_bucket.bucket,
            auth.cognito_domain,
            api.api_endpoint,
            cdn.site_url,
            cdn.distribution.id,
        )

    _build_stack()

    by_type: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    for typ, name, outputs in mocks.resources:
        by_type.setdefault(typ, []).append((name, outputs))

    # 1. Private S3 buckets + PublicAccessBlock + Content OAC defense-in-depth policy
    pabs = by_type["aws:s3/bucketPublicAccessBlock:BucketPublicAccessBlock"]
    assert len(pabs) == 2
    for _, out in pabs:
        assert out["blockPublicAcls"] is True
        assert out["blockPublicPolicy"] is True
        assert out["ignorePublicAcls"] is True
        assert out["restrictPublicBuckets"] is True

    bucket_policies = dict(by_type["aws:s3/bucketPolicy:BucketPolicy"])
    content_policy = json.loads(bucket_policies["prod-content-oac-policy"]["policy"])
    content_resources = content_policy["Statement"][0]["Resource"]
    assert any(r.endswith("/feed/manifest.json") for r in content_resources)
    assert any(r.endswith("/feed/page-*.json") for r in content_resources)
    assert any(r.endswith("/thumbs/*") for r in content_resources)
    assert not any("items.json" in r for r in content_resources)

    # 2. Cognito single-owner pool + PKCE web client
    user_pool_name, user_pool_out = by_type["aws:cognito/userPool:UserPool"][0]
    assert user_pool_name == "prod-us-east-1-auth-portfolio-users"
    assert user_pool_out["adminCreateUserConfig"]["allowAdminCreateUserOnly"] is True
    assert user_pool_out["deletionProtection"] == "ACTIVE"

    _, client_out = by_type["aws:cognito/userPoolClient:UserPoolClient"][0]
    assert client_out["generateSecret"] is False
    assert client_out["allowedOauthFlows"] == ["code"]
    assert client_out["callbackUrls"] == ["https://pavel.stsefanovich.com/callback"]
    assert client_out["logoutUrls"] == ["https://pavel.stsefanovich.com"]

    # 3. SES domain identity + 3 DKIM Route 53 records + 1 verification TXT record
    _, ses_out = by_type["aws:ses/domainIdentity:DomainIdentity"][0]
    assert ses_out["domain"] == "stsefanovich.com"
    r53_records = dict(by_type["aws:route53/record:Record"])
    assert r53_records["prod-ses-verification"]["type"] == "TXT"
    assert r53_records["prod-ses-verification"]["name"] == "_amazonses.stsefanovich.com"
    for idx in range(1, 4):
        dkim_rec = r53_records[f"prod-ses-dkim-{idx}"]
        assert dkim_rec["type"] == "CNAME"
        assert dkim_rec["name"] == f"dkimtok{idx}._domainkey.stsefanovich.com"

    # 4. Lambda ARM64, no VPC, runtime env vars, and least-privilege IAM policies
    lambda_name, lambda_out = by_type["aws:lambda/function:Function"][0]
    assert lambda_name == "prod-us-east-1-api-portfolio-fastapi"
    assert lambda_out["runtime"] == "python3.13"
    assert lambda_out["architectures"] == ["arm64"]
    assert "vpcConfig" not in lambda_out
    env_block = lambda_out["environment"]
    assert "4dabf18193072939515e22adb298388d" in env_block  # Secret-wrapped due to KMS secrets
    env_vars = env_block["value"]["variables"]
    assert env_vars["PORTFOLIO_ENV"] == "prod"
    assert env_vars["PORTFOLIO_MAILER_BACKEND"] == "ses"
    assert env_vars["PORTFOLIO_NOTES__STORAGE_BACKEND"] == "s3"
    assert env_vars["PORTFOLIO_AUTH__ALLOW_DEV_AUTH_BYPASS"] == "false"
    assert (
        env_vars["PORTFOLIO_AWS__CLOUDFRONT_DISTRIBUTION_ID_SSM_PARAM"]
        == "/prod/us-east-1/portfolio/cdn/distribution_id"
    )
    assert "PORTFOLIO_AWS__CLOUDFRONT_DISTRIBUTION_ID" not in env_vars

    role_policies = dict(by_type["aws:iam/rolePolicy:RolePolicy"])
    lambda_policy = json.loads(
        role_policies["prod-us-east-1-iam-portfolio-lambda-policy"]["policy"]
    )
    ses_stmt = next(s for s in lambda_policy["Statement"] if s["Sid"] == "SesSendContactEmail")
    assert ses_stmt["Condition"]["StringEquals"]["ses:FromAddress"] == "noreply@stsefanovich.com"

    cdn_invalidation_policy = json.loads(
        role_policies["prod-us-east-1-iam-portfolio-lambda-cdn-invalidation"]["policy"]
    )
    assert cdn_invalidation_policy["Statement"][0]["Action"] == ["cloudfront:CreateInvalidation"]
    assert (
        cdn_invalidation_policy["Statement"][0]["Resource"]
        == "arn:aws:cloudfront::123456789012:distribution/E123MOCKDIST"
    )

    # 5. API Gateway throttling + 7-day CloudWatch Log Groups everywhere
    _, stage_out = by_type["aws:apigatewayv2/stage:Stage"][0]
    assert stage_out["defaultRouteSettings"]["throttlingRateLimit"] == 2.0
    assert stage_out["defaultRouteSettings"]["throttlingBurstLimit"] == 5

    log_groups = by_type["aws:cloudwatch/logGroup:LogGroup"]
    assert len(log_groups) == 4
    for _, lg_out in log_groups:
        assert lg_out["retentionInDays"] == 7

    # 6. CloudFront behaviors, security headers, IPv6, and Route 53 A/AAAA aliases
    _, dist_out = by_type["aws:cloudfront/distribution:Distribution"][0]
    assert dist_out["isIpv6Enabled"] is True
    assert dist_out["aliases"] == ["pavel.stsefanovich.com"]
    default_cb = dist_out["defaultCacheBehavior"]
    assert default_cb["cachePolicyId"] == CACHE_POLICY_CACHING_OPTIMIZED
    assert default_cb["responseHeadersPolicyId"] == RESPONSE_HEADERS_POLICY_SECURITY_HEADERS

    ordered = {cb["pathPattern"]: cb for cb in dist_out["orderedCacheBehaviors"]}
    assert ordered["/api/*"]["cachePolicyId"] == CACHE_POLICY_CACHING_DISABLED
    assert (
        ordered["/api/*"]["originRequestPolicyId"]
        == ORIGIN_REQUEST_POLICY_ALL_VIEWER_EXCEPT_HOST
    )
    assert ordered["/feed/*"]["cachePolicyId"] == CACHE_POLICY_CACHING_OPTIMIZED
    assert ordered["/thumbs/*"]["cachePolicyId"] == CACHE_POLICY_CACHING_OPTIMIZED

    assert r53_records["prod-portfolio-alias-a"]["type"] == "A"
    assert r53_records["prod-portfolio-alias-aaaa"]["type"] == "AAAA"

    # 7. SSM distribution_id parameter exists
    ssm_params = {
        out["name"]: (out["value"]["value"] if isinstance(out["value"], dict) else out["value"])
        for _, out in by_type["aws:ssm/parameter:Parameter"]
    }
    assert ssm_params["/prod/us-east-1/portfolio/cdn/distribution_id"] == "E123MOCKDIST"
