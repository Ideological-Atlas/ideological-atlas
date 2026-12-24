from typing import cast

from aws_cdk import (
    CfnOutput,
    CfnResource,
    Duration,
    RemovalPolicy,
    Stack,
)
from aws_cdk import (
    aws_apigatewayv2 as apigwv2,
)
from aws_cdk import (
    aws_apigatewayv2_integrations as apigwv2_integrations,
)
from aws_cdk import (
    aws_certificatemanager as acm,
)
from aws_cdk import (
    aws_cloudfront as cloudfront,
)
from aws_cdk import (
    aws_cloudfront_origins as origins,
)
from aws_cdk import (
    aws_dynamodb as dynamodb,
)
from aws_cdk import (
    aws_iam as iam,
)
from aws_cdk import (
    aws_lambda as lambda_,
)
from aws_cdk import (
    aws_logs as logs,
)
from aws_cdk import (
    aws_s3 as s3,
)
from aws_cdk import (
    aws_scheduler as scheduler,
)
from aws_cdk import (
    aws_scheduler_targets as scheduler_targets,
)
from aws_cdk import (
    aws_ses as ses,
)
from aws_cdk import (
    aws_sns as sns,
)
from aws_cdk import (
    aws_sns_subscriptions as sns_subscriptions,
)
from aws_cdk import (
    aws_ssm as ssm,
)
from constructs import Construct

from components import budget
from components.nextjs_site import ASSETS_PREFIX, NextJsSite
from config import StackConfig

API_MEMORY = 2048
WORKER_MEMORY = 1024
# Logical name that CDK gives to its log retention function.
LOG_RETENTION_PROVIDER = "LogRetentionaae0aa3c5b4d4f87b02d85b201efdd8a"


