"""Thin Pulumi entrypoint wiring Portfolio storage, auth, SES email, API, and CloudFront."""

import pulumi

from components.api import create_api_resources
from components.auth import create_auth_resources
from components.cdn import create_cdn_resources
from components.email import create_email_resources
from components.storage import create_storage_resources
from config import load_infra_config

cfg = load_infra_config()

storage = create_storage_resources(cfg)
auth = create_auth_resources(cfg)
email = create_email_resources(cfg)
api = create_api_resources(cfg, storage=storage, auth=auth, email=email)
cdn = create_cdn_resources(cfg, storage=storage, api=api)

pulumi.export("site_url", cdn.site_url)
pulumi.export("cloudfront_distribution_id", cdn.distribution.id)
pulumi.export("web_bucket_name", storage.web_bucket.bucket)
pulumi.export("content_bucket_name", storage.content_bucket.bucket)
pulumi.export("cognito_user_pool_id", auth.user_pool.id)
pulumi.export("cognito_user_pool_client_id", auth.user_pool_client.id)
pulumi.export("cognito_domain", auth.cognito_domain)
pulumi.export("api_endpoint", api.api_endpoint)
pulumi.export("ses_domain_identity_arn", email.domain_identity.arn)
