"""Fixtures for playground experiment integration tests."""

from __future__ import annotations

from collections.abc import AsyncIterator
from secrets import token_hex
from typing import Any, Iterator, Mapping, NamedTuple, cast

import httpx2
import pytest
import pytest_asyncio

from tests.integration._helpers import _AppInfo, _server
from tests.integration._mock_llm_server import _MockLLMServer

# =============================================================================
# GraphQL Queries/Mutations
# =============================================================================

CREATE_CUSTOM_PROVIDER = """
mutation CreateCustomProvider($input: CreateGenerativeModelCustomProviderMutationInput!) {
    createGenerativeModelCustomProvider(input: $input) {
        provider {
            id
            name
        }
    }
}
"""

CREATE_DATASET = """
mutation CreateDataset($input: CreateDatasetInput!) {
    createDataset(input: $input) {
        dataset {
            id
            name
        }
    }
}
"""

ADD_EXAMPLES_TO_DATASET = """
mutation AddExamplesToDataset($input: AddExamplesToDatasetInput!) {
    addExamplesToDataset(input: $input) {
        dataset {
            id
            exampleCount
        }
    }
}
"""

CREATE_DATASET_LLM_EVALUATOR = """
mutation CreateDatasetLlmEvaluator($input: CreateDatasetLLMEvaluatorInput!) {
    createDatasetLlmEvaluator(input: $input) {
        evaluator {
            id
            name
        }
    }
}
"""

DELETE_DATASET = """
mutation DeleteDataset($input: DeleteDatasetInput!) {
    deleteDataset(input: $input) {
        dataset {
            id
        }
    }
}
"""

DELETE_CUSTOM_PROVIDER = """
mutation DeleteCustomProvider($input: DeleteGenerativeModelCustomProviderMutationInput!) {
    deleteGenerativeModelCustomProvider(input: $input) {
        id
    }
}
"""

DELETE_DATASET_EVALUATORS = """
mutation DeleteDatasetEvaluators($input: DeleteDatasetEvaluatorsInput!) {
    deleteDatasetEvaluators(input: $input) {
        datasetEvaluatorIds
    }
}
"""


# =============================================================================
# Helper Functions
# =============================================================================


