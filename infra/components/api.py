"""Pulumi component for FastAPI ARM64 Lambda (no VPC/NAT) and throttled HTTP API Gateway v2."""

import json
from dataclasses import dataclass
from pathlib import Path

import pulumi
import pulumi_aws as aws

from components.auth import AuthResources
from components.email import EmailResources
from components.storage import StorageResources
from config import AppInfraConfig


@dataclass
class ApiResources:
    """Provisioned Lambda function, execution role, and HTTP API Gateway v2."""

    lambda_fn: aws.lambda_.Function
    lambda_role: aws.iam.Role
    http_api: aws.apigatewayv2.Api
    api_endpoint: pulumi.Output[str]


def create_api_resources(
    cfg: AppInfraConfig,
    storage: StorageResources,
    auth: AuthResources,
    email: EmailResources,
    lambda_code: pulumi.Archive | None = None,
) -> ApiResources:
    """Provision least-privilege IAM, ARM64 FastAPI Lambda, and throttled HTTP API Gateway."""
    del email  # SES domain identity is bound via sender email + IAM FromAddress condition.

    resolved_code: pulumi.Archive
    if lambda_code is not None:
        resolved_code = lambda_code
    else:
        backend_dir = (Path(__file__).resolve().parents[2] / "backend").resolve()
        lambda_build_dir = backend_dir / ".lambda-build"
        if not lambda_build_dir.is_dir():
            raise FileNotFoundError(
                "Lambda build directory 'backend/.lambda-build' not found. "
                "Run 'make build-lambda' first."
            )
        resolved_code = pulumi.FileArchive(str(lambda_build_dir))

    lambda_name = cfg.resource_name("api", "fastapi")
    lambda_arn_pattern = (
        f"arn:aws:lambda:{cfg.aws_region}:{cfg.aws_account_id}:function:{lambda_name}"
    )
    cdn_dist_ssm_param = cfg.ssm_path("cdn", "distribution_id")
    cdn_dist_ssm_arn = (
        f"arn:aws:ssm:{cfg.aws_region}:{cfg.aws_account_id}:parameter{cdn_dist_ssm_param}"
    )
    ses_identity_arn_pattern = f"arn:aws:ses:{cfg.aws_region}:{cfg.aws_account_id}:identity/*"

    lambda_log_group = aws.cloudwatch.LogGroup(
        cfg.resource_name("logs", "lambda-api"),
        name=f"/aws/lambda/{lambda_name}",
        retention_in_days=cfg.log_retention_days,
        tags=cfg.default_tags(),
    )

    role = aws.iam.Role(
        cfg.resource_name("iam", "lambda-exec"),
        name=cfg.resource_name("iam", "lambda-exec"),
        assume_role_policy=json.dumps(
            {
                "Version": "2012-10-17",
                "Statement": [
                    {
                        "Effect": "Allow",
                        "Principal": {"Service": "lambda.amazonaws.com"},
                        "Action": "sts:AssumeRole",
                        "Condition": {
                            "StringEquals": {"aws:SourceAccount": cfg.aws_account_id},
                            "ArnLike": {"aws:SourceArn": lambda_arn_pattern},
                        },
                    }
                ],
            }
        ),
        tags=cfg.default_tags(),
    )

    policy_doc = pulumi.Output.all(storage.content_bucket.arn, lambda_log_group.arn).apply(
        lambda args: json.dumps(
            {
                "Version": "2012-10-17",
                "Statement": [
                    {
                        "Sid": "CloudWatchLogsWrite",
                        "Effect": "Allow",
                        "Action": ["logs:CreateLogStream", "logs:PutLogEvents"],
                        "Resource": [
                            args[1].removesuffix(":*"),
                            f"{args[1].removesuffix(':*')}:*",
                        ],
                    },
                    {
                        "Sid": "S3ContentList",
                        "Effect": "Allow",
                        "Action": ["s3:ListBucket"],
                        "Resource": args[0],
                    },
                    {
                        "Sid": "S3ContentObjects",
                        "Effect": "Allow",
                        "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
                        "Resource": [f"{args[0]}/feed/*", f"{args[0]}/thumbs/*"],
                    },
                    {
                        "Sid": "SesSendContactEmail",
                        "Effect": "Allow",
                        "Action": ["ses:SendEmail"],
                        "Resource": ses_identity_arn_pattern,
                        "Condition": {
                            "StringEquals": {"ses:FromAddress": cfg.ses_sender_email},
                        },
                    },
                    {
                        "Sid": "SsmReadDistributionId",
                        "Effect": "Allow",
                        "Action": ["ssm:GetParameter"],
                        "Resource": cdn_dist_ssm_arn,
                    },
                ],
            }
        )
    )

    role_policy = aws.iam.RolePolicy(
        cfg.resource_name("iam", "lambda-policy"),
        role=role.id,
        policy=policy_doc,
    )

    lambda_env: dict[str, pulumi.Input[str]] = {
        "PORTFOLIO_ENV": cfg.environment,
        "PORTFOLIO_MAILER_BACKEND": "ses",
        "PORTFOLIO_NOTES__STORAGE_BACKEND": "s3",
        "PORTFOLIO_AUTH__ALLOW_DEV_AUTH_BYPASS": "false",
        "PORTFOLIO_CONTACT__SENDER_EMAIL": cfg.ses_sender_email,
        "PORTFOLIO_AWS__REGION": cfg.aws_region,
        "PORTFOLIO_AWS__CONTENT_BUCKET_NAME": storage.content_bucket.bucket,
        "PORTFOLIO_AWS__CLOUDFRONT_DISTRIBUTION_ID_SSM_PARAM": cdn_dist_ssm_param,
        "PORTFOLIO_AWS__COGNITO_USER_POOL_ID": auth.user_pool.id,
        "PORTFOLIO_AWS__COGNITO_CLIENT_ID": auth.user_pool_client.id,
    }

    secret_mappings = [
        ("ownerEmail", cfg.owner_email, "PORTFOLIO_AUTH__OWNER_EMAIL"),
        (
            "contactRecipientEmail",
            cfg.contact_recipient_email,
            "PORTFOLIO_CONTACT__RECIPIENT_EMAIL",
        ),
        ("powHmacSecret", cfg.pow_hmac_secret, "PORTFOLIO_POW__HMAC_SECRET"),
    ]
    for secret_name, secret_val, env_key in secret_mappings:
        if secret_val is not None:
            lambda_env[env_key] = secret_val
        elif cfg.environment == "prod":
            pulumi.log.warn(
                f"Pulumi KMS secret '{secret_name}' is not set; '{env_key}' will be empty."
            )

    lambda_fn = aws.lambda_.Function(
        lambda_name,
        name=lambda_name,
        role=role.arn,
        runtime="python3.13",
        architectures=["arm64"],
        handler="portfolio_api.api.main.handler",
        code=resolved_code,
        memory_size=512,
        timeout=15,
        logging_config=aws.lambda_.FunctionLoggingConfigArgs(
            log_format="JSON",
            log_group=lambda_log_group.name,
            application_log_level="INFO",
            system_log_level="WARN",
        ),
        environment=aws.lambda_.FunctionEnvironmentArgs(variables=lambda_env),
        tags=cfg.default_tags(),
        opts=pulumi.ResourceOptions(depends_on=[lambda_log_group, role_policy]),
    )

    api_name = cfg.resource_name("api", "gateway")
    http_api = aws.apigatewayv2.Api(
        api_name,
        name=api_name,
        protocol_type="HTTP",
        tags=cfg.default_tags(),
    )

    apigw_log_group = aws.cloudwatch.LogGroup(
        cfg.resource_name("logs", "apigw-access"),
        name=f"/aws/apigateway/{api_name}",
        retention_in_days=cfg.log_retention_days,
        tags=cfg.default_tags(),
    )

    integration = aws.apigatewayv2.Integration(
        f"{cfg.environment}-lambda-integration",
        api_id=http_api.id,
        integration_type="AWS_PROXY",
        integration_uri=lambda_fn.invoke_arn,
        payload_format_version="2.0",
    )

    aws.apigatewayv2.Route(
        f"{cfg.environment}-public-health-route",
        api_id=http_api.id,
        route_key="GET /api/health",
        target=integration.id.apply(lambda iid: f"integrations/{iid}"),
    )

    aws.apigatewayv2.Route(
        f"{cfg.environment}-default-proxy-route",
        api_id=http_api.id,
        route_key="ANY /api/{proxy+}",
        target=integration.id.apply(lambda iid: f"integrations/{iid}"),
    )

    aws.apigatewayv2.Stage(
        f"{cfg.environment}-default-stage",
        api_id=http_api.id,
        name="$default",
        auto_deploy=True,
        default_route_settings=aws.apigatewayv2.StageDefaultRouteSettingsArgs(
            throttling_rate_limit=cfg.api_throttle_rate_limit,
            throttling_burst_limit=cfg.api_throttle_burst_limit,
        ),
        access_log_settings=aws.apigatewayv2.StageAccessLogSettingsArgs(
            destination_arn=apigw_log_group.arn,
            format=json.dumps(
                {
                    "requestId": "$context.requestId",
                    "requestTime": "$context.requestTime",
                    "httpMethod": "$context.httpMethod",
                    "routeKey": "$context.routeKey",
                    "path": "$context.path",
                    "status": "$context.status",
                    "responseLength": "$context.responseLength",
                    "integrationLatency": "$context.integrationLatency",
                    "integrationErrorMessage": "$context.integrationErrorMessage",
                    "ip": "$context.identity.sourceIp",
                }
            ),
        ),
        tags=cfg.default_tags(),
        opts=pulumi.ResourceOptions(depends_on=[apigw_log_group]),
    )

    aws.lambda_.Permission(
        f"{cfg.environment}-apigw-invoke",
        action="lambda:InvokeFunction",
        function=lambda_fn.name,
        principal="apigateway.amazonaws.com",
        source_arn=http_api.execution_arn.apply(lambda arn: f"{arn}/*/*"),
    )

    return ApiResources(
        lambda_fn=lambda_fn,
        lambda_role=role,
        http_api=http_api,
        api_endpoint=http_api.api_endpoint,
    )
