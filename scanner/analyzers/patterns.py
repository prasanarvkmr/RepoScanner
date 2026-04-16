"""
Pattern knowledge base for instrumentation assessment.

Every dict is keyed by language/ecosystem identifier.  The analysis engine
selects the correct subset after stack detection.
"""

# =====================================================================
# 1.  STACK DETECTION  – manifest file → language + ecosystem
# =====================================================================

STACK_INDICATORS: dict[str, dict] = {
    # Node / JavaScript / TypeScript
    "package.json":       {"languages": ["javascript"], "ecosystem": "node"},
    "tsconfig.json":      {"languages": ["typescript"], "ecosystem": "node"},
    "yarn.lock":          {"languages": ["javascript"], "ecosystem": "node"},
    "pnpm-lock.yaml":     {"languages": ["javascript"], "ecosystem": "node"},
    # Python
    "requirements.txt":   {"languages": ["python"], "ecosystem": "python"},
    "pyproject.toml":     {"languages": ["python"], "ecosystem": "python"},
    "Pipfile":            {"languages": ["python"], "ecosystem": "python"},
    "setup.py":           {"languages": ["python"], "ecosystem": "python"},
    "setup.cfg":          {"languages": ["python"], "ecosystem": "python"},
    "poetry.lock":        {"languages": ["python"], "ecosystem": "python"},
    # Java / Kotlin
    "pom.xml":            {"languages": ["java"], "ecosystem": "maven"},
    "build.gradle":       {"languages": ["java"], "ecosystem": "gradle"},
    "build.gradle.kts":   {"languages": ["kotlin"], "ecosystem": "gradle"},
    # .NET / C#
    "*.csproj":           {"languages": ["csharp"], "ecosystem": "dotnet"},
    "*.fsproj":           {"languages": ["fsharp"], "ecosystem": "dotnet"},
    "Directory.Build.props": {"languages": ["csharp"], "ecosystem": "dotnet"},
    "global.json":        {"languages": ["csharp"], "ecosystem": "dotnet"},
    "*.sln":              {"languages": ["csharp"], "ecosystem": "dotnet"},
    # Go
    "go.mod":             {"languages": ["go"], "ecosystem": "go"},
    # Ruby
    "Gemfile":            {"languages": ["ruby"], "ecosystem": "ruby"},
    # Rust
    "Cargo.toml":         {"languages": ["rust"], "ecosystem": "rust"},
    # PHP
    "composer.json":      {"languages": ["php"], "ecosystem": "php"},
}

LANGUAGE_EXTENSIONS: dict[str, str] = {
    ".py": "python",
    ".java": "java",
    ".kt": "kotlin",
    ".cs": "csharp",
    ".fs": "fsharp",
    ".js": "javascript",
    ".ts": "typescript",
    ".jsx": "javascript",
    ".tsx": "typescript",
    ".go": "go",
    ".rb": "ruby",
    ".rs": "rust",
    ".php": "php",
}

# =====================================================================
# 2.  FRAMEWORK DETECTION  – package names in manifests
# =====================================================================

FRAMEWORK_PATTERNS: dict[str, dict[str, list[str]]] = {
    "node": {
        "express":  ["express"],
        "nestjs":   ["@nestjs/core"],
        "fastify":  ["fastify"],
        "koa":      ["koa"],
        "hapi":     ["@hapi/hapi"],
        "nextjs":   ["next"],
        "nuxtjs":   ["nuxt"],
        "react":    ["react"],
        "angular":  ["@angular/core"],
    },
    "python": {
        "flask":    ["flask", "Flask"],
        "django":   ["django", "Django"],
        "fastapi":  ["fastapi"],
        "starlette": ["starlette"],
        "tornado":  ["tornado"],
        "celery":   ["celery"],
        "airflow":  ["apache-airflow"],
    },
    "maven": {
        "spring-boot":  ["spring-boot-starter"],
        "spring-mvc":   ["spring-webmvc"],
        "quarkus":      ["quarkus"],
        "micronaut":    ["micronaut"],
        "dropwizard":   ["dropwizard"],
    },
    "gradle": {
        "spring-boot":  ["spring-boot-starter"],
        "quarkus":      ["quarkus"],
        "micronaut":    ["micronaut"],
        "ktor":         ["ktor"],
    },
    "dotnet": {
        "aspnet-core":  ["Microsoft.AspNetCore"],
        "aspnet-mvc":   ["Microsoft.AspNet.Mvc"],
        "blazor":       ["Microsoft.AspNetCore.Components"],
        "azure-functions": ["Microsoft.Azure.Functions"],
        "maui":         ["Microsoft.Maui"],
    },
    "go": {
        "gin":    ["github.com/gin-gonic/gin"],
        "echo":   ["github.com/labstack/echo"],
        "fiber":  ["github.com/gofiber/fiber"],
        "chi":    ["github.com/go-chi/chi"],
        "mux":    ["github.com/gorilla/mux"],
        "grpc":   ["google.golang.org/grpc"],
    },
}

# =====================================================================
# 3.  OBSERVABILITY DEPENDENCIES  – packages → category / tier
# =====================================================================