async def _gql(
    client: httpx2.AsyncClient,
    query: str,
    variables: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute a GraphQL query/mutation."""
    response = await client.post(
        "/graphql",
        json={"query": query, "variables": variables or {}},
    )
    response.raise_for_status()
    data: dict[str, Any] = response.json()
    if errors := data.get("errors"):
        raise AssertionError(f"GraphQL errors: {errors}")
    return cast(dict[str, Any], data["data"])


# =============================================================================
# Data Classes
# =============================================================================


class CustomProviders(NamedTuple):
    """Container for custom provider IDs."""

    openai: str
    openai_responses: str
    anthropic: str
    google_genai: str
    bedrock: str


class DatasetEvaluatorRef(NamedTuple):
    """ID and binding name of a dataset evaluator."""

    id: str
    name: str


class DatasetEvaluators(NamedTuple):
    """Container for dataset evaluators."""

    openai: DatasetEvaluatorRef
    openai_responses: DatasetEvaluatorRef
    anthropic: DatasetEvaluatorRef
    google_genai: DatasetEvaluatorRef
    bedrock: DatasetEvaluatorRef


# =============================================================================
# Basic Fixtures
# =============================================================================


@pytest.fixture(scope="package")
def _env(
    _env_ports: Mapping[str, str],
    _env_database: Mapping[str, str],
) -> dict[str, str]:
    """Combine all environment variable configurations for testing."""
    return {
        **_env_ports,
        **_env_database,
    }


@pytest.fixture(scope="package")
def _app(
    _env: dict[str, str],
) -> Iterator[_AppInfo]:
    with _server(_AppInfo(_env)) as app:
        yield app


@pytest.fixture(scope="package")
def _mock_llm_server(_ports: Iterator[int]) -> Iterator[_MockLLMServer]:
    """Start a mock LLM server for testing."""
    port = next(_ports)
    with _MockLLMServer(port=port) as server:
        yield server


# =============================================================================
# Custom Provider Fixtures
# =============================================================================


@pytest_asyncio.fixture(scope="function")
async def _custom_providers(
    _app: _AppInfo,
    _mock_llm_server: _MockLLMServer,
) -> AsyncIterator[CustomProviders]:
    """Create custom providers for all supported LLM providers."""
    suffix = token_hex(8)
    providers: CustomProviders | None = None

    async with httpx2.AsyncClient(base_url=_app.base_url) as client:
        # Create OpenAI provider
        openai_data = await _gql(
            client,
            CREATE_CUSTOM_PROVIDER,
            {
                "input": {
                    "name": f"Test OpenAI Provider {suffix}",
                    "description": "OpenAI provider pointing to mock server",
                    "provider": "openai",
                    "clientConfig": {
                        "openai": {
                            "openaiAuthenticationMethod": {"apiKey": "test-api-key"},
                            "openaiClientKwargs": {"baseUrl": f"{_mock_llm_server.url}/v1"},
                            "openaiApiType": "CHAT_COMPLETIONS",
                        }
                    },
                }
            },
        )
        openai_id = str(openai_data["createGenerativeModelCustomProvider"]["provider"]["id"])

        # Create OpenAI Responses API provider
        openai_responses_data = await _gql(
            client,
            CREATE_CUSTOM_PROVIDER,
            {
                "input": {
                    "name": f"Test OpenAI Responses Provider {suffix}",
                    "description": "OpenAI Responses API provider pointing to mock server",
                    "provider": "openai",
                    "clientConfig": {
                        "openai": {
                            "openaiAuthenticationMethod": {"apiKey": "test-api-key"},
                            "openaiClientKwargs": {"baseUrl": f"{_mock_llm_server.url}/v1"},
                            "openaiApiType": "RESPONSES",
                        }
                    },
                }
            },
        )
        openai_responses_id = str(
            openai_responses_data["createGenerativeModelCustomProvider"]["provider"]["id"]
        )

        # Create Anthropic provider
        anthropic_data = await _gql(
            client,
            CREATE_CUSTOM_PROVIDER,
            {
                "input": {
                    "name": f"Test Anthropic Provider {suffix}",
                    "description": "Anthropic provider pointing to mock server",
                    "provider": "anthropic",
                    "clientConfig": {
                        "anthropic": {
                            "anthropicAuthenticationMethod": {"apiKey": "test-api-key"},
                            "anthropicClientKwargs": {"baseUrl": _mock_llm_server.url},
                        }
                    },
                }
            },
        )
        anthropic_id = str(anthropic_data["createGenerativeModelCustomProvider"]["provider"]["id"])

        # Create Google GenAI provider
        google_data = await _gql(
            client,
            CREATE_CUSTOM_PROVIDER,
            {
                "input": {
                    "name": f"Test Google GenAI Provider {suffix}",
                    "description": "Google GenAI provider pointing to mock server",
                    "provider": "google",
                    "clientConfig": {
                        "googleGenai": {
                            "googleGenaiAuthenticationMethod": {"apiKey": "test-api-key"},
                            "googleGenaiClientKwargs": {
                                "httpOptions": {"baseUrl": _mock_llm_server.url}
                            },
                        }
                    },
                }
            },
        )
        google_id = str(google_data["createGenerativeModelCustomProvider"]["provider"]["id"])

        # Create Bedrock provider
        bedrock_data = await _gql(
            client,
            CREATE_CUSTOM_PROVIDER,
            {
                "input": {
                    "name": f"Test Bedrock Provider {suffix}",
                    "description": "AWS Bedrock provider pointing to mock server",
                    "provider": "aws",
                    "clientConfig": {
                        "awsBedrock": {
                            "awsBedrockAuthenticationMethod": {
                                "accessKeys": {
                                    "awsAccessKeyId": "test-access-key",
                                    "awsSecretAccessKey": "test-secret-key",
                                }
                            },
                            "awsBedrockClientKwargs": {
                                "regionName": "us-east-1",
                                "endpointUrl": _mock_llm_server.url,
                            },
                        }
                    },
                }
            },
        )
        bedrock_id = str(bedrock_data["createGenerativeModelCustomProvider"]["provider"]["id"])

        providers = CustomProviders(
            openai=openai_id,
            openai_responses=openai_responses_id,
            anthropic=anthropic_id,
            google_genai=google_id,
            bedrock=bedrock_id,
        )

        yield providers

        # Cleanup: delete all custom providers
        for provider_id in [
            openai_id,
            openai_responses_id,
            anthropic_id,
            google_id,
            bedrock_id,
        ]:
            await _gql(
                client,
                DELETE_CUSTOM_PROVIDER,
                {"input": {"id": provider_id}},
            )


# =============================================================================
# Dataset Fixture
# =============================================================================


@pytest_asyncio.fixture(scope="function")
async def _dataset_id(
    _app: _AppInfo,
) -> AsyncIterator[str]:
    """Create a dataset with 2 examples for testing."""
    suffix = token_hex(8)

    async with httpx2.AsyncClient(base_url=_app.base_url) as client:
        # Create dataset
        data = await _gql(
            client,
            CREATE_DATASET,
            {
                "input": {
                    "name": f"Playground Test Dataset {suffix}",
                    "description": "Dataset with 2 examples",
                }
            },
        )
        ds_id = str(data["createDataset"]["dataset"]["id"])

        # Add examples
        examples = [
            {
                "input": {"question": f"What is {i} + {i}?"},
                "output": {"answer": str(i * 2)},
                "metadata": {"index": i},
            }
            for i in range(1, 3)
        ]
        await _gql(
            client,
            ADD_EXAMPLES_TO_DATASET,
            {"input": {"datasetId": ds_id, "examples": examples}},
        )

        yield ds_id

        # Cleanup: delete dataset
        await _gql(
            client,
            DELETE_DATASET,
            {"input": {"datasetId": ds_id}},
        )


# =============================================================================
# Dataset Evaluator Fixtures
# =============================================================================


def _canonical_prompt_tools(output_name: str) -> dict[str, Any]:
    """Canonical PromptToolsInput format (provider-agnostic)."""
    return {
        "tools": [
            {
                "function": {
                    "name": output_name,
                    "description": "Evaluate the correctness of the output",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "label": {
                                "type": "string",
                                "enum": ["correct", "incorrect"],
                                "description": output_name,
                            },
                            "explanation": {
                                "type": "string",
                                "description": "Explanation for the evaluation result",
                            },
                        },
                        "required": ["label", "explanation"],
                    },
                }
            }
        ],
        "toolChoice": {"functionName": output_name},
    }


def _openai_invocation_params() -> dict[str, Any]:
    """OpenAI invocation parameters (PromptInvocationParametersInput @oneOf: openai)."""
    return {"openai": {}}


def _anthropic_invocation_params() -> dict[str, Any]:
    """Anthropic invocation parameters (maxTokens is required in PromptAnthropicInvocationParametersInput)."""
    return {"anthropic": {"maxTokens": 1024}}


def _bedrock_invocation_params() -> dict[str, Any]:
    """AWS Bedrock invocation parameters (PromptInvocationParametersInput @oneOf: aws)."""
    return {"aws": {}}


def _google_invocation_params() -> dict[str, Any]:
    """Google Gemini invocation parameters (PromptInvocationParametersInput @oneOf: google)."""
    return {"google": {}}


def _evaluator_prompt_version(
    model_provider: str,
    model_name: str,
    output_name: str,
    custom_provider_id: str | None = None,
) -> dict[str, Any]:
    """Create a prompt version input for an evaluator."""
    if model_provider == "OPENAI":
        invocation_params = _openai_invocation_params()
    elif model_provider == "ANTHROPIC":
        invocation_params = _anthropic_invocation_params()
    elif model_provider == "AWS":
        invocation_params = _bedrock_invocation_params()
    elif model_provider == "GOOGLE":
        invocation_params = _google_invocation_params()
    else:
        raise ValueError(f"Unsupported model provider: {model_provider}")

    return {
        "templateFormat": "MUSTACHE",
        "template": {
            "messages": [
                {
                    "role": "SYSTEM",
                    "content": [
                        {
                            "text": {
                                "text": (
                                    "You are an evaluator that assesses the correctness of outputs. "
                                    "Use the provided tool to return your evaluation result."
                                )
                            }
                        }
                    ],
                },
                {
                    "role": "USER",
                    "content": [
                        {
                            "text": {
                                "text": (
                                    "Evaluate the following:\n"
                                    "Input: {{input}}\n"
                                    "Output: {{output}}\n"
                                    "Reference: {{reference}}\n\n"
                                    "Is the output correct?"
                                )
                            }
                        }
                    ],
                },
            ]
        },
        "invocationParameters": invocation_params,
        "tools": _canonical_prompt_tools(output_name),
        "modelProvider": model_provider,
        "modelName": model_name,
        **({"customProviderId": custom_provider_id} if custom_provider_id else {}),
    }


def _evaluator_output_config(name: str) -> dict[str, Any]:
    """Create an output config for an evaluator."""
    return {
        "name": name,
        "description": "Evaluate the correctness of the output",
        "optimizationDirection": "MAXIMIZE",
        "values": [
            {"label": "correct", "score": 1.0},
            {"label": "incorrect", "score": 0.0},
        ],
    }


@pytest_asyncio.fixture(scope="function")
async def _dataset_evaluators(
    _app: _AppInfo,
    _dataset_id: str,
    _custom_providers: CustomProviders,
) -> AsyncIterator[DatasetEvaluators]:
    """Create dataset evaluators for all supported LLM providers."""
    suffix = token_hex(8)

    async with httpx2.AsyncClient(base_url=_app.base_url) as client:
        # Output config names (and tool names) differ from the suffixed binding names;
        # single-output experiment annotations are named after the binding.
        # Create OpenAI evaluator
        openai_output_name = "openai_eval"
        openai_data = await _gql(
            client,
            CREATE_DATASET_LLM_EVALUATOR,
            {
                "input": {
                    "datasetId": _dataset_id,
                    "name": f"openai_evaluator_{suffix}",
                    "description": "Evaluate the correctness of the output",
                    "promptVersion": _evaluator_prompt_version(
                        model_provider="OPENAI",
                        model_name="gpt-4o-mini",
                        output_name=openai_output_name,
                        custom_provider_id=_custom_providers.openai,
                    ),
                    "outputConfigs": [
                        {"categorical": _evaluator_output_config(openai_output_name)}
                    ],
                    "inputMapping": {"literalMapping": {}, "pathMapping": {}},
                }
            },
        )
        openai_node = openai_data["createDatasetLlmEvaluator"]["evaluator"]
        openai_ref = DatasetEvaluatorRef(id=str(openai_node["id"]), name=str(openai_node["name"]))

        # Create OpenAI Responses API evaluator
        openai_responses_output_name = "openai_responses_eval"
        openai_responses_data = await _gql(
            client,
            CREATE_DATASET_LLM_EVALUATOR,
            {
                "input": {
                    "datasetId": _dataset_id,
                    "name": f"openai_responses_evaluator_{suffix}",
                    "description": "Evaluate the correctness of the output",
                    "promptVersion": _evaluator_prompt_version(
                        model_provider="OPENAI",
                        model_name="gpt-4o-mini",
                        output_name=openai_responses_output_name,
                        custom_provider_id=_custom_providers.openai_responses,
                    ),
                    "outputConfigs": [
                        {"categorical": _evaluator_output_config(openai_responses_output_name)}
                    ],
                    "inputMapping": {"literalMapping": {}, "pathMapping": {}},
                }
            },
        )
        openai_responses_node = openai_responses_data["createDatasetLlmEvaluator"]["evaluator"]
        openai_responses_ref = DatasetEvaluatorRef(
            id=str(openai_responses_node["id"]),
            name=str(openai_responses_node["name"]),
        )

        # Create Anthropic evaluator
        anthropic_output_name = "anthropic_eval"
        anthropic_data = await _gql(
            client,
            CREATE_DATASET_LLM_EVALUATOR,
            {
                "input": {
                    "datasetId": _dataset_id,
                    "name": f"anthropic_evaluator_{suffix}",
                    "description": "Evaluate the correctness of the output",
                    "promptVersion": _evaluator_prompt_version(
                        model_provider="ANTHROPIC",
                        model_name="claude-3-5-sonnet-latest",
                        output_name=anthropic_output_name,
                        custom_provider_id=_custom_providers.anthropic,
                    ),
                    "outputConfigs": [
                        {"categorical": _evaluator_output_config(anthropic_output_name)}
                    ],
                    "inputMapping": {"literalMapping": {}, "pathMapping": {}},
                }
            },
        )
        anthropic_node = anthropic_data["createDatasetLlmEvaluator"]["evaluator"]
        anthropic_ref = DatasetEvaluatorRef(
            id=str(anthropic_node["id"]),
            name=str(anthropic_node["name"]),
        )

        # Create Google GenAI evaluator
        google_output_name = "google_eval"
        google_data = await _gql(
            client,
            CREATE_DATASET_LLM_EVALUATOR,
            {
                "input": {
                    "datasetId": _dataset_id,
                    "name": f"google_evaluator_{suffix}",
                    "description": "Evaluate the correctness of the output",
                    "promptVersion": _evaluator_prompt_version(
                        model_provider="GOOGLE",
                        model_name="gemini-2.0-flash",
                        output_name=google_output_name,
                        custom_provider_id=_custom_providers.google_genai,
                    ),
                    "outputConfigs": [
                        {"categorical": _evaluator_output_config(google_output_name)}
                    ],
                    "inputMapping": {"literalMapping": {}, "pathMapping": {}},
                }
            },
        )
        google_node = google_data["createDatasetLlmEvaluator"]["evaluator"]
        google_ref = DatasetEvaluatorRef(id=str(google_node["id"]), name=str(google_node["name"]))

        # Create Bedrock evaluator
        bedrock_output_name = "bedrock_eval"
        bedrock_data = await _gql(
            client,
            CREATE_DATASET_LLM_EVALUATOR,
            {
                "input": {
                    "datasetId": _dataset_id,
                    "name": f"bedrock_evaluator_{suffix}",
                    "description": "Evaluate the correctness of the output",
                    "promptVersion": _evaluator_prompt_version(
                        model_provider="AWS",
                        model_name="anthropic.claude-3-haiku-20240307-v1:0",
                        output_name=bedrock_output_name,
                        custom_provider_id=_custom_providers.bedrock,
                    ),
                    "outputConfigs": [
                        {"categorical": _evaluator_output_config(bedrock_output_name)}
                    ],
                    "inputMapping": {"literalMapping": {}, "pathMapping": {}},
                }
            },
        )
        bedrock_node = bedrock_data["createDatasetLlmEvaluator"]["evaluator"]
        bedrock_ref = DatasetEvaluatorRef(
            id=str(bedrock_node["id"]),
            name=str(bedrock_node["name"]),
        )

        evaluators = DatasetEvaluators(
            openai=openai_ref,
            openai_responses=openai_responses_ref,
            anthropic=anthropic_ref,
            google_genai=google_ref,
            bedrock=bedrock_ref,
        )

        yield evaluators

        # Cleanup: delete all evaluators
        await _gql(
            client,
            DELETE_DATASET_EVALUATORS,
            {
                "input": {
                    "datasetEvaluatorIds": [evaluator.id for evaluator in evaluators],
                    "deleteAssociatedPromptOrDecision": True,
                }
            },
        )
