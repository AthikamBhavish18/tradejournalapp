#!/usr/bin/env python3
"""CDK app entry point — PRD §8, §9 Phase 7.

Stack order matters: Network -> Data -> Auth -> Compute -> Frontend ->
Monitoring, since each depends on outputs from the ones before it. This
file only wires stacks together; the actual resources live in
infra/stacks/*.py, each with a docstring explaining its PRD-driven design
choices.

Context parameters (pass via `-c name=value` or cdk.json):
  alert_email        required — CloudWatch alarms + billing budget notify here
  auth_enabled        "true" to require Cognito JWTs (see network_stack.py's
                       docstring for the NAT trade-off this implies)
  domain_name          optional — custom domain for the frontend
  hosted_zone_id        required if domain_name is set

This file builds the stacks; it does not deploy them. See infra/README.md.
"""

import aws_cdk as cdk

from stacks.auth_stack import AuthStack
from stacks.compute_stack import ComputeStack
from stacks.data_stack import DataStack
from stacks.frontend_stack import FrontendStack
from stacks.monitoring_stack import MonitoringStack
from stacks.network_stack import NetworkStack

app = cdk.App(outdir="cdk.out")

alert_email = app.node.try_get_context("alert_email")
if not alert_email:
    raise SystemExit("Pass -c alert_email=you@example.com — CloudWatch alarms and the billing budget need somewhere to send to.")

auth_enabled = str(app.node.try_get_context("auth_enabled") or "false").lower() == "true"
domain_name = app.node.try_get_context("domain_name")
hosted_zone_id = app.node.try_get_context("hosted_zone_id")
if domain_name and not hosted_zone_id:
    raise SystemExit("domain_name was set without hosted_zone_id — both or neither.")

env = cdk.Environment(account=app.node.try_get_context("account"), region=app.node.try_get_context("region") or "us-east-1")

network = NetworkStack(app, "TradeJournal-Network", enable_nat=auth_enabled, env=env)

# No predictable frontend domain exists yet at this point in the stack
# order (see frontend_stack.py's docstring) — scope S3 CORS to the custom
# domain if one was given, otherwise leave it open; tighten this by hand
# once a domain is attached if that matters to you.
frontend_origin = f"https://{domain_name}" if domain_name else "*"

data = DataStack(app, "TradeJournal-Data", vpc=network.vpc, frontend_origin=frontend_origin, env=env)

auth = AuthStack(app, "TradeJournal-Auth", env=env)

compute = ComputeStack(
    app, "TradeJournal-Compute",
    vpc=network.vpc,
    app_subnets=network.app_subnets,
    database=data.database,
    db_security_group=data.db_security_group,
    screenshots_bucket=data.screenshots_bucket,
    user_pool=auth.user_pool,
    user_pool_client=auth.user_pool_client,
    auth_enabled=auth_enabled,
    env=env,
)

frontend = FrontendStack(
    app, "TradeJournal-Frontend",
    function_url_domain=cdk.Fn.select(2, cdk.Fn.split("/", compute.function_url.url)),
    domain_name=domain_name,
    hosted_zone_id=hosted_zone_id,
    env=env,
)

MonitoringStack(app, "TradeJournal-Monitoring", function=compute.function, alert_email=alert_email, env=env)

app.synth()
