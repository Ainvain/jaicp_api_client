"""Базовые проверки пакета: импорт и версия."""

from jaicp_api_client import __version__


def test_version_is_exposed() -> None:
    assert __version__


def test_version_module_matches_package() -> None:
    from jaicp_api_client import version

    assert version.__version__ == __version__


def test_core_public_api_is_exported() -> None:
    import jaicp_api_client as pkg

    expected = {
        "JaicpConfig",
        "HttpTransport",
        "Auth",
        "BearerAuth",
        "WebSessionAuth",
        "JaicpError",
        "ConfigurationError",
        "TransportError",
        "ApiError",
        "AuthenticationError",
        "NotFoundError",
        "RateLimitError",
        "ServerError",
        "ResponseDecodeError",
        "mask_url",
    }
    assert expected <= set(pkg.__all__)
    for name in expected:
        assert hasattr(pkg, name), name


def test_package_logger_has_null_handler() -> None:
    import logging

    logger = logging.getLogger("jaicp_api_client")
    assert any(isinstance(handler, logging.NullHandler) for handler in logger.handlers)


def test_r1_public_api_is_exported() -> None:
    import jaicp_api_client as pkg

    expected = {
        "PublicClient",
        "ProjectService",
        "ChannelService",
        "Secret",
        "ModelDecodeError",
        "Project",
        "ProjectList",
        "ProjectCreate",
        "ProjectUpdate",
        "Pagination",
        "Channel",
        "ChannelList",
        "ChannelCreate",
        "ChannelUpdate",
        "RepositoryReference",
        "ProjectSortField",
        "KNOWN_CHANNEL_TYPES",
        "REPOSITORY_AUTH_TYPES",
        "BOT_CHANNELS_TYPES",
        "CALLS_BOT_CHANNEL_TYPES",
        "CLASSIFICATION_ALGORITHMS",
        "PROJECT_CATEGORIES",
        "ENVIRONMENTS",
        "LOCALES",
        "PROJECT_WARNINGS",
    }
    assert expected <= set(pkg.__all__)
    for name in expected:
        assert hasattr(pkg, name), name
    assert {"Project", "Channel"} <= set(pkg.models.__all__)
    assert {"ProjectService", "ChannelService"} <= set(pkg.services.__all__)


def test_r2_web_api_is_exported() -> None:
    import jaicp_api_client as pkg

    expected = {
        "WebClient",
        "EnvVarsService",
        "SecretsService",
        "ProjectBackupService",
        "EnvVar",
        "SecretMetadata",
        "AccountResolver",
    }
    assert expected <= set(pkg.__all__)
    for name in expected:
        assert hasattr(pkg, name), name
    assert "parse_list_into" not in pkg.__all__
    assert hasattr(pkg, "web")


def test_r3_public_api_is_exported() -> None:
    import jaicp_api_client as pkg

    expected = {
        "NlpDirectClient",
        "IntentsService",
        "EntitiesService",
        "TrainingService",
        "InferenceService",
        "SpellerService",
        "NlpProjectService",
        "NlpTokenService",
        "NlpTrainingError",
        "Intent",
        "IntentCreate",
        "IntentUpdate",
        "IntentSummary",
        "IntentSearchCriteria",
        "IntentRecursiveUpdateResult",
        "EntityRecordInput",
        "EntityRecord",
        "EntityRecordsPage",
        "NamedEntity",
        "NamedEntityCreate",
        "NamedEntityUpdate",
        "TrainingStatus",
        "InferenceRequest",
        "InferenceResponse",
        "InferenceMultipleRequest",
        "AnalyzeRequest",
        "AnalyzeResponse",
        "SpellerEntry",
        "NluProjectData",
        "TRAINING_STATUSES",
        "NAMED_ENTITY_TYPES",
        "NAMED_ENTITY_RECORD_TYPES",
        "INTENT_IMPORT_STRATEGIES",
    }
    assert expected <= set(pkg.__all__)
    for name in expected:
        assert hasattr(pkg, name), name
    assert expected <= set(pkg.nlp.__all__) | {"NlpTokenService"}
    assert "NlpTokenService" in pkg.web.__all__
    assert {
        "TRAINING_STATUSES",
        "NAMED_ENTITY_TYPES",
        "NAMED_ENTITY_RECORD_TYPES",
        "INTENT_IMPORT_STRATEGIES",
    } <= set(pkg.models.__all__)


def test_r4_public_api_is_exported() -> None:
    import jaicp_api_client as pkg

    expected = {
        "AsyncEventService",
        "DeployService",
        "DeployRequest",
        "DeployHandle",
        "DeploymentResult",
        "AsyncEvent",
        "DeploySyntaxIssue",
        "DeployTestError",
        "DeployError",
        "DeploySyntaxError",
        "DeployTestsFailedError",
        "DeployPlatformError",
        "DeployTimeoutError",
        "ContentTree",
        "ContentFileInfo",
        "ContentFile",
        "ProjectContentService",
    }
    assert expected <= set(pkg.__all__)
    for name in expected:
        assert hasattr(pkg, name), name

    models_expected = {
        "DeployRequest",
        "DeployHandle",
        "DeploymentResult",
        "AsyncEvent",
        "DeploySyntaxIssue",
        "DeployTestError",
    }
    assert models_expected <= set(pkg.models.__all__)
    services_expected = {"AsyncEventService", "DeployService"}
    assert services_expected <= set(pkg.services.__all__)
    web_expected = {
        "ContentTree",
        "ContentFileInfo",
        "ContentFile",
        "ProjectContentService",
    }
    assert web_expected <= set(pkg.web.__all__)


