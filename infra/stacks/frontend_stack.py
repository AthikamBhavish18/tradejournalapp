"""S3 (React static build) + CloudFront — PRD §8.

    Route 53 → CloudFront ─┬→ S3 (React static build)
                             └→ Lambda Function URL (FastAPI via Mangum)

The static bucket is never public — CloudFront reaches it via Origin
Access Control, the modern replacement for the older OAI pattern. A custom
domain is optional (pass `domain_name` + `hosted_zone_id` via CDK context);
without one this deploys against CloudFront's own `*.cloudfront.net`
domain, since requiring the user to own a domain before the stack can even
synth would be a needless blocker.

Deploying the actual built frontend (`npm run build` + sync to the bucket)
is a post-`cdk deploy` step, not part of the CDK asset bundling — see
infra/README.md. That keeps `cdk synth` from depending on a frontend build
having already happened.
"""

from aws_cdk import CfnOutput, Stack
from aws_cdk import aws_certificatemanager as acm
from aws_cdk import aws_cloudfront as cloudfront
from aws_cdk import aws_cloudfront_origins as origins
from aws_cdk import aws_route53 as route53
from aws_cdk import aws_route53_targets as route53_targets
from aws_cdk import aws_s3 as s3
from constructs import Construct


class FrontendStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        function_url_domain: str,
        domain_name: str | None = None,
        hosted_zone_id: str | None = None,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.static_bucket = s3.Bucket(self, "StaticSiteBucket", block_public_access=s3.BlockPublicAccess.BLOCK_ALL)

        certificate = None
        domain_names = None
        if domain_name and hosted_zone_id:
            hosted_zone = route53.HostedZone.from_hosted_zone_attributes(
                self, "HostedZone", hosted_zone_id=hosted_zone_id, zone_name=domain_name
            )
            # CloudFront requires the cert to live in us-east-1 regardless
            # of the stack's own region. Rather than the deprecated
            # DnsValidatedCertificate cross-region helper, this relies on
            # FrontendStack itself deploying to us-east-1 — app.py's
            # default region — so a plain in-stack Certificate satisfies
            # that constraint directly. Deploying this stack to a different
            # region while also setting domain_name would put the cert in
            # the wrong region for CloudFront to use.
            certificate = acm.Certificate(
                self, "Certificate", domain_name=domain_name, validation=acm.CertificateValidation.from_dns(hosted_zone)
            )
            domain_names = [domain_name]

        api_origin = origins.HttpOrigin(function_url_domain, protocol_policy=cloudfront.OriginProtocolPolicy.HTTPS_ONLY)

        self.distribution = cloudfront.Distribution(
            self, "Distribution",
            default_behavior=cloudfront.BehaviorOptions(
                origin=origins.S3BucketOrigin.with_origin_access_control(self.static_bucket),
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                cache_policy=cloudfront.CachePolicy.CACHING_OPTIMIZED,
            ),
            additional_behaviors={
                "/api/*": cloudfront.BehaviorOptions(
                    origin=api_origin,
                    viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.HTTPS_ONLY,
                    cache_policy=cloudfront.CachePolicy.CACHING_DISABLED,
                    origin_request_policy=cloudfront.OriginRequestPolicy.ALL_VIEWER_EXCEPT_HOST_HEADER,
                    allowed_methods=cloudfront.AllowedMethods.ALLOW_ALL,
                )
            },
            default_root_object="index.html",
            # SPA client-side routing: a deep link like /trades/42 has no
            # matching S3 key, so CloudFront's 403 from the bucket gets
            # rewritten to index.html and React Router takes it from there.
            error_responses=[
                cloudfront.ErrorResponse(http_status=403, response_http_status=200, response_page_path="/index.html"),
                cloudfront.ErrorResponse(http_status=404, response_http_status=200, response_page_path="/index.html"),
            ],
            domain_names=domain_names,
            certificate=certificate,
        )

        if domain_name and hosted_zone_id:
            route53.ARecord(
                self, "AliasRecord",
                zone=hosted_zone,
                record_name=domain_name,
                target=route53.RecordTarget.from_alias(route53_targets.CloudFrontTarget(self.distribution)),
            )

        CfnOutput(self, "DistributionDomainName", value=self.distribution.distribution_domain_name)
        CfnOutput(self, "StaticBucketName", value=self.static_bucket.bucket_name)
