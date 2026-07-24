"""VPC — PRD §8: "optimise for cost and simplicity rather than scale."

No NAT Gateway by default (~$32-35/month each — a big fraction of the
whole app's budget for a single user). RDS and the Lambda both sit in
PRIVATE_ISOLATED subnets with no internet route at all; a Gateway VPC
endpoint gives Lambda free, no-NAT access to S3.

Trade-off, and it's a real one: with no NAT, Lambda cannot reach the public
internet, which means Cognito JWT verification (app/core/auth.py fetching
the JWKS over HTTPS) will fail once `auth_enabled=True`. Flip `enable_nat`
to True before turning auth on — it costs one NAT Gateway (~$32/month
shared across both AZs, not one each) rather than a Cognito VPC interface
endpoint (~$7-15/month per AZ), since NAT is more general-purpose if this
app ever calls another external API later.
"""

from aws_cdk import Stack
from aws_cdk import aws_ec2 as ec2
from constructs import Construct


class NetworkStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, *, enable_nat: bool = False, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        subnet_configuration = [
            ec2.SubnetConfiguration(name="public", subnet_type=ec2.SubnetType.PUBLIC, cidr_mask=24),
            ec2.SubnetConfiguration(
                name="app",
                subnet_type=(ec2.SubnetType.PRIVATE_WITH_EGRESS if enable_nat else ec2.SubnetType.PRIVATE_ISOLATED),
                cidr_mask=24,
            ),
        ]

        self.vpc = ec2.Vpc(
            self, "Vpc",
            max_azs=2,
            nat_gateways=1 if enable_nat else 0,
            subnet_configuration=subnet_configuration,
        )

        # Free — lets Lambda reach S3 (screenshot bucket) without a NAT Gateway.
        self.vpc.add_gateway_endpoint("S3Endpoint", service=ec2.GatewayVpcEndpointAwsService.S3)

        self.app_subnets = ec2.SubnetSelection(
            subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS if enable_nat else ec2.SubnetType.PRIVATE_ISOLATED
        )