OBSERVABILITY_DEPS: dict[str, dict[str, dict]] = {
    # ── Node / JS / TS ───────────────────────────────────────
    "node": {
        # -- Tracing / OTel --
        "@opentelemetry/sdk-node":          {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "@opentelemetry/api":               {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "@opentelemetry/sdk-trace-node":    {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "@opentelemetry/sdk-trace-base":    {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "@opentelemetry/sdk-metrics":       {"category": "metrics", "framework": "opentelemetry", "tier": 4},
        "@opentelemetry/exporter-trace-otlp-http": {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "@opentelemetry/exporter-metrics-otlp-http": {"category": "metrics", "framework": "opentelemetry", "tier": 4},
        "@opentelemetry/instrumentation-http":  {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "@opentelemetry/instrumentation-express": {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        # -- APM --
        "applicationinsights":              {"category": "apm", "framework": "appinsights", "tier": 3},
        "dd-trace":                         {"category": "apm", "framework": "datadog", "tier": 3},
        "elastic-apm-node":                 {"category": "apm", "framework": "elastic", "tier": 3},
        "newrelic":                         {"category": "apm", "framework": "newrelic", "tier": 3},
        "@splunk/otel":                     {"category": "apm", "framework": "splunk-otel", "tier": 3},
        # -- Logging --
        "winston":                          {"category": "logging", "framework": "winston", "tier": 1},
        "pino":                             {"category": "logging", "framework": "pino", "tier": 2},
        "bunyan":                           {"category": "logging", "framework": "bunyan", "tier": 2},
        "log4js":                           {"category": "logging", "framework": "log4js", "tier": 1},
        "morgan":                           {"category": "logging", "framework": "morgan", "tier": 1},
        # -- Metrics --
        "prom-client":                      {"category": "metrics", "framework": "prometheus", "tier": 3},
        "hot-shots":                        {"category": "metrics", "framework": "statsd", "tier": 2},
    },
    # ── Python ───────────────────────────────────────────────
    "python": {
        "opentelemetry-sdk":                {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "opentelemetry-api":                {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "opentelemetry-instrumentation-flask":  {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "opentelemetry-instrumentation-django": {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "opentelemetry-instrumentation-fastapi": {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "opentelemetry-instrumentation-requests": {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "opentelemetry-exporter-otlp":      {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "opencensus":                       {"category": "tracing", "framework": "opencensus", "tier": 2},
        "applicationinsights":              {"category": "apm", "framework": "appinsights", "tier": 3},
        "azure-monitor-opentelemetry":      {"category": "apm", "framework": "azure-monitor", "tier": 3},
        "ddtrace":                          {"category": "apm", "framework": "datadog", "tier": 3},
        "elastic-apm":                      {"category": "apm", "framework": "elastic", "tier": 3},
        "newrelic":                         {"category": "apm", "framework": "newrelic", "tier": 3},
        "structlog":                        {"category": "logging", "framework": "structlog", "tier": 2},
        "loguru":                           {"category": "logging", "framework": "loguru", "tier": 1},
        "python-json-logger":              {"category": "logging", "framework": "json-logger", "tier": 2},
        "prometheus-client":               {"category": "metrics", "framework": "prometheus", "tier": 3},
        "statsd":                          {"category": "metrics", "framework": "statsd", "tier": 2},
    },
    # ── Java (Maven artifact ids) ────────────────────────────
    "maven": {
        "opentelemetry-api":                {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "opentelemetry-sdk":                {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "opentelemetry-exporter-otlp":      {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "micrometer-core":                  {"category": "metrics", "framework": "micrometer", "tier": 3},
        "micrometer-registry-prometheus":   {"category": "metrics", "framework": "micrometer", "tier": 3},
        "applicationinsights-web":          {"category": "apm", "framework": "appinsights", "tier": 3},
        "applicationinsights-core":         {"category": "apm", "framework": "appinsights", "tier": 3},
        "dd-trace-api":                     {"category": "apm", "framework": "datadog", "tier": 3},
        "elastic-apm-agent":                {"category": "apm", "framework": "elastic", "tier": 3},
        "newrelic-api":                     {"category": "apm", "framework": "newrelic", "tier": 3},
        "slf4j-api":                        {"category": "logging", "framework": "slf4j", "tier": 1},
        "logback-classic":                  {"category": "logging", "framework": "logback", "tier": 1},
        "log4j-core":                       {"category": "logging", "framework": "log4j2", "tier": 1},
        "log4j-api":                        {"category": "logging", "framework": "log4j2", "tier": 1},
        "logstash-logback-encoder":         {"category": "logging", "framework": "logstash-logback", "tier": 2},
        "spring-boot-starter-actuator":     {"category": "health_check", "framework": "spring-actuator", "tier": 2},
        "zipkin-reporter":                  {"category": "tracing", "framework": "zipkin", "tier": 3},
        "jaeger-client":                    {"category": "tracing", "framework": "jaeger", "tier": 3},
    },
    "gradle": {},  # same as maven; engine merges
    # ── .NET (NuGet package ids) ─────────────────────────────
    "dotnet": {
        "OpenTelemetry":                         {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "OpenTelemetry.Api":                     {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "OpenTelemetry.Extensions.Hosting":      {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "OpenTelemetry.Instrumentation.AspNetCore": {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "OpenTelemetry.Instrumentation.Http":    {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "OpenTelemetry.Instrumentation.SqlClient": {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "OpenTelemetry.Exporter.OpenTelemetryProtocol": {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "Microsoft.ApplicationInsights":         {"category": "apm", "framework": "appinsights", "tier": 3},
        "Microsoft.ApplicationInsights.AspNetCore": {"category": "apm", "framework": "appinsights", "tier": 3},
        "Azure.Monitor.OpenTelemetry.AspNetCore": {"category": "apm", "framework": "azure-monitor", "tier": 3},
        "Azure.Monitor.OpenTelemetry.Exporter":  {"category": "apm", "framework": "azure-monitor", "tier": 3},
        "Serilog":                               {"category": "logging", "framework": "serilog", "tier": 2},
        "Serilog.AspNetCore":                    {"category": "logging", "framework": "serilog", "tier": 2},
        "Serilog.Sinks.Seq":                     {"category": "logging", "framework": "serilog", "tier": 2},
        "Serilog.Sinks.Splunk":                  {"category": "logging", "framework": "serilog", "tier": 2},
        "NLog":                                  {"category": "logging", "framework": "nlog", "tier": 1},
        "NLog.Web.AspNetCore":                   {"category": "logging", "framework": "nlog", "tier": 1},
        "Microsoft.Extensions.Logging":          {"category": "logging", "framework": "ms-logging", "tier": 1},
        "App.Metrics":                           {"category": "metrics", "framework": "app-metrics", "tier": 2},
        "prometheus-net":                        {"category": "metrics", "framework": "prometheus", "tier": 3},
        "AspNetCore.HealthChecks.UI":            {"category": "health_check", "framework": "healthchecks", "tier": 2},
        "Microsoft.Extensions.Diagnostics.HealthChecks": {"category": "health_check", "framework": "healthchecks", "tier": 2},
        "Elastic.Apm.NetCoreAll":                {"category": "apm", "framework": "elastic", "tier": 3},
        "Datadog.Trace":                         {"category": "apm", "framework": "datadog", "tier": 3},
        "NewRelic.Agent.Api":                    {"category": "apm", "framework": "newrelic", "tier": 3},
    },
    # ── Go (module paths) ───────────────────────────────────
    "go": {
        "go.opentelemetry.io/otel":              {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "go.opentelemetry.io/otel/trace":        {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "go.opentelemetry.io/otel/metric":       {"category": "metrics", "framework": "opentelemetry", "tier": 4},
        "go.opentelemetry.io/otel/exporters/otlp": {"category": "tracing", "framework": "opentelemetry", "tier": 3},
        "go.uber.org/zap":                       {"category": "logging", "framework": "zap", "tier": 2},
        "github.com/sirupsen/logrus":            {"category": "logging", "framework": "logrus", "tier": 1},
        "github.com/rs/zerolog":                 {"category": "logging", "framework": "zerolog", "tier": 2},
        "github.com/prometheus/client_golang":   {"category": "metrics", "framework": "prometheus", "tier": 3},
        "gopkg.in/DataDog/dd-trace-go.v1":       {"category": "apm", "framework": "datadog", "tier": 3},
        "github.com/newrelic/go-agent":          {"category": "apm", "framework": "newrelic", "tier": 3},
    },
}

# Gradle uses same dependency names as Maven
OBSERVABILITY_DEPS["gradle"] = dict(OBSERVABILITY_DEPS["maven"])

# =====================================================================
# 4.  CODE INSTRUMENTATION PATTERNS  – regex per language
#     Each entry: { "name": { "patterns": [...], "category": ..., "tier": ..., "framework": ... } }
# =====================================================================

INSTRUMENTATION_CODE_PATTERNS: dict[str, dict[str, dict]] = {
    # ── Python ───────────────────────────────────────────────
    "python": {
        "stdlib_logging": {
            "patterns": [
                r"logging\.getLogger",
                r"logger\.(info|debug|warning|error|critical|exception)\s*\(",
            ],
            "category": "logging", "tier": 1, "framework": "stdlib-logging",
        },
        "structlog_usage": {
            "patterns": [r"structlog\.get_logger", r"structlog\.configure"],
            "category": "logging", "tier": 2, "framework": "structlog",
        },
        "otel_tracing": {
            "patterns": [
                r"from\s+opentelemetry",
                r"tracer\.start_span\s*\(",
                r"tracer\.start_as_current_span\s*\(",
                r"trace\.get_tracer\s*\(",
            ],
            "category": "tracing", "tier": 3, "framework": "opentelemetry",
        },
        "otel_metrics": {
            "patterns": [
                r"meter\.create_counter",
                r"meter\.create_histogram",
                r"meter\.create_up_down_counter",
                r"metrics\.get_meter",
            ],
            "category": "metrics", "tier": 4, "framework": "opentelemetry",
        },
        "appinsights": {
            "patterns": [r"TelemetryClient\s*\(", r"applicationinsights"],
            "category": "apm", "tier": 3, "framework": "appinsights",
        },
        "ddtrace": {
            "patterns": [r"from\s+ddtrace", r"@tracer\.wrap", r"ddtrace\.patch"],
            "category": "apm", "tier": 3, "framework": "datadog",
        },
        "prometheus": {
            "patterns": [
                r"prometheus_client",
                r"Counter\s*\(",
                r"Gauge\s*\(",
                r"Histogram\s*\(",
                r"Summary\s*\(",
            ],
            "category": "metrics", "tier": 3, "framework": "prometheus",
        },
    },

    # ── Java / Kotlin ────────────────────────────────────────
    "java": {
        "slf4j_logging": {
            "patterns": [
                r"LoggerFactory\.getLogger",
                r"private\s+static\s+final\s+Logger",
                r"log\.(info|debug|warn|error|trace)\s*\(",
            ],
            "category": "logging", "tier": 1, "framework": "slf4j",
        },
        "logstash_encoder": {
            "patterns": [r"LogstashEncoder", r"net\.logstash\.logback"],
            "category": "logging", "tier": 2, "framework": "logstash-logback",
        },
        "otel_tracing": {
            "patterns": [
                r"import\s+io\.opentelemetry",
                r"Tracer\s+tracer",
                r"Span\.current\(\)",
                r"tracer\.spanBuilder",
                r"GlobalOpenTelemetry",
            ],
            "category": "tracing", "tier": 3, "framework": "opentelemetry",
        },
        "micrometer": {
            "patterns": [
                r"MeterRegistry",
                r"Counter\.builder",
                r"Timer\.builder",
                r"Gauge\.builder",
            ],
            "category": "metrics", "tier": 3, "framework": "micrometer",
        },
        "spring_actuator": {
            "patterns": [
                r"@Endpoint",
                r"@ReadOperation",
                r"HealthIndicator",
                r"management\.endpoints",
            ],
            "category": "health_check", "tier": 2, "framework": "spring-actuator",
        },
        "appinsights": {
            "patterns": [r"TelemetryClient", r"com\.microsoft\.applicationinsights"],
            "category": "apm", "tier": 3, "framework": "appinsights",
        },
    },
    "kotlin": {},  # engine merges java patterns

    # ── C# / .NET ────────────────────────────────────────────
    "csharp": {
        "ilogger": {
            "patterns": [
                r"ILogger<",
                r"ILoggerFactory",
                r"_logger\.(Log|Info|Debug|Warn|Error|Critical)",
                r"LogInformation\s*\(",
                r"LogError\s*\(",
                r"LogWarning\s*\(",
            ],
            "category": "logging", "tier": 1, "framework": "ms-logging",
        },
        "serilog": {
            "patterns": [
                r"Log\.(Information|Debug|Warning|Error|Fatal)\s*\(",
                r"UseSerilog",
                r"new\s+LoggerConfiguration\s*\(",
            ],
            "category": "logging", "tier": 2, "framework": "serilog",
        },
        "otel_tracing": {
            "patterns": [
                r"ActivitySource",
                r"Activity\.Current",
                r"AddOpenTelemetry",
                r"using\s+System\.Diagnostics;",
                r"\.StartActivity\s*\(",
            ],
            "category": "tracing", "tier": 3, "framework": "opentelemetry",
        },
        "appinsights": {
            "patterns": [
                r"TelemetryClient",
                r"AddApplicationInsightsTelemetry",
                r"TelemetryConfiguration",
            ],
            "category": "apm", "tier": 3, "framework": "appinsights",
        },
        "health_checks": {
            "patterns": [
                r"IHealthCheck",
                r"AddHealthChecks",
                r"MapHealthChecks",
                r"HealthCheckResult",
            ],
            "category": "health_check", "tier": 2, "framework": "healthchecks",
        },
        "prometheus": {
            "patterns": [r"UseHttpMetrics", r"Metrics\.CreateCounter", r"prometheus-net"],
            "category": "metrics", "tier": 3, "framework": "prometheus",
        },
    },

    # ── JavaScript / TypeScript ──────────────────────────────
    "javascript": {
        "winston_logging": {
            "patterns": [
                r"require\s*\(\s*['\"]winston['\"]\s*\)",
                r"import.*from\s+['\"]winston['\"]",
                r"createLogger\s*\(",
                r"winston\.format",
            ],
            "category": "logging", "tier": 1, "framework": "winston",
        },
        "pino_logging": {
            "patterns": [
                r"require\s*\(\s*['\"]pino['\"]\s*\)",
                r"import.*from\s+['\"]pino['\"]",
            ],
            "category": "logging", "tier": 2, "framework": "pino",
        },
        "otel_tracing": {
            "patterns": [
                r"@opentelemetry",
                r"tracer\.startSpan\s*\(",
                r"tracer\.startActiveSpan\s*\(",
                r"trace\.getTracer\s*\(",
                r"NodeTracerProvider",
            ],
            "category": "tracing", "tier": 3, "framework": "opentelemetry",
        },
        "otel_metrics": {
            "patterns": [
                r"meter\.createCounter",
                r"meter\.createHistogram",
                r"MeterProvider",
            ],
            "category": "metrics", "tier": 4, "framework": "opentelemetry",
        },
        "appinsights": {
            "patterns": [
                r"require\s*\(\s*['\"]applicationinsights['\"]\s*\)",
                r"import.*applicationinsights",
                r"appInsights\.setup",
            ],
            "category": "apm", "tier": 3, "framework": "appinsights",
        },
        "dd_trace": {
            "patterns": [
                r"require\s*\(\s*['\"]dd-trace['\"]\s*\)",
                r"import.*dd-trace",
                r"tracer\.init\s*\(",
            ],
            "category": "apm", "tier": 3, "framework": "datadog",
        },
        "prom_client": {
            "patterns": [
                r"require\s*\(\s*['\"]prom-client['\"]\s*\)",
                r"import.*from\s+['\"]prom-client['\"]",
                r"new\s+client\.Counter",
                r"new\s+client\.Histogram",
            ],
            "category": "metrics", "tier": 3, "framework": "prometheus",
        },
    },
    "typescript": {},  # engine merges javascript patterns

    # ── Go ───────────────────────────────────────────────────
    "go": {
        "stdlib_log": {
            "patterns": [r"log\.(Print|Fatal|Panic)\w*\s*\("],
            "category": "logging", "tier": 0, "framework": "stdlib-log",
        },
        "zap_logging": {
            "patterns": [
                r"zap\.(New|L)\w*\s*\(",
                r"zap\.String\s*\(",
                r"logger\.(Info|Debug|Warn|Error)\s*\(",
            ],
            "category": "logging", "tier": 2, "framework": "zap",
        },
        "zerolog_logging": {
            "patterns": [r"zerolog", r"log\.(Info|Debug|Warn|Error)\(\)\."],
            "category": "logging", "tier": 2, "framework": "zerolog",
        },
        "otel_tracing": {
            "patterns": [
                r"go\.opentelemetry\.io/otel",
                r"otel\.Tracer\s*\(",
                r"tracer\.Start\s*\(",
                r"span\.End\s*\(",
            ],
            "category": "tracing", "tier": 3, "framework": "opentelemetry",
        },
        "prometheus": {
            "patterns": [
                r"prometheus\.NewCounterVec",
                r"prometheus\.NewHistogramVec",
                r"prometheus\.MustRegister",
                r"promhttp\.Handler",
            ],
            "category": "metrics", "tier": 3, "framework": "prometheus",
        },
    },
}

# Merge aliases
INSTRUMENTATION_CODE_PATTERNS["kotlin"] = dict(INSTRUMENTATION_CODE_PATTERNS["java"])
INSTRUMENTATION_CODE_PATTERNS["typescript"] = dict(INSTRUMENTATION_CODE_PATTERNS["javascript"])
INSTRUMENTATION_CODE_PATTERNS["fsharp"] = dict(INSTRUMENTATION_CODE_PATTERNS["csharp"])

# =====================================================================
# 5.  BOUNDARY POINT PATTERNS  – where instrumentation SHOULD exist
# =====================================================================

BOUNDARY_PATTERNS: dict[str, dict[str, dict]] = {
    "python": {
        "http_handler": {
            "patterns": [
                r"@app\.route\s*\(",
                r"@api_view\s*\(",
                r"class\s+\w+\(.*APIView\)",
                r"class\s+\w+\(.*ViewSet\)",
                r"@router\.(get|post|put|delete|patch)\s*\(",
                r"@app\.(get|post|put|delete|patch)\s*\(",
            ],
            "type": "http_handler",
        },
        "db_access": {
            "patterns": [
                r"cursor\.execute\s*\(",
                r"session\.(query|execute|add|delete|commit)",
                r"\.objects\.(filter|get|create|all|exclude)\s*\(",
            ],
            "type": "db_access",
        },
        "http_client": {
            "patterns": [
                r"requests\.(get|post|put|delete|patch)\s*\(",
                r"httpx\.(get|post|put|delete|patch|AsyncClient)",
                r"aiohttp\.ClientSession",
                r"urllib\.request\.urlopen",
            ],
            "type": "http_client",
        },
        "message_queue": {
            "patterns": [
                r"KafkaConsumer|KafkaProducer",
                r"pika\.BlockingConnection",
                r"celery.*\.task",
                r"@app\.task",
                r"boto3.*\.client\s*\(\s*['\"]sqs['\"]",
                r"ServiceBusClient",
            ],
            "type": "message_queue",
        },
        "cache": {
            "patterns": [
                r"redis\.Redis\s*\(",
                r"\.cache\.(get|set|delete)\s*\(",
                r"memcache",
            ],
            "type": "cache",
        },
    },
    "java": {
        "http_handler": {
            "patterns": [
                r"@(Get|Post|Put|Delete|Patch|Request)Mapping",
                r"@(Controller|RestController)",
                r"@Path\s*\(",
                r"@(GET|POST|PUT|DELETE|PATCH)\s*$",
            ],
            "type": "http_handler",
        },
        "db_access": {
            "patterns": [
                r"@Repository",
                r"extends\s+(JpaRepository|CrudRepository)",
                r"jdbcTemplate\.(query|update|execute)",
                r"entityManager\.(find|persist|merge|createQuery)",
                r"PreparedStatement",
            ],
            "type": "db_access",
        },
        "http_client": {
            "patterns": [
                r"RestTemplate\.(get|post|put|delete|exchange)",
                r"WebClient\.(get|post|put|delete)",
                r"HttpClient\.new",
                r"OkHttpClient",
            ],
            "type": "http_client",
        },
        "message_queue": {
            "patterns": [
                r"@KafkaListener",
                r"KafkaTemplate\.(send|sendDefault)",
                r"@RabbitListener",
                r"RabbitTemplate\.convertAndSend",
                r"@JmsListener",
            ],
            "type": "message_queue",
        },
    },
    "csharp": {
        "http_handler": {
            "patterns": [
                r"\[Http(Get|Post|Put|Delete|Patch)\]",
                r"\[ApiController\]",
                r":\s*ControllerBase\b",
                r":\s*Controller\b",
                r"app\.Map(Get|Post|Put|Delete|Patch)\s*\(",
            ],
            "type": "http_handler",
        },
        "db_access": {
            "patterns": [
                r":\s*DbContext\b",
                r"\.Set<\w+>\s*\(",
                r"\.SaveChangesAsync\s*\(",
                r"\.FromSqlRaw\s*\(",
                r"SqlCommand",
                r"IRepository<",
            ],
            "type": "db_access",
        },
        "http_client": {
            "patterns": [
                r"HttpClient\.(Get|Post|Put|Delete|Send)Async",
                r"IHttpClientFactory",
                r"new\s+HttpClient\s*\(",
            ],
            "type": "http_client",
        },
        "message_queue": {
            "patterns": [
                r"ServiceBusProcessor",
                r"ServiceBusSender",
                r"IConsumer<",
                r"IProducer<",
                r"EventHubProducerClient",
                r"EventProcessorClient",
            ],
            "type": "message_queue",
        },
    },
    "javascript": {
        "http_handler": {
            "patterns": [
                r"app\.(get|post|put|delete|patch|use)\s*\(",
                r"router\.(get|post|put|delete|patch)\s*\(",
                r"@(Get|Post|Put|Delete|Patch)\s*\(",
                r"server\.(route|register)\s*\(",
                r"export\s+(async\s+)?function\s+(GET|POST|PUT|DELETE|PATCH)\s*\(",
            ],
            "type": "http_handler",
        },
        "db_access": {
            "patterns": [
                r"mongoose\.model\s*\(",
                r"sequelize\.define\s*\(",
                r"prisma\.\w+\.(find|create|update|delete)",
                r"knex\s*\(",
                r"\.query\s*\(['\"]",
            ],
            "type": "db_access",
        },
        "http_client": {
            "patterns": [
                r"\bfetch\s*\(",
                r"axios\.(get|post|put|delete|patch|request)\s*\(",
                r"got\.(get|post|put|delete)\s*\(",
                r"superagent",
            ],
            "type": "http_client",
        },
        "message_queue": {
            "patterns": [
                r"kafkajs|KafkaClient|kafka\.consumer",
                r"amqplib|amqp\.connect",
                r"bullmq|Bull\s*\(",
                r"@azure/service-bus",
                r"sqs\.send|SQSClient",
            ],
            "type": "message_queue",
        },
    },
    "go": {
        "http_handler": {
            "patterns": [
                r"http\.HandleFunc\s*\(",
                r"mux\.(Handle|HandleFunc)\s*\(",
                r"func\s*\(\s*\w+\s+(http\.ResponseWriter|gin\.Context|\*fiber\.Ctx)",
                r"\.GET\s*\(|\.POST\s*\(|\.PUT\s*\(|\.DELETE\s*\(",
            ],
            "type": "http_handler",
        },
        "db_access": {
            "patterns": [
                r"sql\.Open\s*\(",
                r"db\.(Query|Exec|QueryRow)\s*\(",
                r"gorm\.Open\s*\(",
                r"\.Where\s*\(.*\.Find\s*\(",
            ],
            "type": "db_access",
        },
        "http_client": {
            "patterns": [
                r"http\.(Get|Post|Do|NewRequest)\s*\(",
                r"client\.(Get|Post|Do)\s*\(",
            ],
            "type": "http_client",
        },
        "message_queue": {
            "patterns": [
                r"sarama\.(NewConsumer|NewSyncProducer|NewAsyncProducer)",
                r"amqp\.Dial\s*\(",
                r"nats\.Connect\s*\(",
            ],
            "type": "message_queue",
        },
    },
}

BOUNDARY_PATTERNS["kotlin"] = dict(BOUNDARY_PATTERNS["java"])
BOUNDARY_PATTERNS["typescript"] = dict(BOUNDARY_PATTERNS["javascript"])
BOUNDARY_PATTERNS["fsharp"] = dict(BOUNDARY_PATTERNS["csharp"])

# =====================================================================
# 6.  ANTI-PATTERN DEFINITIONS
# =====================================================================

ANTI_PATTERNS: dict[str, dict[str, dict]] = {
    "python": {
        "swallowed_exception": {
            "patterns": [r"except\s*.*:\s*\n\s*(pass|\.\.\.)\s*$"],
            "severity": "high",
            "description": "Exception caught and silently ignored",
            "recommendation": "Log the exception or re-raise it",
            "multiline": True,
        },
        "bare_except": {
            "patterns": [r"except\s*:"],
            "severity": "medium",
            "description": "Bare except catches all exceptions including SystemExit",
            "recommendation": "Catch specific exception types",
        },
        "print_in_production": {
            "patterns": [r"^\s*print\s*\("],
            "severity": "low",
            "description": "print() used instead of logging framework",
            "recommendation": "Use logging.getLogger() for structured logging",
        },
        "log_string_concat": {
            "patterns": [r"logger?\.\w+\s*\(\s*[\"'].*[\"']\s*\+"],
            "severity": "medium",
            "description": "String concatenation in log statement",
            "recommendation": "Use parameterized logging: logger.info('msg %s', var)",
        },
        "sensitive_in_log": {
            "patterns": [
                r"log(ger)?\.\w+\s*\(.*\b(password|passwd|secret|token|api_key|apikey|ssn|credit_card)\b",
            ],
            "severity": "critical",
            "description": "Potentially sensitive data in log statement",
            "recommendation": "Never log credentials, tokens, or PII",
        },
    },
    "java": {
        "empty_catch": {
            "patterns": [r"catch\s*\([^)]+\)\s*\{\s*\}"],
            "severity": "high",
            "description": "Empty catch block swallows exception",
            "recommendation": "Log the exception or handle it",
        },
        "sysout_in_production": {
            "patterns": [r"System\.(out|err)\.(print|println)\s*\("],
            "severity": "medium",
            "description": "System.out/err used instead of logging framework",
            "recommendation": "Use SLF4J / Log4j2 for production logging",
        },
        "log_string_concat": {
            "patterns": [r"log\.\w+\s*\(\s*\".*\"\s*\+"],
            "severity": "medium",
            "description": "String concatenation in log statement",
            "recommendation": 'Use parameterized logging: log.info("msg {}", var)',
        },
        "exception_printstacktrace": {
            "patterns": [r"\.printStackTrace\s*\(\s*\)"],
            "severity": "medium",
            "description": "printStackTrace() bypasses logging framework",
            "recommendation": "Use logger.error(\"msg\", exception) instead",
        },
        "sensitive_in_log": {
            "patterns": [
                r"log\.\w+\s*\(.*\b(password|secret|token|apiKey|ssn|creditCard)\b",
            ],
            "severity": "critical",
            "description": "Potentially sensitive data in log statement",
            "recommendation": "Never log credentials, tokens, or PII",
        },
    },
    "csharp": {
        "empty_catch": {
            "patterns": [r"catch\s*(\([^)]*\))?\s*\{\s*\}"],
            "severity": "high",
            "description": "Empty catch block swallows exception",
            "recommendation": "Log the exception or handle it",
        },
        "console_writeline": {
            "patterns": [
                r"Console\.Write(Line)?\s*\(",
                r"Debug\.WriteLine\s*\(",
            ],
            "severity": "low",
            "description": "Console/Debug output used instead of ILogger",
            "recommendation": "Use ILogger<T> for structured logging",
        },
        "sensitive_in_log": {
            "patterns": [
                r"_?logger?\.\w+\s*\(.*\b(password|secret|token|apiKey|ssn|creditCard)\b",
            ],
            "severity": "critical",
            "description": "Potentially sensitive data in log statement",
            "recommendation": "Never log credentials, tokens, or PII",
        },
    },
    "javascript": {
        "console_log": {
            "patterns": [
                r"console\.(log|debug|info|warn|error)\s*\(",
            ],
            "severity": "low",
            "description": "console.log used instead of logging framework",
            "recommendation": "Use winston/pino for structured, level-based logging",
        },
        "empty_catch": {
            "patterns": [r"catch\s*\([^)]*\)\s*\{\s*\}"],
            "severity": "high",
            "description": "Empty catch block swallows exception",
            "recommendation": "Log the error or re-throw",
        },
        "sensitive_in_log": {
            "patterns": [
                r"(console|logger?)\.\w+\s*\(.*\b(password|secret|token|apiKey|ssn|creditCard)\b",
            ],
            "severity": "critical",
            "description": "Potentially sensitive data in log statement",
            "recommendation": "Never log credentials, tokens, or PII",
        },
    },
    "go": {
        "log_fatal": {
            "patterns": [r"log\.Fatal\w*\s*\("],
            "severity": "medium",
            "description": "log.Fatal calls os.Exit, bypasses deferred cleanup",
            "recommendation": "Return errors instead; let main() decide on exit",
        },
        "ignored_error": {
            "patterns": [r"\w+,\s*_\s*:?=\s*\w+\.\w+\s*\("],
            "severity": "high",
            "description": "Error return value explicitly discarded",
            "recommendation": "Handle or propagate the error",
        },
        "fmt_println": {
            "patterns": [r"fmt\.Print(ln|f)?\s*\("],
            "severity": "low",
            "description": "fmt.Print used instead of structured logger",
            "recommendation": "Use zap/zerolog for structured logging",
        },
    },
}

ANTI_PATTERNS["kotlin"] = dict(ANTI_PATTERNS["java"])
ANTI_PATTERNS["typescript"] = dict(ANTI_PATTERNS["javascript"])
ANTI_PATTERNS["fsharp"] = dict(ANTI_PATTERNS["csharp"])

# =====================================================================
# 7.  SINK / DESTINATION PATTERNS  – found in config files
# =====================================================================

SINK_PATTERNS: dict[str, list[str]] = {
    "splunk":           [r"splunk", r"hec[_-]token", r"hec[_-]endpoint", r"splunk-hec"],
    "dynatrace":        [r"dynatrace", r"dt[_-]api[_-]token", r"DYNATRACE_"],
    "datadog":          [r"datadog", r"DD_AGENT_HOST", r"DD_API_KEY", r"dd-agent"],
    "elk":              [r"elasticsearch", r"logstash", r"kibana", r"ELASTIC_APM"],
    "appinsights":      [r"APPINSIGHTS_INSTRUMENTATIONKEY", r"APPLICATIONINSIGHTS_CONNECTION_STRING",
                         r"ApplicationInsights", r"InstrumentationKey"],
    "azure_monitor":    [r"AZURE_MONITOR", r"AzureMonitor", r"azure[_-]monitor"],
    "otlp":             [r"OTEL_EXPORTER_OTLP", r"otlp[_-]endpoint", r"otel-collector",
                         r"opentelemetry-collector"],
    "cloudwatch":       [r"cloudwatch", r"CloudWatch", r"AWS_CLOUDWATCH"],
    "newrelic":         [r"NEW_RELIC_LICENSE_KEY", r"newrelic", r"new-relic"],
    "prometheus":       [r"/metrics", r"prometheus", r"PrometheusMeterRegistry"],
    "grafana":          [r"grafana", r"GRAFANA_", r"loki"],
    "seq":              [r"seq[_-]url", r"Seq\s*\(", r"WriteTo\.Seq"],
    "jaeger":           [r"JAEGER_ENDPOINT", r"jaeger", r"JaegerExporter"],
    "zipkin":           [r"ZIPKIN_ENDPOINT", r"zipkin"],
    "gcp_ops":          [r"google[_-]cloud[_-]logging", r"stackdriver", r"GOOGLE_CLOUD_PROJECT"],
}

# =====================================================================
# 8.  FILE PRIORITISATION  – which files to fetch first
# =====================================================================

# Manifest files – always fetch (detect stack & deps)
MANIFEST_FILES: set[str] = {
    "package.json", "package-lock.json", "yarn.lock",
    "pom.xml", "build.gradle", "build.gradle.kts",
    "requirements.txt", "pyproject.toml", "Pipfile", "setup.py", "setup.cfg",
    "go.mod", "go.sum",
    "Gemfile", "Cargo.toml", "composer.json",
    "global.json", "Directory.Build.props",
}

MANIFEST_EXTENSIONS: set[str] = {".csproj", ".fsproj", ".sln"}

# Config files – always fetch (detect sinks & settings)
CONFIG_FILES: set[str] = {
    "appsettings.json", "appsettings.Development.json", "appsettings.Production.json",
    "application.yml", "application.yaml", "application.properties",
    "application-prod.yml", "application-prod.yaml",
    "log4j.xml", "log4j.properties", "log4j2.xml", "log4j2.yaml",
    "logback.xml", "logback-spring.xml",
    "logging.conf", "logging.yaml", "logging.ini",
    "nlog.config",
    "docker-compose.yml", "docker-compose.yaml",
    "Dockerfile",
    "prometheus.yml", "prometheus.yaml",
    "otel-collector-config.yaml", "otel-collector.yaml",
    ".env", ".env.production", ".env.example",
    "web.config",
}

CONFIG_EXTENSIONS: set[str] = {".tf", ".bicep"}

# Path segments that indicate entry-point / boundary files
PRIORITY_PATH_SEGMENTS: list[str] = [
    "controller", "controllers",
    "handler", "handlers",
    "route", "routes",
    "middleware", "middlewares",
    "api",
    "endpoint", "endpoints",
    "service", "services",
    "repository", "repositories",
    "consumer", "consumers",
    "producer", "producers",
    "worker", "workers",
    "job", "jobs",
    "startup", "program",
    "cmd",
]

ENTRY_POINT_FILES: set[str] = {
    "main.py", "app.py", "wsgi.py", "asgi.py", "manage.py",
    "Application.java", "Main.java",
    "Program.cs", "Startup.cs",
    "index.js", "index.ts", "server.js", "server.ts",
    "app.js", "app.ts", "main.js", "main.ts",
    "main.go",
}

# Path patterns for test files (excluded from anti-pattern detection)
TEST_PATH_INDICATORS: list[str] = [
    "/test/", "/tests/", "/__tests__/",
    "/spec/", "/specs/",
    "/test_", "/_test.", ".test.", ".spec.",
    "Test.java", "Tests.cs", "_test.go", "_test.py",
]

SOURCE_EXTENSIONS: set[str] = {
    ".py", ".java", ".kt", ".cs", ".fs",
    ".js", ".ts", ".jsx", ".tsx",
    ".go", ".rb", ".rs", ".php",
}