class AppStack(Stack):
    def __init__(
        self, scope: Construct, construct_id: str, *, config: StackConfig, **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.config = config
        parameter_prefix = f"/{config.stack_name}/prod"

        frontend_certificate_arn = ssm.StringParameter.value_for_string_parameter(
            self, f"{parameter_prefix}/cert-frontend-arn"
        )
        media_certificate_arn = ssm.StringParameter.value_for_string_parameter(
            self, f"{parameter_prefix}/cert-media-arn"
        )
        api_certificate_arn = ssm.StringParameter.value_for_string_parameter(
            self, f"{parameter_prefix}/cert-api-arn"
        )

        table = self._create_table()
        media_bucket, media_distribution = self._create_media(media_certificate_arn)

        catalogue_bucket = self._create_catalogue_bucket()

        api_function, worker_function = self._create_functions(
            table, media_bucket, catalogue_bucket, parameter_prefix
        )

        api_id = self._create_api(api_function, api_certificate_arn)
        self._create_schedules(worker_function)
        self._create_email(worker_function)

        frontend = NextJsSite(
            self,
            "Frontend",
            open_next_path=config.frontend_open_next_path,
            certificate_arn=frontend_certificate_arn,
            canonical_host=config.frontend_host,
            alternate_hosts=[config.www_host],
            environment={
                "NEXT_PUBLIC_API_BASE_URL": f"https://{config.api_host}",
                "NEXT_PUBLIC_API_VERSION": config.api_version,
                "NEXT_PUBLIC_GOOGLE_CLIENT_ID": config.google_client_id,
                "NEXT_PUBLIC_MEDIA_BASE_URL": f"https://{config.media_host}",
                "NEXT_PUBLIC_HERO_IMAGE_URL": config.hero_image_url,
                "NEXT_PUBLIC_GITHUB_URL": config.github_url,
            },
        )
        frontend.server_function.node.add_dependency(api_function)

        budget.BudgetGuard(
            self,
            "BudgetGuard",
            stack_name=config.stack_name,
            monthly_budget=config.monthly_budget,
            alert_email=config.budget_alert_email,
            functions=[
                budget.GuardedFunction(api_function, API_MEMORY, budget.API_CONCURRENCY),
                budget.GuardedFunction(worker_function, WORKER_MEMORY, budget.WORKER_CONCURRENCY),
                *frontend.guarded_functions,
            ],
            apis=[
                budget.GuardedApi(api_id, budget.API_RATE, budget.API_BURST),
                budget.GuardedApi(
                    frontend.server_api.api_id,
                    budget.SERVER_RATE,
                    budget.SERVER_BURST,
                    renders=True,
                ),
            ],
            tables=[
                budget.GuardedTable(table.table_name, "GSI1"),
                budget.GuardedTable(frontend.tag_cache_table.table_name, "revalidate"),
            ],
            distributions=[frontend.distribution, media_distribution],
            viewer_function=frontend.viewer_request,
            status_bucket=frontend.assets_bucket,
            status_key=f"{ASSETS_PREFIX}/budget/status.json",
        )

        CfnOutput(
            self,
            "FrontendDistributionDomain",
            value=frontend.distribution.distribution_domain_name,
            description="CloudFront domain of the frontend",
        )
        CfnOutput(
            self,
            "FrontendDistributionId",
            value=frontend.distribution.distribution_id,
            description="CloudFront distribution id of the frontend",
        )
        CfnOutput(self, "TableName", value=table.table_name)
        CfnOutput(self, "MediaBucketName", value=media_bucket.bucket_name)
        CfnOutput(self, "CatalogueBucketName", value=catalogue_bucket.bucket_name)
        CfnOutput(
            self,
            "MediaDomain",
            value=media_distribution.distribution_domain_name,
            description="CloudFront domain of the media bucket",
        )
        self._limit_log_retention_logs()

    def _limit_log_retention_logs(self) -> None:
        """The function that sets the retention of every log group forgets its own."""
        provider = self.node.try_find_child(LOG_RETENTION_PROVIDER)
        if provider is None:
            raise ValueError("CDK has renamed the function that sets the log retention")
        logs.LogRetention(
            self,
            "LogRetentionOwnLogs",
            log_group_name=f"/aws/lambda/{cast(CfnResource, provider.node.default_child).ref}",
            retention=logs.RetentionDays.TWO_WEEKS,
        )

    def _create_catalogue_bucket(self) -> s3.Bucket:
        """Private copy of the whole catalogue, drafts included. No distribution reads it."""
        return s3.Bucket(
            self,
            "CatalogueBucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            removal_policy=RemovalPolicy.RETAIN,
        )

    def _create_table(self) -> dynamodb.Table:
        table = dynamodb.Table(
            self,
            "ContentTable",
            table_name="ideological_atlas",
            partition_key=dynamodb.Attribute(name="pk", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="sk", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            time_to_live_attribute="ttl",
            max_read_request_units=budget.TABLE_READS,
            max_write_request_units=budget.TABLE_WRITES,
            point_in_time_recovery_specification=dynamodb.PointInTimeRecoverySpecification(
                point_in_time_recovery_enabled=True
            ),
            removal_policy=RemovalPolicy.RETAIN,
            deletion_protection=True,
        )
        table.add_global_secondary_index(
            index_name="GSI1",
            partition_key=dynamodb.Attribute(name="gsi1pk", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="gsi1sk", type=dynamodb.AttributeType.STRING),
            projection_type=dynamodb.ProjectionType.ALL,
            max_read_request_units=budget.TABLE_READS,
            max_write_request_units=budget.TABLE_WRITES,
        )
        return table

    def _create_media(self, certificate_arn: str) -> tuple[s3.Bucket, cloudfront.Distribution]:
        bucket = s3.Bucket(
            self,
            "MediaBucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            cors=[
                s3.CorsRule(
                    allowed_methods=[s3.HttpMethods.GET, s3.HttpMethods.PUT, s3.HttpMethods.POST],
                    allowed_origins=[f"https://{self.config.frontend_host}"],
                    allowed_headers=["*"],
                    max_age=3000,
                )
            ],
            lifecycle_rules=[
                s3.LifecycleRule(
                    id="transition-to-ia",
                    transitions=[
                        s3.Transition(
                            storage_class=s3.StorageClass.INFREQUENT_ACCESS,
                            transition_after=Duration.days(90),
                        )
                    ],
                )
            ],
            removal_policy=RemovalPolicy.RETAIN,
        )

        distribution = cloudfront.Distribution(
            self,
            "MediaDistribution",
            default_behavior=cloudfront.BehaviorOptions(
                origin=origins.S3BucketOrigin.with_origin_access_control(bucket),
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                cache_policy=cloudfront.CachePolicy.CACHING_OPTIMIZED,
                response_headers_policy=cloudfront.ResponseHeadersPolicy.SECURITY_HEADERS,
                compress=True,
            ),
            domain_names=[self.config.media_host],
            certificate=acm.Certificate.from_certificate_arn(
                self, "MediaCertificate", certificate_arn
            ),
            minimum_protocol_version=cloudfront.SecurityPolicyProtocol.TLS_V1_2_2021,
            enable_logging=False,
            price_class=cloudfront.PriceClass.PRICE_CLASS_100,
        )
        return bucket, distribution

    def _create_functions(
        self,
        table: dynamodb.Table,
        media_bucket: s3.Bucket,
        catalogue_bucket: s3.Bucket,
        parameter_prefix: str,
    ) -> tuple[lambda_.Function, lambda_.Function]:
        common_environment = {
            "ENVIRONMENT": "prod",
            "PROJECT_NAME": "ideologicalatlas",
            "SSM_PARAMETER_PREFIX": parameter_prefix,
            "SSM_LOAD_ON_STARTUP": "true",
            "TABLE_NAME": table.table_name,
            "MEDIA_BUCKET": media_bucket.bucket_name,
            "CATALOGUE_BUCKET": catalogue_bucket.bucket_name,
            "SES_CONFIGURATION_SET": f"{self.config.stack_name}-events",
            "POWERS_TOOLS_LOG_LEVEL": "INFO",
            "CORS_ALLOWED_ORIGINS": (
                f"https://{self.config.frontend_host},https://{self.config.www_host}"
            ),
        }

        api_function = lambda_.Function(
            self,
            "ApiFunction",
            function_name=f"{self.config.stack_name}-api",
            runtime=self._python_runtime(),
            architecture=lambda_.Architecture.ARM_64,
            handler="app.main.handler",
            code=lambda_.Code.from_asset(self.config.backend_artifact),
            memory_size=API_MEMORY,
            reserved_concurrent_executions=budget.API_CONCURRENCY,
            timeout=Duration.seconds(29),
            environment=common_environment,
            log_retention=logs.RetentionDays.TWO_WEEKS,
        )

        worker_function = lambda_.Function(
            self,
            "WorkerFunction",
            function_name=f"{self.config.stack_name}-worker",
            runtime=self._python_runtime(),
            architecture=lambda_.Architecture.ARM_64,
            handler="app.worker.handler.handler",
            code=lambda_.Code.from_asset(self.config.backend_artifact),
            # Building the catalogue keeps all of it in memory.
            memory_size=WORKER_MEMORY,
            reserved_concurrent_executions=budget.WORKER_CONCURRENCY,
            timeout=Duration.minutes(5),
            environment=common_environment,
            log_retention=logs.RetentionDays.TWO_WEEKS,
        )

        for function in (api_function, worker_function):
            table.grant_read_write_data(function)
            media_bucket.grant_read_write(function)
            catalogue_bucket.grant_read_write(function)
            function.add_to_role_policy(
                iam.PolicyStatement(
                    actions=["ssm:GetParametersByPath", "ssm:GetParameter"],
                    resources=[
                        f"arn:aws:ssm:{self.region}:{self.account}:parameter{parameter_prefix}",
                        f"arn:aws:ssm:{self.region}:{self.account}:parameter{parameter_prefix}/*",
                    ],
                )
            )
            function.add_to_role_policy(
                iam.PolicyStatement(
                    actions=["ses:SendEmail", "ses:PutSuppressedDestination"],
                    resources=["*"],
                )
            )

        return api_function, worker_function

    def _create_api(self, api_function: lambda_.Function, certificate_arn: str) -> str:
        http_api = apigwv2.HttpApi(
            self,
            "HttpApi",
            create_default_stage=False,
            cors_preflight=apigwv2.CorsPreflightOptions(
                allow_origins=[
                    f"https://{self.config.frontend_host}",
                    f"https://{self.config.www_host}",
                ],
                allow_methods=[apigwv2.CorsHttpMethod.ANY],
                allow_headers=["*"],
                max_age=Duration.hours(1),
            ),
        )

        integration = apigwv2_integrations.HttpLambdaIntegration("ApiIntegration", api_function)
        http_api.add_routes(
            path="/{proxy+}",
            methods=[apigwv2.HttpMethod.ANY],
            integration=integration,
        )
        http_api.add_routes(path="/", methods=[apigwv2.HttpMethod.ANY], integration=integration)

        stage = apigwv2.HttpStage(
            self,
            "DefaultStage",
            http_api=http_api,
            stage_name="$default",
            auto_deploy=True,
            throttle=apigwv2.ThrottleSettings(
                rate_limit=budget.API_RATE, burst_limit=budget.API_BURST
            ),
        )

        domain = apigwv2.DomainName(
            self,
            "ApiDomain",
            domain_name=self.config.api_host,
            certificate=acm.Certificate.from_certificate_arn(
                self, "ApiCertificate", certificate_arn
            ),
        )
        apigwv2.ApiMapping(self, "ApiMapping", api=http_api, domain_name=domain, stage=stage)

        CfnOutput(self, "ApiDomainName", value=domain.regional_domain_name)
        return http_api.api_id

    def _create_schedules(self, worker_function: lambda_.Function) -> None:
        for schedule_id, action, expression in (
            (
                "VerificationReminders",
                "send_verification_reminders",
                "cron(0 12 * * ? *)",
            ),
            ("DeleteUnverifiedUsers", "delete_unverified_users", "cron(0 3 * * ? *)"),
        ):
            scheduler.Schedule(
                self,
                schedule_id,
                schedule=scheduler.ScheduleExpression.expression(expression),
                time_window=scheduler.TimeWindow.off(),
                target=scheduler_targets.LambdaInvoke(
                    worker_function,
                    input=scheduler.ScheduleTargetInput.from_object({"action": action}),
                ),
                description=f"Scheduled task {action}",
            )

    def _create_email(self, worker_function: lambda_.Function) -> None:
        configuration_set = ses.ConfigurationSet(
            self,
            "EmailConfigurationSet",
            configuration_set_name=f"{self.config.stack_name}-events",
        )

        topic = sns.Topic(self, "BounceTopic", display_name="Ideological Atlas bounces")

        ses.CfnConfigurationSetEventDestination(
            self,
            "BounceDestination",
            configuration_set_name=configuration_set.configuration_set_name,
            event_destination=ses.CfnConfigurationSetEventDestination.EventDestinationProperty(
                enabled=True,
                matching_event_types=["bounce", "complaint"],
                sns_destination=ses.CfnConfigurationSetEventDestination.SnsDestinationProperty(
                    topic_arn=topic.topic_arn
                ),
            ),
        )

        topic.add_subscription(sns_subscriptions.LambdaSubscription(worker_function))

    @staticmethod
    def _python_runtime() -> lambda_.Runtime:
        return getattr(lambda_.Runtime, "PYTHON_3_14", lambda_.Runtime.PYTHON_3_13)
