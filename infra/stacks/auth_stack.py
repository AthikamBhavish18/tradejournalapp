"""Cognito — PRD §8: "Minimum viable: Cognito user pool with exactly one
user, JWT verified in a FastAPI dependency... roughly half a day of work,
and it means adding a second user later is a config change."

`self_sign_up_enabled=False` on purpose — the one user is provisioned
manually (see infra/README.md), not through a public sign-up form that
doesn't need to exist for a single-user app.
"""

from aws_cdk import RemovalPolicy, Stack
from aws_cdk import aws_cognito as cognito
from constructs import Construct


class AuthStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.user_pool = cognito.UserPool(
            self, "UserPool",
            self_sign_up_enabled=False,
            sign_in_aliases=cognito.SignInAliases(email=True, username=False),
            account_recovery=cognito.AccountRecovery.EMAIL_ONLY,
            password_policy=cognito.PasswordPolicy(
                min_length=12, require_lowercase=True, require_uppercase=True, require_digits=True, require_symbols=True,
            ),
            removal_policy=RemovalPolicy.RETAIN,  # never let a stack teardown lock the one user out permanently
        )

        self.user_pool_client = self.user_pool.add_client(
            "WebClient",
            generate_secret=False,  # public client — the SPA can't keep a secret
            auth_flows=cognito.AuthFlow(user_password=True, user_srp=True),
            access_token_validity=None,  # Cognito default (1h) — access tokens are what app/core/auth.py verifies
        )
