"""CloudWatch alarms + billing alarm — PRD §8 [1.1].

"A Lambda that scales to zero between sessions is also a Lambda that can
fail silently for weeks with a single user who isn't watching logs
proactively." Alarms on error rate and throttling, emailed via SNS, plus
the billing alarm the PRD explicitly calls for before deploying anything
("set a billing alarm at $10 before deploying anything").
"""

from aws_cdk import CfnOutput, Duration, Stack
from aws_cdk import aws_budgets as budgets
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_cloudwatch_actions as cw_actions
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_sns as sns
from aws_cdk import aws_sns_subscriptions as subscriptions
from constructs import Construct


class MonitoringStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        function: lambda_.IFunction,
        alert_email: str,
        billing_alarm_threshold_usd: int = 10,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        topic = sns.Topic(self, "AlertsTopic", display_name="Trade journal alerts")
        topic.add_subscription(subscriptions.EmailSubscription(alert_email))

        error_alarm = cloudwatch.Alarm(
            self, "LambdaErrorAlarm",
            metric=function.metric_errors(period=Duration.minutes(5)),
            threshold=1,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
            alarm_description="The API Lambda raised an unhandled exception.",
        )
        error_alarm.add_alarm_action(cw_actions.SnsAction(topic))

        throttle_alarm = cloudwatch.Alarm(
            self, "LambdaThrottleAlarm",
            metric=function.metric_throttles(period=Duration.minutes(5)),
            threshold=1,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
            alarm_description="The API Lambda is being throttled — check concurrency limits.",
        )
        throttle_alarm.add_alarm_action(cw_actions.SnsAction(topic))

        # PRD §8: "Set a billing alarm at $10 before deploying anything."
        budgets.CfnBudget(
            self, "BillingBudget",
            budget=budgets.CfnBudget.BudgetDataProperty(
                budget_type="COST",
                time_unit="MONTHLY",
                budget_limit=budgets.CfnBudget.SpendProperty(amount=billing_alarm_threshold_usd, unit="USD"),
            ),
            notifications_with_subscribers=[
                budgets.CfnBudget.NotificationWithSubscribersProperty(
                    notification=budgets.CfnBudget.NotificationProperty(
                        notification_type="ACTUAL",
                        comparison_operator="GREATER_THAN",
                        threshold=100,
                        threshold_type="PERCENTAGE",
                    ),
                    subscribers=[
                        budgets.CfnBudget.SubscriberProperty(subscription_type="EMAIL", address=alert_email)
                    ],
                )
            ],
        )

        CfnOutput(self, "AlertsTopicArn", value=topic.topic_arn)