def test_r5_public_api_is_exported() -> None:
    import jaicp_api_client as pkg

    expected = {
        "ServerLogsService",
        "ServerLogIterator",
        "ServerLogStream",
        "ServerLogEntry",
    }
    assert expected <= set(pkg.__all__)
    for name in expected:
        assert hasattr(pkg, name), name
    assert expected <= set(pkg.web.__all__)
    assert "ServerLogBatch" not in pkg.__all__
    assert "ServerLogBatch" not in pkg.web.__all__


def test_r6_public_api_is_exported() -> None:
    import jaicp_api_client as pkg

    expected = {
        "TestWidgetService",
        "TestWidgetChat",
        "TestWidget",
        "TestWidgetMessage",
        "TestWidgetTimeoutError",
    }
    assert expected <= set(pkg.__all__)
    for name in expected:
        assert hasattr(pkg, name), name
    web_expected = {
        "TestWidgetService",
        "TestWidgetChat",
        "TestWidget",
        "TestWidgetMessage",
    }
    assert web_expected <= set(pkg.web.__all__)


def test_r7_public_api_is_exported() -> None:
    import jaicp_api_client as pkg
    from jaicp_api_client.validation import (
        build_report_file_url,
        validate_report_file_url,
    )

    expected = {
        "ReporterService",
        "ReportFilesService",
        "ReportFile",
        "ReportTable",
        "parse_report",
        "ReportError",
        "ReportGenerationError",
        "ReportPlatformError",
        "ReportTimeoutError",
        "ReportParseError",
        "ReportRequest",
        "ReportSettings",
        "DailyReportRequest",
        "ReportHandle",
        "ReportTask",
        "ReportTaskList",
        "TextFilter",
        "DateTimeRangeFilter",
        "NumericRangeFilter",
        "CheckboxFilter",
        "RadioFilter",
        "TreeFilter",
        "CustomFieldsInResponseFilter",
        "CompositeFilter",
        "CompositeOption",
        "AnalyticsFilter",
        "FilterInfo",
        "FilterSettings",
        "FilterOption",
        "ComparisonOption",
        "IntervalFilterOptions",
        "ClientInfo",
        "SessionInfo",
        "ExtendedMessage",
        "ClientExtendedInfo",
        "SessionsPage",
        "MessagesPage",
        "ClientsPage",
        "TimestampToValue",
        "StatsSeries",
        "ProjectUniqueClients",
        "AutomationReport",
        "SessionLabel",
        "MessageLabelGroup",
        "MessageLabel",
        "SessionLabelCreate",
        "MessageLabelCreate",
        "MessageLabelUpdate",
        "ScenarioExperimentBranch",
        "ScenarioExperimentCreate",
        "ScenarioExperiment",
        "ExperimentJoinedSessions",
        "ANALYTICS_SECTIONS",
        "REPORT_FILTER_KEYS",
        "REPORT_FILE_TYPES",
        "REPORT_TASK_STATUSES",
        "INTERVAL_TYPES",
        "TRANSFER_TO_OPERATOR_METHODS",
        "TRANSFER_TO_OPERATOR_OPTIONS",
        "AUTOMATION_STATUS_OPTIONS",
    }
    assert expected <= set(pkg.__all__)
    for name in expected:
        assert hasattr(pkg, name), name
    assert {"ReporterService"} <= set(pkg.services.__all__)
    assert {"ReportFile", "ReportFilesService"} <= set(pkg.web.__all__)
    assert "ReporterService" not in pkg.web.__all__
    assert validate_report_file_url("/api/reporter/accounts/1/reports/tasks/t/download")
    assert build_report_file_url(1, "t")
    assert {
        "ReportRequest",
        "ReportTask",
        "TextFilter",
        "FilterInfo",
        "AutomationReport",
        "ScenarioExperiment",
    } <= set(pkg.models.__all__)


def test_r8_public_api_is_exported() -> None:
    import jaicp_api_client as pkg

    expected = {"Account", "AccountRef", "AccountService", "AccountSwitchError"}
    assert expected <= set(pkg.__all__)
    assert expected <= set(pkg.web.__all__)
    for name in expected:
        assert hasattr(pkg, name), name
        assert hasattr(pkg.web, name), name


def test_r9_public_api_is_exported() -> None:
    import jaicp_api_client as pkg

    models = {
        "ChatClientInfo",
        "ChatResponse",
        "ChatResponseData",
        "ChatRequest",
        "ChatQuestion",
        "ChatEvent",
        "ChatEventsPage",
        "ChatHistoryMessage",
        "ChatHistoryPage",
        "ChatState",
    }
    errors = {
        "ChatError",
        "ChatChannelNotFoundError",
        "ChatStateNotFoundError",
        "ChatValidationError",
        "ChatPlatformError",
    }
    expected = models | errors | {"ChatClient"}
    assert expected <= set(pkg.__all__)
    for name in expected:
        assert hasattr(pkg, name), name
    assert models <= set(pkg.models.__all__)
    assert "parse_chat_state" in pkg.models.__all__
    assert {"ChatClient"} <= set(pkg.chat.__all__)
    assert pkg.ChatClient is pkg.chat.ChatClient
