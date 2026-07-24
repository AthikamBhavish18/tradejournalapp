"""Lambda (container image) + Function URL — PRD §8.

"Cold starts of 1-3s are irrelevant for a single user, and the function
scales to zero between sessions." Function URL auth is NONE — the actual
gate is the Cognito JWT check in app/core/auth.py (a FastAPI dependency),
not an infra-layer IAM signature; CloudFront in front is a CDN, not the
auth boundary.
"""

from pathlib import Path

from aws_cdk import Duration, Stack
from aws_cdk import aws_cognito as cognito
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_rds as rds
from aws_cdk import aws_s3 as s3
from constructs import Construct

BACKEND_DIR = Path(__file__).resolve().parents[2] / "backend"


class ComputeStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        vpc: ec2.Vpc,
        app_subnets: ec2.SubnetSelection,
        database: rds.DatabaseInstance,
        db_security_group: ec2.SecurityGroup,
        screenshots_bucket: s3.Bucket,
        user_pool: cognito.UserPool,
        user_pool_client: cognito.UserPoolClient,
        auth_enabled: bool,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        lambda_security_group = ec2.SecurityGroup(self, "LambdaSecurityGroup", vpc=vpc, allow_all_outbound=True)

        # A plain CfnSecurityGroupIngress, not db_security_group.add_ingress_rule(...)
        # — the latter would mutate a construct owned by DataStack (created
        # earlier) with a rule that references this stack's security group,
        # producing a CloudFormation dependency cycle between the two
        # stacks. Defining the rule here, in whichever stack is created
        # last, referencing both group IDs as plain tokens, avoids it.
        ec2.CfnSecurityGroupIngress(
            self, "DbIngressFromLambda",
            ip_protocol="tcp",
            from_port=5432,
            to_port=5432,
            group_id=db_security_group.security_group_id,
            source_security_group_id=lambda_security_group.security_group_id,
            description="Postgres from the API Lambda only",
        )

        self.function = lambda_.DockerImageFunction(
            self, "ApiFunction",
            code=lambda_.DockerImageCode.from_image_asset(str(BACKEND_DIR)),
            memory_size=1024,  # pandas/numpy analytics need headroom beyond the 128MB default
            timeout=Duration.seconds(30),
            vpc=vpc,
            vpc_subnets=app_subnets,
            security_groups=[lambda_security_group],
            environment={
                "ENVIRONMENT": "production",
                # Resolved from the RDS-generated secret via a CloudFormation
                # dynamic reference at deploy time — never fetched by the
                # Lambda itself over the network, which this no-NAT VPC has
                # no route for. See app/core/db.py's resolve_database_url().
                "DB_USER": database.secret.secret_value_from_json("username").unsafe_unwrap(),
                "DB_PASSWORD": database.secret.secret_value_from_json("password").unsafe_unwrap(),
                "DB_HOST": database.instance_endpoint.hostname,
                "DB_PORT": str(database.instance_endpoint.port),
                "DB_NAME": "trade_journal",
                "S3_BUCKET_SCREENSHOTS": screenshots_bucket.bucket_name,
                "S3_ENDPOINT_URL": "",  # unset -> boto3 talks to real S3, not MinIO
                "AUTH_ENABLED": str(auth_enabled).lower(),
                "COGNITO_USER_POOL_ID": user_pool.user_pool_id,
                "COGNITO_APP_CLIENT_ID": user_pool_client.user_pool_client_id,
                "COGNITO_REGION": self.region,
            },
        )

        database.secret.grant_read(self.function)
        screenshots_bucket.grant_read_write(self.function)

        self.function_url = self.function.add_function_url(auth_type=lambda_.FunctionUrlAuthType.NONE)
