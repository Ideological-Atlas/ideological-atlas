import json
import os
from typing import Any

from aws_cdk import (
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
    aws_lambda_event_sources as lambda_event_sources,
)
from aws_cdk import (
    aws_logs as logs,
)
from aws_cdk import (
    aws_s3 as s3,
)
from aws_cdk import (
    aws_s3_deployment as s3deploy,
)
from aws_cdk import (
    aws_sqs as sqs,
)
from aws_cdk import (
    custom_resources as cr,
)
from constructs import Construct

MANIFEST_FILE = "open-next.output.json"
ASSETS_PREFIX = "_assets"
CACHE_PREFIX = "_cache"


class NextJsSite(Construct):
    """CloudFront distribution backed by an OpenNext build.

    Bundles, origins and behaviours are read from the `open-next.output.json` manifest that
    OpenNext v4 writes next to the `.open-next` directory, so the construct follows the layout of
    the build instead of hardcoding it.
    """

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        open_next_path: str,
        certificate_arn: str,
        domain_names: list[str],
        environment: dict[str, str],
        removal_policy: RemovalPolicy = RemovalPolicy.RETAIN,
    ) -> None:
        super().__init__(scope, construct_id)

        self.open_next_path = open_next_path
        manifest = self._read_manifest(open_next_path)
        stack = Stack.of(self)

        assets_path = os.path.join(open_next_path, "assets")
        cache_path = os.path.join(open_next_path, "cache")
        build_id = self._read_build_id(assets_path)
        server_path = self._bundle_path(open_next_path, manifest, "origins", "default")
        image_path = self._optional_bundle_path(
            open_next_path, manifest, "origins", "imageOptimizer"
        )
        revalidation_path = self._optional_bundle_path(
            open_next_path, manifest, "additionalProps", "revalidationFunction"
        )
        initialization_path = self._optional_bundle_path(
            open_next_path, manifest, "additionalProps", "initializationFunction"
        )

        self.assets_bucket = s3.Bucket(
            self,
            "AssetsBucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            removal_policy=removal_policy,
            auto_delete_objects=False,
        )

        deployments = [
            s3deploy.BucketDeployment(
                self,
                "AssetsDeployment",
                sources=[s3deploy.Source.asset(assets_path)],
                destination_bucket=self.assets_bucket,
                destination_key_prefix=ASSETS_PREFIX,
                prune=True,
            )
        ]
        if os.path.isdir(cache_path):
            deployments.append(
                s3deploy.BucketDeployment(
                    self,
                    "CacheDeployment",
                    sources=[s3deploy.Source.asset(cache_path)],
                    destination_bucket=self.assets_bucket,
                    destination_key_prefix=CACHE_PREFIX,
                    prune=True,
                )
            )

        self.tag_cache_table = dynamodb.Table(
            self,
            "TagCacheTable",
            partition_key=dynamodb.Attribute(name="tag", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="path", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            time_to_live_attribute="expire",
            removal_policy=removal_policy,
        )
        self.tag_cache_table.add_global_secondary_index(
            index_name="revalidate",
            partition_key=dynamodb.Attribute(name="path", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="revalidatedAt", type=dynamodb.AttributeType.NUMBER),
            projection_type=dynamodb.ProjectionType.ALL,
        )

        self.revalidation_queue = sqs.Queue(
            self,
            "RevalidationQueue",
            fifo=True,
            visibility_timeout=Duration.minutes(5),
            retention_period=Duration.days(4),
        )

        self.server_function = lambda_.Function(
            self,
            "ServerFunction",
            runtime=lambda_.Runtime.NODEJS_22_X,
            architecture=lambda_.Architecture.ARM_64,
            handler="index.handler",
            code=lambda_.Code.from_asset(server_path),
            memory_size=1536,
            timeout=Duration.seconds(30),
            environment={
                "NODE_ENV": "production",
                "NEXT_TELEMETRY_DISABLED": "1",
                "CACHE_BUCKET_NAME": self.assets_bucket.bucket_name,
                "CACHE_BUCKET_KEY_PREFIX": CACHE_PREFIX,
                "CACHE_BUCKET_REGION": stack.region,
                "CACHE_DYNAMO_TABLE": self.tag_cache_table.table_name,
                "REVALIDATION_QUEUE_URL": self.revalidation_queue.queue_url,
                "REVALIDATION_QUEUE_REGION": stack.region,
                "OPEN_NEXT_BUILD_ID": build_id,
                **environment,
            },
            log_retention=logs.RetentionDays.TWO_WEEKS,
        )
        self.assets_bucket.grant_read_write(self.server_function, f"{CACHE_PREFIX}/*")
        self.tag_cache_table.grant_read_write_data(self.server_function)
        self.revalidation_queue.grant_send_messages(self.server_function)

        # CloudFront signs Lambda function URL requests with the origin access control, but that
        # signature is rejected for requests with a body. Server Actions are POSTs, so the SSR
        # function is fronted by a `$default` HTTP API instead (the same pattern as the REST API).
        self.server_api = apigwv2.HttpApi(
            self,
            "ServerApi",
            default_integration=apigwv2_integrations.HttpLambdaIntegration(
                "ServerIntegration", self.server_function
            ),
        )
        server_origin = origins.HttpOrigin(
            f"{self.server_api.api_id}.execute-api.{stack.region}.{stack.url_suffix}",
            protocol_policy=cloudfront.OriginProtocolPolicy.HTTPS_ONLY,
            read_timeout=Duration.seconds(30),
        )

        assets_oac = cloudfront.S3OriginAccessControl(
            self, "AssetsOac", signing=cloudfront.Signing.SIGV4_ALWAYS
        )
        assets_origin = origins.S3BucketOrigin.with_origin_access_control(
            self.assets_bucket,
            origin_access_control=assets_oac,
            origin_path=f"/{ASSETS_PREFIX}",
        )

        image_origin = None
        if image_path is not None:
            self.image_function = lambda_.Function(
                self,
                "ImageFunction",
                runtime=lambda_.Runtime.NODEJS_22_X,
                architecture=lambda_.Architecture.ARM_64,
                handler="index.handler",
                code=lambda_.Code.from_asset(image_path),
                memory_size=1536,
                timeout=Duration.seconds(30),
                environment={
                    "NODE_ENV": "production",
                    "NEXT_TELEMETRY_DISABLED": "1",
                    "BUCKET_NAME": self.assets_bucket.bucket_name,
                    "BUCKET_KEY_PREFIX": ASSETS_PREFIX,
                },
                log_retention=logs.RetentionDays.TWO_WEEKS,
            )
            self.assets_bucket.grant_read(self.image_function, f"{ASSETS_PREFIX}/*")
            image_url = self.image_function.add_function_url(
                auth_type=lambda_.FunctionUrlAuthType.AWS_IAM,
                invoke_mode=lambda_.InvokeMode.BUFFERED,
            )
            image_oac = cloudfront.FunctionUrlOriginAccessControl(
                self, "ImageOac", signing=cloudfront.Signing.SIGV4_ALWAYS
            )
            image_origin = origins.FunctionUrlOrigin(
                image_url,
                origin_access_control_id=image_oac.origin_access_control_id,
                read_timeout=Duration.seconds(30),
            )

        if revalidation_path is not None:
            self.revalidation_function = lambda_.Function(
                self,
                "RevalidationFunction",
                runtime=lambda_.Runtime.NODEJS_22_X,
                architecture=lambda_.Architecture.ARM_64,
                handler="index.handler",
                code=lambda_.Code.from_asset(revalidation_path),
                memory_size=1024,
                timeout=Duration.minutes(1),
                environment={
                    "NODE_ENV": "production",
                    "NEXT_TELEMETRY_DISABLED": "1",
                    "CACHE_BUCKET_NAME": self.assets_bucket.bucket_name,
                    "CACHE_BUCKET_KEY_PREFIX": CACHE_PREFIX,
                    "CACHE_BUCKET_REGION": stack.region,
                    "CACHE_DYNAMO_TABLE": self.tag_cache_table.table_name,
                    "REVALIDATION_QUEUE_REGION": stack.region,
                    "OPEN_NEXT_BUILD_ID": build_id,
                },
                log_retention=logs.RetentionDays.TWO_WEEKS,
            )
            self.assets_bucket.grant_read_write(self.revalidation_function, f"{CACHE_PREFIX}/*")
            self.tag_cache_table.grant_read_write_data(self.revalidation_function)
            self.revalidation_function.add_event_source(
                lambda_event_sources.SqsEventSource(
                    self.revalidation_queue, batch_size=5, report_batch_item_failures=True
                )
            )

        if initialization_path is not None:
            initialization_function = lambda_.Function(
                self,
                "InitializationFunction",
                runtime=lambda_.Runtime.NODEJS_22_X,
                architecture=lambda_.Architecture.ARM_64,
                handler="index.handler",
                code=lambda_.Code.from_asset(initialization_path),
                memory_size=512,
                timeout=Duration.minutes(1),
                environment={
                    "NODE_ENV": "production",
                    "NEXT_TELEMETRY_DISABLED": "1",
                    "CACHE_BUCKET_REGION": stack.region,
                    "CACHE_DYNAMO_TABLE": self.tag_cache_table.table_name,
                    "OPEN_NEXT_BUILD_ID": build_id,
                },
                log_retention=logs.RetentionDays.TWO_WEEKS,
            )
            self.tag_cache_table.grant_read_write_data(initialization_function)

            initialization_parameters = {
                "FunctionName": initialization_function.function_name,
                "Payload": json.dumps({"requestType": "create"}),
            }
            cr.AwsCustomResource(
                self,
                "TagCacheInitialization",
                on_create=cr.AwsSdkCall(
                    service="Lambda",
                    action="invoke",
                    parameters=initialization_parameters,
                    physical_resource_id=cr.PhysicalResourceId.of("tag-cache-initialization"),
                ),
                on_update=cr.AwsSdkCall(
                    service="Lambda",
                    action="invoke",
                    parameters=initialization_parameters,
                    physical_resource_id=cr.PhysicalResourceId.of("tag-cache-initialization"),
                ),
                on_delete=cr.AwsSdkCall(
                    service="Lambda",
                    action="invoke",
                    parameters={
                        "FunctionName": initialization_function.function_name,
                        "Payload": json.dumps({"requestType": "delete"}),
                    },
                ),
                policy=cr.AwsCustomResourcePolicy.from_statements(
                    [
                        iam.PolicyStatement(
                            actions=["lambda:InvokeFunction"],
                            resources=[initialization_function.function_arn],
                        )
                    ]
                ),
            )

        image_cache = cloudfront.CachePolicy(
            self,
            "ImageCache",
            min_ttl=Duration.seconds(0),
            default_ttl=Duration.hours(1),
            max_ttl=Duration.days(365),
            query_string_behavior=cloudfront.CacheQueryStringBehavior.allow_list("url", "w", "q"),
            header_behavior=cloudfront.CacheHeaderBehavior.allow_list("Accept"),
            cookie_behavior=cloudfront.CacheCookieBehavior.none(),
            enable_accept_encoding_gzip=True,
            enable_accept_encoding_brotli=True,
        )
        public_cache = cloudfront.CachePolicy(
            self,
            "PublicPageCache",
            min_ttl=Duration.seconds(0),
            default_ttl=Duration.seconds(0),
            max_ttl=Duration.seconds(60),
            query_string_behavior=cloudfront.CacheQueryStringBehavior.all(),
            header_behavior=cloudfront.CacheHeaderBehavior.allow_list(
                "rsc",
                "next-router-state-tree",
                "next-router-prefetch",
                "next-router-segment-prefetch",
                "next-url",
            ),
            cookie_behavior=cloudfront.CacheCookieBehavior.none(),
            enable_accept_encoding_gzip=True,
            enable_accept_encoding_brotli=True,
        )
        additional_behaviors: dict[str, cloudfront.BehaviorOptions] = {}
        for behavior in manifest.get("behaviors", []):
            pattern = str(behavior.get("pattern", ""))
            origin_name = str(behavior.get("origin", ""))
            if not pattern or pattern == "*":
                continue
            normalized_pattern = f"/{pattern.lstrip('/')}"
            if origin_name == "s3":
                additional_behaviors[normalized_pattern] = cloudfront.BehaviorOptions(
                    origin=assets_origin,
                    viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                    cache_policy=cloudfront.CachePolicy.CACHING_OPTIMIZED,
                    compress=True,
                )
            elif origin_name == "imageOptimizer" and image_origin is not None:
                additional_behaviors[normalized_pattern] = cloudfront.BehaviorOptions(
                    origin=image_origin,
                    viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                    cache_policy=image_cache,
                    origin_request_policy=(
                        cloudfront.OriginRequestPolicy.ALL_VIEWER_EXCEPT_HOST_HEADER
                    ),
                    compress=True,
                )
            elif origin_name == "default":
                additional_behaviors[normalized_pattern] = self._server_behavior(server_origin)

        # Only build-time public pages can share HTML. Account routes keep caching disabled.
        for locale in ("es", "en"):
            for path in (
                "",
                "/about",
                "/features",
                "/contribute",
                "/legal/terms-of-use",
                "/legal/privacy-policy",
            ):
                additional_behaviors[f"/{locale}{path}"] = cloudfront.BehaviorOptions(
                    origin=server_origin,
                    viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                    cache_policy=public_cache,
                    # Server Actions still need cookies; only GET/HEAD responses are cached.
                    origin_request_policy=cloudfront.OriginRequestPolicy.ALL_VIEWER_EXCEPT_HOST_HEADER,
                    allowed_methods=cloudfront.AllowedMethods.ALLOW_ALL,
                    cached_methods=cloudfront.CachedMethods.CACHE_GET_HEAD,
                    compress=True,
                )

        self.distribution = cloudfront.Distribution(
            self,
            "Distribution",
            default_behavior=self._server_behavior(server_origin),
            additional_behaviors=additional_behaviors,
            domain_names=domain_names,
            certificate=acm.Certificate.from_certificate_arn(self, "Certificate", certificate_arn),
            minimum_protocol_version=cloudfront.SecurityPolicyProtocol.TLS_V1_2_2021,
            http_version=cloudfront.HttpVersion.HTTP2_AND_3,
            enable_logging=False,
            price_class=cloudfront.PriceClass.PRICE_CLASS_100,
        )

        for deployment in deployments:
            self.distribution.node.add_dependency(deployment)

        # CloudFront signs the image requests with the origin access control, but the function URL
        # still needs a resource policy that lets the distribution invoke it.
        distribution_arn = self.distribution.distribution_arn
        if image_origin is not None:
            self.image_function.add_permission(
                "AllowCloudFrontInvoke",
                principal=iam.ServicePrincipal("cloudfront.amazonaws.com"),
                action="lambda:InvokeFunctionUrl",
                function_url_auth_type=lambda_.FunctionUrlAuthType.AWS_IAM,
                source_arn=distribution_arn,
            )
            self.image_function.add_permission(
                "AllowCloudFrontInvokeFunction",
                principal=iam.ServicePrincipal("cloudfront.amazonaws.com"),
                action="lambda:InvokeFunction",
                invoked_via_function_url=True,
                source_arn=distribution_arn,
            )

    @staticmethod
    def _server_behavior(origin: cloudfront.IOrigin) -> cloudfront.BehaviorOptions:
        return cloudfront.BehaviorOptions(
            origin=origin,
            viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
            cache_policy=cloudfront.CachePolicy.CACHING_DISABLED,
            origin_request_policy=cloudfront.OriginRequestPolicy.ALL_VIEWER_EXCEPT_HOST_HEADER,
            allowed_methods=cloudfront.AllowedMethods.ALLOW_ALL,
            compress=True,
        )

    @staticmethod
    def _read_manifest(open_next_path: str) -> dict[str, Any]:
        manifest_path = os.path.join(open_next_path, MANIFEST_FILE)
        if not os.path.isfile(manifest_path):
            raise ValueError(
                f"OpenNext build not found at {manifest_path}. "
                "Run 'make build-frontend' with the Node version from frontend/.nvmrc first."
            )
        with open(manifest_path, encoding="utf-8") as manifest_file:
            return json.load(manifest_file)

    @staticmethod
    def _read_build_id(assets_path: str) -> str:
        build_id_path = os.path.join(assets_path, "BUILD_ID")
        if not os.path.isfile(build_id_path):
            raise ValueError(
                f"Build id not found at {build_id_path}. The OpenNext build is incomplete."
            )
        with open(build_id_path, encoding="utf-8") as build_id_file:
            return build_id_file.read().strip()

    @staticmethod
    def _bundle_path(
        open_next_path: str, manifest: dict[str, Any], section: str, origin_name: str
    ) -> str:
        bundle = manifest.get(section, {}).get(origin_name, {}).get("bundle")
        if not bundle:
            raise ValueError(
                f"OpenNext manifest has no '{origin_name}' bundle in '{section}'. "
                "Rebuild the frontend before synthesizing."
            )
        path = os.path.join(open_next_path, os.path.relpath(bundle, ".open-next"))
        if not os.path.isdir(path):
            raise ValueError(f"OpenNext bundle not found at {path}. Rebuild the frontend.")
        return path

    @classmethod
    def _optional_bundle_path(
        cls, open_next_path: str, manifest: dict[str, Any], section: str, origin_name: str
    ) -> str | None:
        bundle = manifest.get(section, {}).get(origin_name, {}).get("bundle")
        if not bundle:
            return None
        try:
            return cls._bundle_path(open_next_path, manifest, section, origin_name)
        except ValueError:
            return None
