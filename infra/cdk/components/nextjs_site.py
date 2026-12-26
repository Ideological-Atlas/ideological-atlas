import hashlib
import json
import os
from typing import Any, cast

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

from components import budget

MANIFEST_FILE = "open-next.output.json"
ASSETS_PREFIX = "_assets"
CACHE_PREFIX = "_cache"
LOG_RETENTION = logs.RetentionDays.TWO_WEEKS
MAX_BEHAVIORS = 25
SERVER_MEMORY = 1536
IMAGE_MEMORY = 1536
REVALIDATION_MEMORY = 1024

# Pages that are the same for every visitor: `SHARED_PAGES` in frontend/src/proxy.ts. The cookies
# are not part of the cache key, so never add here a page that depends on the session. `??` is the
# language; it also keeps `/api/admin/connected/entities/...` out of `/*/entities/*`.
PUBLIC_PAGES = (
    "/??",
    "/??/about",
    "/??/features",
    "/??/contribute",
    "/??/legal/*",
    "/??/entities/*",
    "/??/encyclopedia",
    "/??/encyclopedia/index",
    "/??/compare*",
    "/??/test-politico",
    "/??/political-test",
    "/sitemap.xml",
    "/robots.txt",
)

# Addresses that may change with a build. Optimised copies of catalogue images are left out: their
# source gets a new name when it changes, and preparing all of them again takes long enough for
# visitors to meet pages without pictures. Copies of the files in `public` do start over.
SITE_LOCALES = ("es", "en")
RENEWED_PATHS = (
    *(f"/{locale}*" for locale in SITE_LOCALES),
    "/sitemap.xml",
    "/robots.txt",
    "/_next/image?url=%2F*",
)

# Each browser words `Accept` in its own way, which would keep a copy of the same image for each.
# The optimizer only cares about WebP support, so that is all the cache key needs to tell apart.
IMAGE_REQUEST = """
function handler(event) {
  var request = event.request;
  var accept = request.headers.accept ? request.headers.accept.value : '';
  var webp = accept.indexOf('image/webp') !== -1;
  request.headers.accept = { value: webp ? 'image/webp' : 'image/*' };
  return request;
}
"""

# The origin does not receive the Host header, and it trusts `x-forwarded-host`. Writing it here
# keeps a visitor from choosing it and leaving a redirect to another site in the shared cache.
# OpenNext renews an expired page by asking for it through this distribution. A copy from the cache
# would answer that request and the page would stay old, so each one gets a cache key of its own.
# The budget guard rewrites `PAUSED` in production: keep that line as `RUNNING_FLAG` has it.
VIEWER_REQUEST = """
var CANONICAL = %s;
var ALTERNATE = %s;
var PAUSED = false;

function handler(event) {
    var request = event.request;
    if (PAUSED) {
        var language = /^\\/en(\\/|$)/.test(request.uri) ? 'en' : 'es';
        return {
            statusCode: 302,
            statusDescription: 'Found',
            headers: {
                location: { value: '/budget/' + language + '.html' },
                'cache-control': { value: 'no-store' }
            }
        };
    }
    var host = request.headers.host ? request.headers.host.value.toLowerCase() : CANONICAL;
    if (ALTERNATE.indexOf(host) !== -1) {
        var query = [];
        for (var name in request.querystring) {
            var parameter = request.querystring[name];
            var values = parameter.multiValue || [parameter];
            for (var i = 0; i < values.length; i++) {
                query.push(values[i].value === '' ? name : name + '=' + values[i].value);
            }
        }
        var location = 'https://' + CANONICAL + request.uri;
        if (query.length) {
            location += '?' + query.join('&');
        }
        return {
            statusCode: 301,
            statusDescription: 'Moved Permanently',
            headers: { location: { value: location } }
        };
    }
    request.headers['x-forwarded-host'] = { value: host };
    delete request.headers['x-revalidation-id'];
    if (request.headers['x-prerender-revalidate']) {
        request.headers['x-revalidation-id'] = { value: event.context.requestId };
    }
    return request;
}
"""


