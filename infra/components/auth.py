"""Pulumi component for single-owner Amazon Cognito User Pool (PKCE Hosted UI)."""

from dataclasses import dataclass

import pulumi
import pulumi_aws as aws

from config import AppInfraConfig


@dataclass
class AuthResources:
    """Provisioned Cognito User Pool, Hosted UI domain, and PKCE client."""

    user_pool: aws.cognito.UserPool
    user_pool_client: aws.cognito.UserPoolClient
    user_pool_domain: aws.cognito.UserPoolDomain
    cognito_domain: pulumi.Output[str]
    issuer_endpoint: pulumi.Output[str]


def create_auth_resources(cfg: AppInfraConfig) -> AuthResources:
    """Provision single-owner Cognito User Pool (zero self-signup) and PKCE web client."""
    user_pool = aws.cognito.UserPool(
        cfg.resource_name("auth", "users"),
        name=cfg.resource_name("auth", "users"),
        username_attributes=["email"],
        auto_verified_attributes=["email"],
        admin_create_user_config=aws.cognito.UserPoolAdminCreateUserConfigArgs(
            allow_admin_create_user_only=True
        ),
        password_policy=aws.cognito.UserPoolPasswordPolicyArgs(
            minimum_length=12,
            require_lowercase=True,
            require_uppercase=True,
            require_numbers=True,
            require_symbols=False,
        ),
        deletion_protection="ACTIVE" if cfg.protect_stateful_resources else "INACTIVE",
        tags=cfg.default_tags(),
        opts=pulumi.ResourceOptions(
            protect=cfg.protect_stateful_resources,
            retain_on_delete=cfg.protect_stateful_resources,
        ),
    )

    user_pool_domain = aws.cognito.UserPoolDomain(
        cfg.resource_name("auth", "domain"),
        domain=cfg.resolved_cognito_domain_prefix(),
        user_pool_id=user_pool.id,
    )
    cognito_domain = user_pool_domain.domain.apply(
        lambda domain_prefix: f"{domain_prefix}.auth.{cfg.aws_region}.amazoncognito.com"
    )

    callback_urls: list[str] = []
    logout_urls: list[str] = []
    if cfg.environment != "prod":
        callback_urls.append("http://localhost:5173/callback")
        logout_urls.append("http://localhost:5173")
    if cfg.enable_custom_domain:
        callback_urls.append(f"https://{cfg.domain_name}/callback")
        logout_urls.append(f"https://{cfg.domain_name}")

    client = aws.cognito.UserPoolClient(
        cfg.resource_name("auth", "web-client"),
        name=cfg.resource_name("auth", "web-client"),
        user_pool_id=user_pool.id,
        generate_secret=False,
        allowed_oauth_flows_user_pool_client=True,
        allowed_oauth_flows=["code"],
        allowed_oauth_scopes=["email", "openid", "profile"],
        supported_identity_providers=["COGNITO"],
        callback_urls=callback_urls,
        logout_urls=logout_urls,
        explicit_auth_flows=[
            "ALLOW_USER_SRP_AUTH",
            "ALLOW_REFRESH_TOKEN_AUTH",
        ],
        prevent_user_existence_errors="ENABLED",
    )

    issuer = user_pool.id.apply(
        lambda pool_id: f"https://cognito-idp.{cfg.aws_region}.amazonaws.com/{pool_id}"
    )

    aws.ssm.Parameter(
        f"{cfg.environment}-ssm-cognito-pool",
        name=cfg.ssm_path("auth", "user_pool_id"),
        type="String",
        value=user_pool.id,
        tags=cfg.default_tags(),
    )
    aws.ssm.Parameter(
        f"{cfg.environment}-ssm-cognito-client",
        name=cfg.ssm_path("auth", "user_pool_client_id"),
        type="String",
        value=client.id,
        tags=cfg.default_tags(),
    )
    aws.ssm.Parameter(
        f"{cfg.environment}-ssm-cognito-domain",
        name=cfg.ssm_path("auth", "cognito_domain"),
        type="String",
        value=cognito_domain,
        tags=cfg.default_tags(),
    )

    return AuthResources(
        user_pool=user_pool,
        user_pool_client=client,
        user_pool_domain=user_pool_domain,
        cognito_domain=cognito_domain,
        issuer_endpoint=issuer,
    )
