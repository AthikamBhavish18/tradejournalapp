"""RDS Postgres + S3 screenshots bucket — PRD §8.

RDS: db.t4g.micro (free-tier eligible year one), single-AZ (cost), storage
encrypted, credentials auto-generated into Secrets Manager (never a
plaintext password in CDK code or Lambda env vars — the app fetches the
secret at runtime via its ARN, app/core/config.py). `deletion_protection`
is on, and RemovalPolicy.RETAIN backs that up at the CloudFormation level
too — "this database holds data you cannot reconstruct" (PRD §8). Backup
retention is 1 day, not the 7 the PRD would otherwise prefer: brand-new AWS
accounts are capped by AWS at a 1-day RDS backup retention until the
account "graduates" out of its free-tier restriction period (a real error
hit on first deploy, not a design choice) — bump this back to 7 once the
account ages past that restriction.

S3: blocks all public access (served via presigned URLs / CloudFront, PRD
§5.1, §8), lifecycle rule to Intelligent-Tiering after 90 days, and CORS
open to PUT from the frontend origin so the browser can upload directly
without the request ever touching the Lambda (PRD §8: "bypass Lambda
entirely, avoiding the 6MB payload limit").
"""

from aws_cdk import Duration, RemovalPolicy, Stack
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_rds as rds
from aws_cdk import aws_s3 as s3
from constructs import Construct


class DataStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        vpc: ec2.Vpc,
        frontend_origin: str,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        db_security_group = ec2.SecurityGroup(
            self, "DbSecurityGroup", vpc=vpc, description="Allow Postgres from the Lambda only", allow_all_outbound=False
        )
        self.db_security_group = db_security_group

        self.database = rds.DatabaseInstance(
            self, "Database",
            engine=rds.DatabaseInstanceEngine.postgres(version=rds.PostgresEngineVersion.VER_16),
            instance_type=ec2.InstanceType.of(ec2.InstanceClass.BURSTABLE4_GRAVITON, ec2.InstanceSize.MICRO),
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_ISOLATED),
            security_groups=[db_security_group],
            credentials=rds.Credentials.from_generated_secret("trade_journal_app"),
            database_name="trade_journal",
            allocated_storage=20,
            storage_encrypted=True,
            multi_az=False,
            deletion_protection=True,
            removal_policy=RemovalPolicy.RETAIN,
            backup_retention=Duration.days(1),
        )

        self.screenshots_bucket = s3.Bucket(
            self, "ScreenshotsBucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            removal_policy=RemovalPolicy.RETAIN,
            lifecycle_rules=[
                s3.LifecycleRule(
                    id="intelligent-tiering-after-90-days",
                    transitions=[
                        s3.Transition(storage_class=s3.StorageClass.INTELLIGENT_TIERING, transition_after=Duration.days(90))
                    ],
                )
            ],
            cors=[
                s3.CorsRule(
                    allowed_methods=[s3.HttpMethods.PUT, s3.HttpMethods.GET],
                    allowed_origins=[frontend_origin],
                    allowed_headers=["*"],
                    max_age=3000,
                )
            ],
        )