def viewer_request_code(canonical_host: str, alternate_hosts: list[str]) -> str:
    return VIEWER_REQUEST % (json.dumps(canonical_host), json.dumps(alternate_hosts))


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
        canonical_host: str,
        alternate_hosts: list[str],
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
                # Pages opened or cached before a deployment still ask for the previous scripts.
                prune=False,
                log_retention=LOG_RETENTION,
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
                    log_retention=LOG_RETENTION,
                )
            )

        self.tag_cache_table = dynamodb.Table(
            self,
            "TagCacheTable",
            partition_key=dynamodb.Attribute(name="tag", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="path", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            time_to_live_attribute="expire",
            max_read_request_units=budget.TAG_READS,
            max_write_request_units=budget.TAG_WRITES,
            removal_policy=removal_policy,
        )
        self.tag_cache_table.add_global_secondary_index(
            index_name="revalidate",
            partition_key=dynamodb.Attribute(name="path", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="revalidatedAt", type=dynamodb.AttributeType.NUMBER),
            projection_type=dynamodb.ProjectionType.ALL,
            max_read_request_units=budget.TAG_READS,
            max_write_request_units=budget.TAG_WRITES,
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
            memory_size=SERVER_MEMORY,
            reserved_concurrent_executions=budget.SERVER_CONCURRENCY,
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
            log_retention=LOG_RETENTION,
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
        default_stage = self.server_api.default_stage
        assert default_stage is not None
        cast(
            apigwv2.CfnStage, default_stage.node.default_child
        ).default_route_settings = apigwv2.CfnStage.RouteSettingsProperty(
            throttling_rate_limit=budget.SERVER_RATE,
            throttling_burst_limit=budget.SERVER_BURST,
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

        self.guarded_functions = [
            budget.GuardedFunction(self.server_function, SERVER_MEMORY, budget.SERVER_CONCURRENCY)
        ]
        image_origin = None
        if image_path is not None:
            self.image_function = lambda_.Function(
                self,
                "ImageFunction",
                runtime=lambda_.Runtime.NODEJS_22_X,
                architecture=lambda_.Architecture.ARM_64,
                handler="index.handler",
                code=lambda_.Code.from_asset(image_path),
                memory_size=IMAGE_MEMORY,
                reserved_concurrent_executions=budget.IMAGE_CONCURRENCY,
                timeout=Duration.seconds(30),
                environment={
                    "NODE_ENV": "production",
                    "NEXT_TELEMETRY_DISABLED": "1",
                    "BUCKET_NAME": self.assets_bucket.bucket_name,
                    "BUCKET_KEY_PREFIX": ASSETS_PREFIX,
                },
                log_retention=LOG_RETENTION,
            )
            self.guarded_functions.append(
                budget.GuardedFunction(self.image_function, IMAGE_MEMORY, budget.IMAGE_CONCURRENCY)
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
                memory_size=REVALIDATION_MEMORY,
                reserved_concurrent_executions=budget.REVALIDATION_CONCURRENCY,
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
                log_retention=LOG_RETENTION,
            )
            self.guarded_functions.append(
                budget.GuardedFunction(
                    self.revalidation_function,
                    REVALIDATION_MEMORY,
                    budget.REVALIDATION_CONCURRENCY,
                )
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
                log_retention=LOG_RETENTION,
            )
            self.tag_cache_table.grant_read_write_data(initialization_function)

            initialization_parameters = {
                "FunctionName": initialization_function.function_name,
                "Payload": json.dumps({"requestType": "create"}),
            }
            cr.AwsCustomResource(
                self,
                "TagCacheInitialization",
                log_retention=LOG_RETENTION,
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

        self.security_headers = self._security_headers()
        self.viewer_request = cloudfront.Function(
            self,
            "ViewerRequest",
            runtime=cloudfront.FunctionRuntime.JS_2_0,
            code=cloudfront.FunctionCode.from_inline(
                viewer_request_code(canonical_host, alternate_hosts)
            ),
            comment="Redirects to the main domain and fixes x-forwarded-host",
        )

        image_request = cloudfront.Function(
            self,
            "ImageRequest",
            runtime=cloudfront.FunctionRuntime.JS_2_0,
            code=cloudfront.FunctionCode.from_inline(IMAGE_REQUEST),
            comment="Shares each optimised image between browsers",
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
            # Static pages ask for a year. An edit in the panel must be visible long before.
            max_ttl=Duration.hours(1),
            query_string_behavior=cloudfront.CacheQueryStringBehavior.all(),
            header_behavior=cloudfront.CacheHeaderBehavior.allow_list(
                "rsc",
                "next-router-state-tree",
                "next-router-prefetch",
                "next-router-segment-prefetch",
                "next-url",
                "x-revalidation-id",
            ),
            cookie_behavior=cloudfront.CacheCookieBehavior.none(),
            enable_accept_encoding_gzip=True,
            enable_accept_encoding_brotli=True,
        )
        additional_behaviors: dict[str, cloudfront.BehaviorOptions] = {}
        renewed_paths = list(RENEWED_PATHS)
        for behavior in manifest.get("behaviors", []):
            pattern = str(behavior.get("pattern", ""))
            origin_name = str(behavior.get("origin", ""))
            if not pattern or pattern == "*":
                continue
            normalized_pattern = f"/{pattern.lstrip('/')}"
            if origin_name == "s3":
                # Files under `_next` carry a hash in their name and never go stale.
                if not normalized_pattern.startswith("/_next/"):
                    renewed_paths.append(normalized_pattern)
                additional_behaviors[normalized_pattern] = cloudfront.BehaviorOptions(
                    origin=assets_origin,
                    viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                    cache_policy=cloudfront.CachePolicy.CACHING_OPTIMIZED,
                    response_headers_policy=self.security_headers,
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
                    response_headers_policy=self.security_headers,
                    compress=True,
                    function_associations=[
                        cloudfront.FunctionAssociation(
                            function=image_request,
                            event_type=cloudfront.FunctionEventType.VIEWER_REQUEST,
                        )
                    ],
                )
            elif origin_name == "default":
                additional_behaviors[normalized_pattern] = self._server_behavior(server_origin)

        # Account pages, the panel and shared results keep the default behaviour, without cache.
        for pattern in PUBLIC_PAGES:
            if pattern not in additional_behaviors:
                additional_behaviors[pattern] = self._server_behavior(server_origin, public_cache)
        if len(additional_behaviors) > MAX_BEHAVIORS:
            raise ValueError(
                f"CloudFront allows {MAX_BEHAVIORS} path patterns and the site needs "
                f"{len(additional_behaviors)}. Move loose files of frontend/public into a folder."
            )

        self.distribution = cloudfront.Distribution(
            self,
            "Distribution",
            default_behavior=self._server_behavior(server_origin),
            additional_behaviors=additional_behaviors,
            domain_names=[canonical_host, *alternate_hosts],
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

        self._invalidate_after_deployment(build_id, renewed_paths)

    def _invalidate_after_deployment(self, build_id: str, paths: list[str]) -> None:
        """Forget the pages of the previous build once the new one is in service."""
        # CloudFront refuses a known reference with other paths, so the paths are part of it.
        digest = hashlib.sha256("\n".join(paths).encode()).hexdigest()[:8]
        reference = f"{build_id}-{digest}"
        call = cr.AwsSdkCall(
            service="CloudFront",
            action="createInvalidation",
            parameters={
                "DistributionId": self.distribution.distribution_id,
                "InvalidationBatch": {
                    "CallerReference": reference,
                    "Paths": {"Quantity": len(paths), "Items": paths},
                },
            },
            physical_resource_id=cr.PhysicalResourceId.of("invalidation"),
        )
        invalidation = cr.AwsCustomResource(
            self,
            "Invalidation",
            on_create=call,
            on_update=call,
            install_latest_aws_sdk=False,
            log_retention=LOG_RETENTION,
            policy=cr.AwsCustomResourcePolicy.from_statements(
                [
                    iam.PolicyStatement(
                        actions=["cloudfront:CreateInvalidation"],
                        resources=[self.distribution.distribution_arn],
                    )
                ]
            ),
        )
        invalidation.node.add_dependency(self.distribution, self.server_function)

    def _security_headers(self) -> cloudfront.ResponseHeadersPolicy:
        """Same values as `securityHeaders` in frontend/next.config.ts, also for static files."""
        return cloudfront.ResponseHeadersPolicy(
            self,
            "SecurityHeaders",
            security_headers_behavior=cloudfront.ResponseSecurityHeadersBehavior(
                strict_transport_security=cloudfront.ResponseHeadersStrictTransportSecurity(
                    access_control_max_age=Duration.days(365), override=True
                ),
                content_type_options=cloudfront.ResponseHeadersContentTypeOptions(override=True),
                frame_options=cloudfront.ResponseHeadersFrameOptions(
                    frame_option=cloudfront.HeadersFrameOption.SAMEORIGIN, override=True
                ),
                referrer_policy=cloudfront.ResponseHeadersReferrerPolicy(
                    referrer_policy=cloudfront.HeadersReferrerPolicy.STRICT_ORIGIN_WHEN_CROSS_ORIGIN,
                    override=True,
                ),
            ),
            custom_headers_behavior=cloudfront.ResponseCustomHeadersBehavior(
                custom_headers=[
                    cloudfront.ResponseCustomHeader(
                        header="Permissions-Policy",
                        value="camera=(), microphone=(), geolocation=()",
                        override=True,
                    )
                ]
            ),
        )

    def _server_behavior(
        self,
        origin: cloudfront.IOrigin,
        cache_policy: cloudfront.ICachePolicy | None = None,
    ) -> cloudfront.BehaviorOptions:
        return cloudfront.BehaviorOptions(
            origin=origin,
            viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
            cache_policy=cache_policy or cloudfront.CachePolicy.CACHING_DISABLED,
            origin_request_policy=cloudfront.OriginRequestPolicy.ALL_VIEWER_EXCEPT_HOST_HEADER,
            # Server Actions are POSTs with cookies; only GET and HEAD responses are cached.
            allowed_methods=cloudfront.AllowedMethods.ALLOW_ALL,
            cached_methods=cloudfront.CachedMethods.CACHE_GET_HEAD,
            response_headers_policy=self.security_headers,
            function_associations=[
                cloudfront.FunctionAssociation(
                    function=self.viewer_request,
                    event_type=cloudfront.FunctionEventType.VIEWER_REQUEST,
                )
            ],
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
