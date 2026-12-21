from typing import Any, Optional

import httpx2
import pytest
from fastapi import FastAPI
from sqlalchemy import func, select
from strawberry.relay.types import GlobalID

from phoenix.config import ENV_PHOENIX_MASK_INTERNAL_SERVER_ERRORS
from phoenix.db import models
from phoenix.db.types.identifier import Identifier
from phoenix.server.types import DbSessionFactory
from tests.unit._helpers import (
    _add_webhook,
    _admin_secret_actor,
    _get_delivered_payloads,
    _get_event_bus,
    _unordered,
)
from tests.unit.graphql import AsyncGraphQLClient


class TestPromptMutations:
    CREATE_CHAT_PROMPT_MUTATION = """
      mutation CreateChatPromptMutation($input: CreateChatPromptInput!) {
        createChatPrompt(input: $input) {
          id
          name
          description
          metadata
          createdAt
          promptVersions(first: 50) {
            edges {
              promptVersion: node {
                id
                createdAt
                description
                user {
                  id
                }
                templateType
                templateFormat
                template {
                  ... on PromptChatTemplate {
                    messages {
                        role
                        content {
                            ... on TextContentPart {
                                text {
                                    text
                                }
                            }
                        }
                    }
                  }
                }
                invocationParameters {
                  __typename
                  ... on PromptOpenAIInvocationParameters {
                    temperature
                    openaiMaxTokens: maxTokens
                    maxCompletionTokens
                    frequencyPenalty
                    presencePenalty
                    topP
                    seed
                    reasoningEffort
                  }
                  ... on PromptAnthropicInvocationParameters {
                    anthropicMaxTokens: maxTokens
                    temperature
                    topP
                    stopSequences
                    thinking {
                      __typename
                      ... on PromptAnthropicThinkingDisabled {
                        disabled
                      }
                      ... on PromptAnthropicThinkingEnabled {
                        budgetTokens
                      }
                    }
                  }
                  ... on PromptGoogleInvocationParameters {
                    temperature
                    maxOutputTokens
                    topP
                    topK
                    stopSequences
                    presencePenalty
                    frequencyPenalty
                  }
                  ... on PromptAwsInvocationParameters {
                    awsMaxTokens: maxTokens
                    temperature
                    topP
                  }
                }
                tools {
                  tools {
                    ... on PromptToolFunction {
                      function {
                        name
                        description
                        parameters
                        strict
                      }
                    }
                  }
                  toolChoice {
                    type
                    functionName
                  }
                  disableParallelToolCalls
                }
                responseFormat {
                  jsonSchema {
                    name
                    description
                    schema
                    strict
                  }
                }
                modelName
                modelProvider
                metadata
              }
            }
          }
        }
      }
    """
    CREATE_CHAT_PROMPT_VERSION_MUTATION = """
      mutation CreateChatPromptVersionMutation($input: CreateChatPromptVersionInput!) {
        createChatPromptVersion(input: $input) {
          id
          name
          description
          promptVersions(first: 50) {
            edges {
              promptVersion: node {
                id
                description
                user {
                  id
                }
                templateType
                templateFormat
                template {
                  ... on PromptChatTemplate {
                    messages {
                        role
                        content {
                            ... on TextContentPart {
                                text {
                                    text
                                }
                            }
                        }
                    }
                  }
                }
                invocationParameters {
                  __typename
                  ... on PromptOpenAIInvocationParameters {
                    temperature
                    openaiMaxTokens: maxTokens
                    maxCompletionTokens
                    frequencyPenalty
                    presencePenalty
                    topP
                    seed
                    reasoningEffort
                  }
                  ... on PromptAnthropicInvocationParameters {
                    anthropicMaxTokens: maxTokens
                    temperature
                    topP
                    stopSequences
                    thinking {
                      __typename
                      ... on PromptAnthropicThinkingDisabled {
                        disabled
                      }
                      ... on PromptAnthropicThinkingEnabled {
                        budgetTokens
                      }
                    }
                  }
                  ... on PromptGoogleInvocationParameters {
                    temperature
                    maxOutputTokens
                    topP
                    topK
                    stopSequences
                    presencePenalty
                    frequencyPenalty
                  }
                  ... on PromptAwsInvocationParameters {
                    awsMaxTokens: maxTokens
                    temperature
                    topP
                  }
                }
                tools {
                  tools {
                    ... on PromptToolFunction {
                      function {
                        name
                        description
                        parameters
                        strict
                      }
                    }
                  }
                  toolChoice {
                    type
                    functionName
                  }
                  disableParallelToolCalls
                }
                responseFormat {
                  jsonSchema {
                    name
                    description
                    schema
                    strict
                  }
                }
                modelName
                modelProvider
                metadata
              }
            }
          }
        }
      }
    """
    CLONE_PROMPT_MUTATION = """
      mutation ClonePromptMutation($input: ClonePromptInput!) {
        clonePrompt(input: $input) {
          id
          name
          description
          metadata
          createdAt
          promptVersions(first: 50) {
            edges {
              promptVersion: node {
                id
                createdAt
                description
                user {
                  id
                }
                templateType
                templateFormat
                template {
                  ... on PromptChatTemplate {
                    messages {
                        role
                        content {
                            ... on TextContentPart {
                                text {
                                    text
                                }
                            }
                        }
                    }
                  }
                }
                invocationParameters {
                  __typename
                  ... on PromptOpenAIInvocationParameters {
                    temperature
                    openaiMaxTokens: maxTokens
                    maxCompletionTokens
                    frequencyPenalty
                    presencePenalty
                    topP
                    seed
                    reasoningEffort
                  }
                  ... on PromptAnthropicInvocationParameters {
                    anthropicMaxTokens: maxTokens
                    temperature
                    topP
                    stopSequences
                    thinking {
                      __typename
                      ... on PromptAnthropicThinkingDisabled {
                        disabled
                      }
                      ... on PromptAnthropicThinkingEnabled {
                        budgetTokens
                      }
                    }
                  }
                  ... on PromptGoogleInvocationParameters {
                    temperature
                    maxOutputTokens
                    topP
                    topK
                    stopSequences
                    presencePenalty
                    frequencyPenalty
                  }
                  ... on PromptAwsInvocationParameters {
                    awsMaxTokens: maxTokens
                    temperature
                    topP
                  }
                }
                tools {
                  tools {
                    ... on PromptToolFunction {
                      function {
                        name
                        description
                        parameters
                        strict
                      }
                    }
                  }
                  toolChoice {
                    type
                    functionName
                  }
                  disableParallelToolCalls
                }
                responseFormat {
                  jsonSchema {
                    name
                    description
                    schema
                    strict
                  }
                }
                modelName
                modelProvider
                metadata
              }
            }
          }
        }
      }
    """

    @pytest.mark.parametrize(
        "variables,expected_tools_output,expected_rf_output",
        [
            pytest.param(
                {
                    "input": {
                        "name": "prompt-name",
                        "description": "prompt-description",
                        "promptVersion": {
                            "description": "prompt-version-description",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {
                                        "role": "USER",
                                        "content": [{"text": {"text": "hello world"}}],
                                    }
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.4}},
                            "modelProvider": "OPENAI",
                            "modelName": "o1-mini",
                        },
                    }
                },
                None,
                None,
                id="basic-input",
            ),
            pytest.param(
                {
                    "input": {
                        "name": "prompt-name",
                        "description": "prompt-description",
                        "promptVersion": {
                            "description": "prompt-version-description",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {
                                        "role": "USER",
                                        "content": [{"text": {"text": "hello world"}}],
                                    }
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.4}},
                            "modelProvider": "OPENAI",
                            "modelName": "gpt-4o",
                            "tools": {
                                "tools": [
                                    {
                                        "function": {
                                            "name": "get_weather",
                                            "description": "Get current temperature for a given location.",
                                            "parameters": {
                                                "type": "object",
                                                "properties": {
                                                    "location": {
                                                        "type": "string",
                                                        "description": "City and country e.g. Bogotá, Colombia",
                                                    }
                                                },
                                                "required": ["location"],
                                                "additionalProperties": False,
                                            },
                                            "strict": True,
                                        },
                                    }
                                ],
                                "toolChoice": None,
                            },
                        },
                    }
                },
                {
                    "tools": [
                        {
                            "function": {
                                "name": "get_weather",
                                "description": "Get current temperature for a given location.",
                                "parameters": {
                                    "type": "object",
                                    "properties": {
                                        "location": {
                                            "type": "string",
                                            "description": "City and country e.g. Bogotá, Colombia",
                                        }
                                    },
                                    "required": ["location"],
                                    "additionalProperties": False,
                                },
                                "strict": True,
                            }
                        }
                    ],
                    "toolChoice": None,
                    "disableParallelToolCalls": None,
                },
                None,
                id="with-tools",
            ),
            pytest.param(
                {
                    "input": {
                        "name": "prompt-name",
                        "description": "prompt-description",
                        "promptVersion": {
                            "description": "prompt-version-description",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {
                                        "role": "USER",
                                        "content": [{"text": {"text": "hello world"}}],
                                    }
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.4}},
                            "modelProvider": "OPENAI",
                            "modelName": "o1-mini",
                            "tools": {
                                "tools": [
                                    {
                                        "function": {
                                            "name": "get_weather",
                                            "parameters": {
                                                "type": "object",
                                                "properties": {"location": {"type": "string"}},
                                            },
                                        },
                                    }
                                ],
                                "toolChoice": None,
                            },
                        },
                    }
                },
                {
                    "tools": [
                        {
                            "function": {
                                "name": "get_weather",
                                "description": None,
                                "parameters": {
                                    "type": "object",
                                    "properties": {"location": {"type": "string"}},
                                },
                                "strict": None,
                            }
                        }
                    ],
                    "toolChoice": None,
                    "disableParallelToolCalls": None,
                },
                None,
                id="with-valid-openai-tools",
            ),
            pytest.param(
                {
                    "input": {
                        "name": "prompt-name",
                        "description": "prompt-description",
                        "promptVersion": {
                            "description": "prompt-version-description",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {
                                        "role": "USER",
                                        "content": [{"text": {"text": "hello world"}}],
                                    }
                                ]
                            },
                            "invocationParameters": {
                                "anthropic": {"maxTokens": 1024, "temperature": 0.4}
                            },
                            "modelProvider": "ANTHROPIC",
                            "modelName": "claude-2",
                            "tools": {
                                "tools": [
                                    {
                                        "function": {
                                            "name": "get_weather",
                                            "description": "Get the current weather in a given location",
                                            "parameters": {
                                                "type": "object",
                                                "properties": {
                                                    "location": {
                                                        "type": "string",
                                                        "description": "The city and state, e.g. San Francisco, CA",
                                                    },
                                                    "unit": {
                                                        "type": "string",
                                                        "enum": ["celsius", "fahrenheit"],
                                                        "description": 'The unit of temperature, either "celsius" or "fahrenheit"',
                                                    },
                                                },
                                                "required": ["location"],
                                            },
                                        },
                                    }
                                ],
                                "toolChoice": None,
                            },
                        },
                    }
                },
                {
                    "tools": [
                        {
                            "function": {
                                "name": "get_weather",
                                "description": "Get the current weather in a given location",
                                "parameters": {
                                    "type": "object",
                                    "properties": {
                                        "location": {
                                            "type": "string",
                                            "description": "The city and state, e.g. San Francisco, CA",
                                        },
                                        "unit": {
                                            "type": "string",
                                            "enum": ["celsius", "fahrenheit"],
                                            "description": 'The unit of temperature, either "celsius" or "fahrenheit"',
                                        },
                                    },
                                    "required": ["location"],
                                },
                                "strict": None,
                            }
                        }
                    ],
                    "toolChoice": None,
                    "disableParallelToolCalls": None,
                },
                None,
                id="with-valid-anthropic-tools",
            ),
            pytest.param(
                {
                    "input": {
                        "name": "prompt-name",
                        "description": "prompt-description",
                        "promptVersion": {
                            "description": "prompt-version-description",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {
                                        "role": "USER",
                                        "content": [{"text": {"text": "hello world"}}],
                                    }
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.4}},
                            "modelProvider": "OPENAI",
                            "modelName": "o1-mini",
                            "responseFormat": {
                                "type": "json_schema",
                                "jsonSchema": {
                                    "name": "response",
                                    "schema": {
                                        "type": "object",
                                        "properties": {
                                            "foo": {"type": "string"},
                                        },
                                        "required": ["foo"],
                                        "additionalProperties": False,
                                    },
                                    "strict": True,
                                },
                            },
                        },
                    }
                },
                None,
                {
                    "jsonSchema": {
                        "name": "response",
                        "description": None,
                        "schema": {
                            "type": "object",
                            "properties": {"foo": {"type": "string"}},
                            "required": ["foo"],
                            "additionalProperties": False,
                        },
                        "strict": True,
                    },
                },
                id="with-output-schema",
            ),
            pytest.param(
                {
                    "input": {
                        "name": "prompt-name",
                        "description": "prompt-description",
                        "metadata": {
                            "environment": "production",
                            "version": "1.0",
                            "tags": ["important"],
                        },
                        "promptVersion": {
                            "description": "prompt-version-description",
                            "metadata": {
                                "agent": "support",
                                "dependencies": ["retriever", "answerer"],
                            },
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {
                                        "role": "USER",
                                        "content": [{"text": {"text": "hello world"}}],
                                    }
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.4}},
                            "modelProvider": "OPENAI",
                            "modelName": "gpt-4o",
                        },
                    }
                },
                None,
                None,
                id="with-prompt-and-version-metadata",
            ),
        ],
    )
    async def test_create_chat_prompt_succeeds_with_valid_input(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
        variables: dict[str, Any],
        expected_tools_output: Any,
        expected_rf_output: Any,
    ) -> None:
        result = await gql_client.execute(self.CREATE_CHAT_PROMPT_MUTATION, variables)
        assert not result.errors
        assert result.data is not None
        data = result.data["createChatPrompt"]
        assert data.pop("name") == "prompt-name"
        assert data.pop("description") == "prompt-description"
        expected_metadata = variables["input"].get("metadata", {})
        assert data.pop("metadata") == expected_metadata
        assert isinstance(data.pop("id"), str)
        assert isinstance(data.pop("createdAt"), str)
        prompt_version = data.pop("promptVersions")["edges"][0]["promptVersion"]
        assert not data

        # Verify prompt version
        assert prompt_version.pop("description") == "prompt-version-description"
        assert prompt_version.pop("user") is None
        assert prompt_version.pop("templateType") == "CHAT"
        assert prompt_version.pop("templateFormat") == "MUSTACHE"
        expected_model_provider = variables["input"]["promptVersion"]["modelProvider"]
        expected_model_name = variables["input"]["promptVersion"]["modelName"]
        assert prompt_version.pop("modelProvider") == expected_model_provider
        assert prompt_version.pop("modelName") == expected_model_name
        expected_version_metadata = variables["input"]["promptVersion"].get("metadata", {})
        assert prompt_version.pop("metadata") == expected_version_metadata
        input_invocation_parameters = variables["input"]["promptVersion"]["invocationParameters"]
        returned_invocation_parameters = prompt_version.pop("invocationParameters")
        (input_variant,) = [k for k, v in input_invocation_parameters.items() if v is not None]
        expected_variant_to_typename = {
            "openai": "PromptOpenAIInvocationParameters",
            "anthropic": "PromptAnthropicInvocationParameters",
            "google": "PromptGoogleInvocationParameters",
            "aws": "PromptAwsInvocationParameters",
        }
        assert (
            returned_invocation_parameters["__typename"]
            == expected_variant_to_typename[input_variant]
        )
        expected_content = input_invocation_parameters[input_variant]
        for k, v in expected_content.items():
            out_key = k
            if k == "maxTokens":
                out_key = {
                    "openai": "openaiMaxTokens",
                    "anthropic": "anthropicMaxTokens",
                    "aws": "awsMaxTokens",
                }[input_variant]
            assert returned_invocation_parameters.get(out_key) == v, (
                k,
                v,
                returned_invocation_parameters,
            )
        assert prompt_version.pop("tools") == expected_tools_output
        assert prompt_version.pop("responseFormat") == expected_rf_output
        assert isinstance(prompt_version.pop("createdAt"), str)
        assert isinstance(prompt_version.pop("id"), str)

        # Verify messages
        template = prompt_version.pop("template")
        assert len(template["messages"]) == 1
        message = template["messages"][0]
        assert message.pop("role") == "USER"
        content = message.pop("content")
        assert len(content) == 1
        part = content.pop(0)
        text = part.pop("text")
        assert text.pop("text") == "hello world"
        assert not text
        assert not part
        assert not content
        assert not message
        assert not template["messages"][0]
        assert not prompt_version

    async def test_create_chat_prompt_fails_on_name_conflict(
        self, db: DbSessionFactory, gql_client: AsyncGraphQLClient
    ) -> None:
        variables: dict[str, Any] = {
            "input": {
                "name": "prompt-name",
                "description": "prompt-description",
                "promptVersion": {
                    "description": "prompt-version-description",
                    "templateFormat": "MUSTACHE",
                    "template": {
                        "messages": [
                            {
                                "role": "USER",
                                "content": [{"text": {"text": "hello world"}}],
                            }
                        ]
                    },
                    "invocationParameters": {"openai": {"temperature": 0.4}},
                    "modelProvider": "OPENAI",
                    "modelName": "o1-mini",
                },
            }
        }
        # Create first prompt
        result = await gql_client.execute(self.CREATE_CHAT_PROMPT_MUTATION, variables)
        assert not result.errors

        # Try to create prompt with same name
        result = await gql_client.execute(self.CREATE_CHAT_PROMPT_MUTATION, variables)
        assert len(result.errors) == 1
        assert result.errors[0].message == "A prompt named 'prompt-name' already exists"
        assert result.data is None

    async def test_create_chat_prompt_fails_with_deleted_custom_provider(
        self, db: DbSessionFactory, gql_client: AsyncGraphQLClient
    ) -> None:
        # A custom provider id that doesn't exist, simulating one that was deleted after the
        # user selected it and before they saved.
        missing_provider_id = str(GlobalID("GenerativeModelCustomProvider", "2147483647"))
        variables: dict[str, Any] = {
            "input": {
                "name": "prompt-name",
                "description": "prompt-description",
                "promptVersion": {
                    "description": "prompt-version-description",
                    "templateFormat": "MUSTACHE",
                    "template": {
                        "messages": [
                            {
                                "role": "USER",
                                "content": [{"text": {"text": "hello world"}}],
                            }
                        ]
                    },
                    "invocationParameters": {"openai": {"temperature": 0.4}},
                    "modelProvider": "OPENAI",
                    "modelName": "o1-mini",
                    "customProviderId": missing_provider_id,
                },
            }
        }
        result = await gql_client.execute(self.CREATE_CHAT_PROMPT_MUTATION, variables)
        assert len(result.errors) == 1
        assert missing_provider_id in result.errors[0].message
        assert result.data is None
        async with db() as session:
            assert await session.scalar(select(func.count()).select_from(models.Prompt)) == 0

    @pytest.mark.parametrize(
        "variables",
        [
            pytest.param(
                {
                    "input": {
                        "name": "prompt-name",
                        "description": "prompt-description",
                        "promptVersion": {
                            "description": "prompt-version-description",
                            "templateFormat": "MUSTACHE",
                            "template": {"messages": [{"role": "USER", "content": "hello world"}]},
                            "invocationParameters": {"openai": {"temperature": 0.4}},
                            "modelProvider": "OPENAI",
                            "modelName": "o1-mini",
                        },
                    }
                },
                id="invalid-template-messages",
            ),
            pytest.param(
                {
                    "input": {
                        "name": "prompt-name",
                        "description": "prompt-description",
                        "promptVersion": {
                            "description": "prompt-version-description",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {
                                        "role": "USER",
                                        "content": [{"text": {"text": "hello world"}}],
                                    }
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.4}},
                            "modelProvider": "OPENAI",
                            "modelName": "o1-mini",
                            "tools": [
                                {"definition": ["foo", "bar"]}
                            ],  # definition should be a dict
                        },
                    }
                },
                id="invalid-tools",
            ),
            pytest.param(
                {
                    "input": {
                        "name": "prompt-name",
                        "description": "prompt-description",
                        "promptVersion": {
                            "description": "prompt-version-description",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {
                                        "role": "USER",
                                        "content": [{"text": {"text": "hello world"}}],
                                    }
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.4}},
                            "modelProvider": "ANTHROPIC",
                            "modelName": "claude-2",
                            "tools": [
                                {
                                    "definition": {
                                        "name": "get_weather",
                                        "description": "Get the current weather in a given location",
                                        "input_schema": {
                                            "type": "object",
                                            "properties": {
                                                "location": {
                                                    "type": "string",
                                                    "description": "The city and state, e.g. San Francisco, CA",
                                                },
                                                "unit": {
                                                    "type": "string",
                                                    "enum": ["celsius", "fahrenheit"],
                                                    "description": 'The unit of temperature, either "celsius" or "fahrenheit"',
                                                },
                                            },
                                            "required": ["location"],
                                        },
                                    }
                                }
                            ],
                        },
                    }
                },
                id="with-invalid-anthropic-tools",
            ),
        ],
    )
    async def test_create_chat_prompt_fails_with_invalid_input(
        self, gql_client: AsyncGraphQLClient, variables: dict[str, Any]
    ) -> None:
        result = await gql_client.execute(self.CREATE_CHAT_PROMPT_MUTATION, variables)
        assert len(result.errors) == 1
        assert result.data is None

    @pytest.mark.parametrize(
        "variables,expected_tools_output,expected_rf_output",
        [
            pytest.param(
                {
                    "input": {
                        "promptId": str(GlobalID("Prompt", "1")),
                        "promptVersion": {
                            "description": "prompt-version-description",
                            "metadata": {
                                "agent": "support",
                                "dependencies": ["retriever", "answerer"],
                            },
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {
                                        "role": "USER",
                                        "content": [{"text": {"text": "hello world"}}],
                                    }
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.4}},
                            "modelProvider": "OPENAI",
                            "modelName": "o1-mini",
                        },
                    }
                },
                None,
                None,
                id="with-metadata",
            ),
            pytest.param(
                {
                    "input": {
                        "promptId": str(GlobalID("Prompt", "1")),
                        "promptVersion": {
                            "description": "prompt-version-description",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {
                                        "role": "USER",
                                        "content": [{"text": {"text": "hello world"}}],
                                    }
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.4}},
                            "modelProvider": "OPENAI",
                            "modelName": "gpt-4o",
                            "tools": {
                                "tools": [
                                    {
                                        "function": {
                                            "name": "get_weather",
                                            "description": "Get current temperature for a given location.",
                                            "parameters": {
                                                "type": "object",
                                                "properties": {
                                                    "location": {
                                                        "type": "string",
                                                        "description": "City and country e.g. Bogotá, Colombia",
                                                    }
                                                },
                                                "required": ["location"],
                                                "additionalProperties": False,
                                            },
                                            "strict": True,
                                        },
                                    }
                                ],
                                "toolChoice": None,
                            },
                        },
                    }
                },
                {
                    "tools": [
                        {
                            "function": {
                                "name": "get_weather",
                                "description": "Get current temperature for a given location.",
                                "parameters": {
                                    "type": "object",
                                    "properties": {
                                        "location": {
                                            "type": "string",
                                            "description": "City and country e.g. Bogotá, Colombia",
                                        }
                                    },
                                    "required": ["location"],
                                    "additionalProperties": False,
                                },
                                "strict": True,
                            }
                        }
                    ],
                    "toolChoice": None,
                    "disableParallelToolCalls": None,
                },
                None,
                id="with-tools",
            ),
            pytest.param(
                {
                    "input": {
                        "promptId": str(GlobalID("Prompt", "1")),
                        "promptVersion": {
                            "description": "prompt-version-description",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {
                                        "role": "USER",
                                        "content": [{"text": {"text": "hello world"}}],
                                    }
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.4}},
                            "modelProvider": "OPENAI",
                            "modelName": "o1-mini",
                            "tools": {
                                "tools": [
                                    {
                                        "function": {
                                            "name": "get_weather",
                                            "parameters": {
                                                "type": "object",
                                                "properties": {"location": {"type": "string"}},
                                            },
                                        },
                                    }
                                ],
                                "toolChoice": None,
                            },
                        },
                    }
                },
                {
                    "tools": [
                        {
                            "function": {
                                "name": "get_weather",
                                "description": None,
                                "parameters": {
                                    "type": "object",
                                    "properties": {"location": {"type": "string"}},
                                },
                                "strict": None,
                            }
                        }
                    ],
                    "toolChoice": None,
                    "disableParallelToolCalls": None,
                },
                None,
                id="with-valid-openai-tools",
            ),
            pytest.param(
                {
                    "input": {
                        "promptId": str(GlobalID("Prompt", "1")),
                        "promptVersion": {
                            "description": "prompt-version-description",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {
                                        "role": "USER",
                                        "content": [{"text": {"text": "hello world"}}],
                                    }
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.4}},
                            "modelProvider": "OPENAI",
                            "modelName": "o1-mini",
                            "responseFormat": {
                                "type": "json_schema",
                                "jsonSchema": {
                                    "name": "response",
                                    "schema": {
                                        "type": "object",
                                        "properties": {
                                            "foo": {"type": "string"},
                                        },
                                        "required": ["foo"],
                                        "additionalProperties": False,
                                    },
                                    "strict": True,
                                },
                            },
                        },
                    }
                },
                None,
                {
                    "jsonSchema": {
                        "name": "response",
                        "description": None,
                        "schema": {
                            "type": "object",
                            "properties": {"foo": {"type": "string"}},
                            "required": ["foo"],
                            "additionalProperties": False,
                        },
                        "strict": True,
                    },
                },
                id="with-output-schema",
            ),
            pytest.param(
                {
                    "input": {
                        "promptId": str(GlobalID("Prompt", "1")),
                        "promptVersion": {
                            "description": "prompt-version-description",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {
                                        "role": "USER",
                                        "content": [{"text": {"text": "hello world"}}],
                                    }
                                ]
                            },
                            "invocationParameters": {
                                "anthropic": {"maxTokens": 1024, "temperature": 0.4}
                            },
                            "modelProvider": "ANTHROPIC",
                            "modelName": "claude-2",
                            "tools": {
                                "tools": [
                                    {
                                        "function": {
                                            "name": "get_weather",
                                            "description": "Get the current weather in a given location",
                                            "parameters": {
                                                "type": "object",
                                                "properties": {
                                                    "location": {
                                                        "type": "string",
                                                        "description": "The city and state, e.g. San Francisco, CA",
                                                    },
                                                    "unit": {
                                                        "type": "string",
                                                        "enum": ["celsius", "fahrenheit"],
                                                        "description": 'The unit of temperature, either "celsius" or "fahrenheit"',
                                                    },
                                                },
                                                "required": ["location"],
                                            },
                                        },
                                    }
                                ],
                                "toolChoice": None,
                            },
                        },
                    }
                },
                {
                    "tools": [
                        {
                            "function": {
                                "name": "get_weather",
                                "description": "Get the current weather in a given location",
                                "parameters": {
                                    "type": "object",
                                    "properties": {
                                        "location": {
                                            "type": "string",
                                            "description": "The city and state, e.g. San Francisco, CA",
                                        },
                                        "unit": {
                                            "type": "string",
                                            "enum": ["celsius", "fahrenheit"],
                                            "description": 'The unit of temperature, either "celsius" or "fahrenheit"',
                                        },
                                    },
                                    "required": ["location"],
                                },
                                "strict": None,
                            }
                        }
                    ],
                    "toolChoice": None,
                    "disableParallelToolCalls": None,
                },
                None,
                id="with-valid-anthropic-tools",
            ),
        ],
    )
    async def test_create_chat_prompt_version_succeeds_with_valid_input(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
        variables: dict[str, Any],
        expected_tools_output: Any,
        expected_rf_output: Any,
    ) -> None:
        # Create initial prompt
        create_prompt_result = await gql_client.execute(
            self.CREATE_CHAT_PROMPT_MUTATION,
            {
                "input": {
                    "name": "prompt-name",
                    "description": "prompt-description",
                    "promptVersion": {
                        "description": "initial-version",
                        "templateFormat": "MUSTACHE",
                        "template": {
                            "messages": [
                                {
                                    "role": "USER",
                                    "content": [{"text": {"text": "initial"}}],
                                }
                            ]
                        },
                        "invocationParameters": {"openai": {"temperature": 0.4}},
                        "modelProvider": "OPENAI",
                        "modelName": "o1-mini",
                    },
                }
            },
        )
        assert not create_prompt_result.errors

        # Create new prompt version
        result = await gql_client.execute(self.CREATE_CHAT_PROMPT_VERSION_MUTATION, variables)
        assert not result.errors
        assert result.data is not None
        data = result.data["createChatPromptVersion"]
        assert data.pop("name") == "prompt-name"
        assert data.pop("description") == "prompt-description"
        assert isinstance(data.pop("id"), str)
        versions = data.pop("promptVersions")["edges"]
        assert len(versions) == 2
        latest_prompt_version = versions[0]["promptVersion"]

        # Verify prompt version
        assert latest_prompt_version.pop("description") == "prompt-version-description"
        assert latest_prompt_version.pop("user") is None
        assert latest_prompt_version.pop("templateType") == "CHAT"
        assert latest_prompt_version.pop("templateFormat") == "MUSTACHE"
        expected_model_provider = variables["input"]["promptVersion"]["modelProvider"]
        expected_model_name = variables["input"]["promptVersion"]["modelName"]
        assert latest_prompt_version.pop("modelProvider") == expected_model_provider
        assert latest_prompt_version.pop("modelName") == expected_model_name
        expected_metadata = variables["input"]["promptVersion"].get("metadata", {})
        assert latest_prompt_version.pop("metadata") == expected_metadata
        input_invocation_parameters = variables["input"]["promptVersion"]["invocationParameters"]
        returned_invocation_parameters = latest_prompt_version.pop("invocationParameters")
        (input_variant,) = [k for k, v in input_invocation_parameters.items() if v is not None]
        expected_variant_to_typename = {
            "openai": "PromptOpenAIInvocationParameters",
            "anthropic": "PromptAnthropicInvocationParameters",
            "google": "PromptGoogleInvocationParameters",
            "aws": "PromptAwsInvocationParameters",
        }
        assert (
            returned_invocation_parameters["__typename"]
            == expected_variant_to_typename[input_variant]
        )
        expected_content = input_invocation_parameters[input_variant]
        for k, v in expected_content.items():
            out_key = k
            if k == "maxTokens":
                out_key = {
                    "openai": "openaiMaxTokens",
                    "anthropic": "anthropicMaxTokens",
                    "aws": "awsMaxTokens",
                }[input_variant]
            assert returned_invocation_parameters.get(out_key) == v, (
                k,
                v,
                returned_invocation_parameters,
            )
        assert latest_prompt_version.pop("tools") == expected_tools_output
        assert latest_prompt_version.pop("responseFormat") == expected_rf_output
        assert isinstance(latest_prompt_version.pop("id"), str)

        # Verify messages
        template = latest_prompt_version.pop("template")
        assert len(template["messages"]) == 1
        message = template["messages"][0]
        assert message.pop("role") == "USER"
        content = message.pop("content")
        assert len(content) == 1
        part = content[0]
        text = part.pop("text")
        assert text.pop("text") == "hello world"
        assert not text
        assert not part
        assert not message
        assert not template["messages"][0]
        assert not latest_prompt_version
        assert not data

    async def test_create_chat_prompt_version_fails_with_nonexistent_prompt_id(
        self, db: DbSessionFactory, gql_client: AsyncGraphQLClient
    ) -> None:
        variables = {
            "input": {
                "promptId": str(GlobalID("Prompt", "100")),
                "promptVersion": {
                    "description": "prompt-version-description",
                    "templateFormat": "MUSTACHE",
                    "template": {
                        "messages": [
                            {"role": "USER", "content": [{"text": {"text": "hello world"}}]}
                        ]
                    },
                    "invocationParameters": {"openai": {"temperature": 0.4}},
                    "modelProvider": "OPENAI",
                    "modelName": "o1-mini",
                },
            }
        }
        result = await gql_client.execute(self.CREATE_CHAT_PROMPT_VERSION_MUTATION, variables)
        assert len(result.errors) == 1
        assert "not found" in result.errors[0].message
        assert result.data is None

    @pytest.mark.parametrize(
        "variables",
        [
            pytest.param(
                {
                    "input": {
                        "promptId": str(GlobalID("Prompt", "1")),
                        "promptVersion": {
                            "description": "prompt-version-description",
                            "templateFormat": "MUSTACHE",
                            "template": {"messages": [{"role": "USER", "content": "hello world"}]},
                            "invocationParameters": {"openai": {"temperature": 0.4}},
                            "modelProvider": "OPENAI",
                            "modelName": "o1-mini",
                        },
                    }
                },
                id="invalid-template-messages",
            ),
            pytest.param(
                {
                    "input": {
                        "promptId": str(GlobalID("Prompt", "1")),
                        "promptVersion": {
                            "description": "prompt-version-description",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {
                                        "role": "USER",
                                        "content": [{"text": {"text": "hello world"}}],
                                    }
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.4}},
                            "modelProvider": "OPENAI",
                            "modelName": "o1-mini",
                            "tools": [
                                {"definition": ["foo", "bar"]}
                            ],  # definition should be a dict
                        },
                    }
                },
                id="invalid-tools",
            ),
            pytest.param(
                {
                    "input": {
                        "promptId": str(GlobalID("Prompt", "1")),
                        "promptVersion": {
                            "description": "prompt-version-description",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {
                                        "role": "USER",
                                        "content": [{"text": {"text": "hello world"}}],
                                    }
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.4}},
                            "modelProvider": "anthropic",  # lowercase → invalid enum
                            "modelName": "claude-2",
                            "tools": {
                                "tools": [
                                    {
                                        "function": {
                                            "name": "get_weather",
                                            "description": "Get the current weather in a given location",
                                            "parameters": {
                                                "type": "object",
                                                "properties": {
                                                    "location": {
                                                        "type": "string",
                                                        "description": "The city and state, e.g. San Francisco, CA",
                                                    },
                                                    "unit": {
                                                        "type": "string",
                                                        "enum": ["celsius", "fahrenheit"],
                                                        "description": 'The unit of temperature, either "celsius" or "fahrenheit"',
                                                    },
                                                },
                                                "required": ["location"],
                                            },
                                        },
                                    }
                                ],
                                "toolChoice": None,
                            },
                        },
                    }
                },
                id="with-invalid-anthropic-tools",
            ),
        ],
    )
    async def test_create_chat_prompt_version_fails_with_invalid_input(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
        variables: dict[str, Any],
    ) -> None:
        # Create initial prompt
        create_prompt_result = await gql_client.execute(
            self.CREATE_CHAT_PROMPT_MUTATION,
            {
                "input": {
                    "name": "prompt-name",
                    "description": "prompt-description",
                    "promptVersion": {
                        "description": "initial-version",
                        "templateFormat": "MUSTACHE",
                        "template": {
                            "messages": [
                                {
                                    "role": "USER",
                                    "content": [{"text": {"text": "initial"}}],
                                }
                            ]
                        },
                        "invocationParameters": {"openai": {"temperature": 0.4}},
                        "modelProvider": "OPENAI",
                        "modelName": "o1-mini",
                    },
                }
            },
        )
        assert not create_prompt_result.errors

        # Try to create invalid prompt version
        result = await gql_client.execute(self.CREATE_CHAT_PROMPT_VERSION_MUTATION, variables)
        assert len(result.errors) == 1
        assert result.data is None

    @pytest.mark.parametrize(
        "variables, initial_prompt_variables",
        [
            pytest.param(
                {
                    "input": {
                        "name": "prompt-name-copy",
                        "description": "new prompt-description",
                        "promptId": str(GlobalID("Prompt", "1")),
                    }
                },
                {
                    "input": {
                        "name": "prompt-name",
                        "description": "prompt-description",
                        "promptVersion": {
                            "description": "initial-version",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {
                                        "role": "USER",
                                        "content": [{"text": {"text": "initial"}}],
                                    }
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.4}},
                            "modelProvider": "OPENAI",
                            "modelName": "o1-mini",
                        },
                    }
                },
                id="with-valid-input",
            ),
            pytest.param(
                {
                    "input": {
                        "name": "prompt-name-copy",
                        "description": "new prompt-description",
                        "metadata": {"cloned": True, "source": "original"},
                        "promptId": str(GlobalID("Prompt", "1")),
                    }
                },
                {
                    "input": {
                        "name": "prompt-name",
                        "description": "prompt-description",
                        "metadata": {"environment": "staging", "version": "2.0"},
                        "promptVersion": {
                            "description": "initial-version",
                            "metadata": {
                                "agent": "support",
                                "dependencies": ["retriever", "answerer"],
                            },
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {
                                        "role": "USER",
                                        "content": [{"text": {"text": "initial"}}],
                                    }
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.4}},
                            "modelProvider": "OPENAI",
                            "modelName": "o1-mini",
                        },
                    }
                },
                id="with-metadata-override",
            ),
        ],
    )
    async def test_clone_prompt_succeeds_with_valid_input(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
        variables: dict[str, Any],
        initial_prompt_variables: dict[str, Any],
    ) -> None:
        # create initial prompt
        create_prompt_result = await gql_client.execute(
            self.CREATE_CHAT_PROMPT_MUTATION, initial_prompt_variables
        )
        assert not create_prompt_result.errors
        assert create_prompt_result.data is not None

        # clone prompt
        result = await gql_client.execute(self.CLONE_PROMPT_MUTATION, variables)

        created_prompt = create_prompt_result.data["createChatPrompt"]
        created_prompt_version = created_prompt["promptVersions"]["edges"][0]["promptVersion"]

        # assert prompt and prompt versions were cloned
        # prompt id, prompt version ids, dates, should be different
        # everything else should be the same
        assert result.data is not None
        data = result.data["clonePrompt"]
        assert data.pop("id") != created_prompt["id"]
        assert data.pop("name") != created_prompt["name"]
        assert data.pop("createdAt") is not None
        assert data.pop("description") != created_prompt["description"]
        # Metadata should be overridden if provided, otherwise copied from original
        expected_metadata = variables["input"].get("metadata", created_prompt["metadata"])
        assert data.pop("metadata") == expected_metadata
        cloned_prompt_version = data["promptVersions"]["edges"][0].pop("promptVersion")
        assert cloned_prompt_version.pop("id") != created_prompt_version["id"]
        assert cloned_prompt_version.pop("description") == created_prompt_version["description"]
        assert cloned_prompt_version.pop("createdAt") is not None
        assert cloned_prompt_version.pop("user") is None
        assert cloned_prompt_version.pop("templateType") == created_prompt_version["templateType"]
        assert (
            cloned_prompt_version.pop("templateFormat") == created_prompt_version["templateFormat"]
        )
        assert (
            cloned_prompt_version.pop("invocationParameters")
            == created_prompt_version["invocationParameters"]
        )
        assert cloned_prompt_version.pop("modelProvider") == created_prompt_version["modelProvider"]
        assert cloned_prompt_version.pop("modelName") == created_prompt_version["modelName"]
        assert cloned_prompt_version.pop("metadata") == created_prompt_version["metadata"]
        assert cloned_prompt_version.pop("template") == created_prompt_version["template"]
        assert cloned_prompt_version.pop("tools") == created_prompt_version["tools"]
        assert (
            cloned_prompt_version.pop("responseFormat") == created_prompt_version["responseFormat"]
        )
        assert not data["promptVersions"]["edges"][0]
        assert not cloned_prompt_version
        assert data.pop("promptVersions") is not None
        assert not data

    @pytest.mark.parametrize(
        "variables, initial_prompt_variables",
        [
            pytest.param(
                {
                    "input": {
                        "name": "prompt-name",
                        "description": "new prompt-description",
                        "promptId": str(GlobalID("Prompt", "1")),
                    }
                },
                {
                    "input": {
                        "name": "prompt-name",
                        "description": "prompt-description",
                        "promptVersion": {
                            "description": "initial-version",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {
                                        "role": "USER",
                                        "content": [{"text": {"text": "initial"}}],
                                    }
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.4}},
                            "modelProvider": "OPENAI",
                            "modelName": "o1-mini",
                        },
                    }
                },
                id="with-duplicate-name",
            ),
        ],
    )
    async def test_clone_prompt_fails_with_duplicate_name(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
        variables: dict[str, Any],
        initial_prompt_variables: dict[str, Any],
    ) -> None:
        # create initial prompt
        create_prompt_result = await gql_client.execute(
            self.CREATE_CHAT_PROMPT_MUTATION, initial_prompt_variables
        )
        assert not create_prompt_result.errors

        # clone prompt
        result = await gql_client.execute(self.CLONE_PROMPT_MUTATION, variables)
        assert len(result.errors) == 1
        assert (
            f"A prompt named '{variables['input']['name']}' already exists"
            in result.errors[0].message
        )
        assert result.data is None

    PATCH_PROMPT_MUTATION = """
      mutation PatchPromptMutation($input: PatchPromptInput!) {
        patchPrompt(input: $input) {
          id
          name
          description
          metadata
        }
      }
    """

    @pytest.mark.parametrize(
        "variables, initial_prompt_variables, expected_description, expected_metadata",
        [
            pytest.param(
                {
                    "input": {
                        "promptId": str(GlobalID("Prompt", "1")),
                        "description": "updated description",
                        "metadata": {"env": "staging", "version": "2.0"},
                    }
                },
                {
                    "input": {
                        "name": "test-prompt",
                        "description": "original description",
                        "metadata": {"env": "prod", "version": "1.0"},
                        "promptVersion": {
                            "description": "v1",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {"role": "USER", "content": [{"text": {"text": "test"}}]}
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.5}},
                            "modelProvider": "OPENAI",
                            "modelName": "gpt-4o",
                        },
                    }
                },
                "updated description",
                {"env": "staging", "version": "2.0"},
                id="update-both-fields",
            ),
            pytest.param(
                {
                    "input": {
                        "promptId": str(GlobalID("Prompt", "1")),
                        "description": "only description updated",
                    }
                },
                {
                    "input": {
                        "name": "test-prompt",
                        "description": "original description",
                        "metadata": {"env": "prod"},
                        "promptVersion": {
                            "description": "v1",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {"role": "USER", "content": [{"text": {"text": "test"}}]}
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.5}},
                            "modelProvider": "OPENAI",
                            "modelName": "gpt-4o",
                        },
                    }
                },
                "only description updated",
                {"env": "prod"},  # metadata unchanged
                id="update-description-only",
            ),
            pytest.param(
                {
                    "input": {
                        "promptId": str(GlobalID("Prompt", "1")),
                        "metadata": {"new": "metadata"},
                    }
                },
                {
                    "input": {
                        "name": "test-prompt",
                        "description": "original description",
                        "metadata": {"env": "prod"},
                        "promptVersion": {
                            "description": "v1",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {"role": "USER", "content": [{"text": {"text": "test"}}]}
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.5}},
                            "modelProvider": "OPENAI",
                            "modelName": "gpt-4o",
                        },
                    }
                },
                "original description",  # description unchanged
                {"new": "metadata"},
                id="update-metadata-only",
            ),
            pytest.param(
                {
                    "input": {
                        "promptId": str(GlobalID("Prompt", "1")),
                        "description": None,
                        "metadata": None,
                    }
                },
                {
                    "input": {
                        "name": "test-prompt",
                        "description": "original description",
                        "metadata": {"env": "prod"},
                        "promptVersion": {
                            "description": "v1",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {"role": "USER", "content": [{"text": {"text": "test"}}]}
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.5}},
                            "modelProvider": "OPENAI",
                            "modelName": "gpt-4o",
                        },
                    }
                },
                None,  # cleared to null
                {},  # cleared to empty dict
                id="clear-both-with-null",
            ),
            pytest.param(
                {
                    "input": {
                        "promptId": str(GlobalID("Prompt", "1")),
                        "metadata": None,
                    }
                },
                {
                    "input": {
                        "name": "test-prompt",
                        "description": "original description",
                        "metadata": {"env": "prod"},
                        "promptVersion": {
                            "description": "v1",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {"role": "USER", "content": [{"text": {"text": "test"}}]}
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.5}},
                            "modelProvider": "OPENAI",
                            "modelName": "gpt-4o",
                        },
                    }
                },
                "original description",  # unchanged
                {},  # cleared
                id="clear-metadata-only",
            ),
        ],
    )
    async def test_patch_prompt_succeeds_with_valid_input(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
        variables: dict[str, Any],
        initial_prompt_variables: dict[str, Any],
        expected_description: Optional[str],
        expected_metadata: dict[str, Any],
    ) -> None:
        # Create initial prompt
        create_result = await gql_client.execute(
            self.CREATE_CHAT_PROMPT_MUTATION, initial_prompt_variables
        )
        assert not create_result.errors
        assert create_result.data is not None

        # Patch the prompt
        result = await gql_client.execute(self.PATCH_PROMPT_MUTATION, variables)
        assert not result.errors
        assert result.data is not None

        data = result.data["patchPrompt"]
        assert data["name"] == initial_prompt_variables["input"]["name"]
        assert data["description"] == expected_description
        assert data["metadata"] == expected_metadata
        assert isinstance(data["id"], str)

    async def test_patch_prompt_fails_with_no_fields(
        self, db: DbSessionFactory, gql_client: AsyncGraphQLClient
    ) -> None:
        # Create initial prompt
        create_result = await gql_client.execute(
            self.CREATE_CHAT_PROMPT_MUTATION,
            {
                "input": {
                    "name": "test-prompt",
                    "description": "original",
                    "promptVersion": {
                        "description": "v1",
                        "templateFormat": "MUSTACHE",
                        "template": {
                            "messages": [{"role": "USER", "content": [{"text": {"text": "test"}}]}]
                        },
                        "invocationParameters": {"openai": {"temperature": 0.5}},
                        "modelProvider": "OPENAI",
                        "modelName": "gpt-4o",
                    },
                }
            },
        )
        assert not create_result.errors

        # Try to patch with no fields
        result = await gql_client.execute(
            self.PATCH_PROMPT_MUTATION,
            {"input": {"promptId": str(GlobalID("Prompt", "1"))}},
        )
        assert len(result.errors) == 1
        assert "No fields provided to update" in result.errors[0].message
        assert result.data is None

    async def test_patch_prompt_fails_with_nonexistent_prompt(
        self, db: DbSessionFactory, gql_client: AsyncGraphQLClient
    ) -> None:
        result = await gql_client.execute(
            self.PATCH_PROMPT_MUTATION,
            {
                "input": {
                    "promptId": str(GlobalID("Prompt", "999")),
                    "description": "test",
                }
            },
        )
        assert len(result.errors) == 1
        assert "not found" in result.errors[0].message.lower()
        assert result.data is None

    @pytest.mark.parametrize(
        "variables, initial_prompt_variables, expected_description, expected_metadata",
        [
            pytest.param(
                {
                    "input": {
                        "name": "cloned-prompt",
                        "promptId": str(GlobalID("Prompt", "1")),
                    }
                },
                {
                    "input": {
                        "name": "original-prompt",
                        "description": "original description",
                        "metadata": {"env": "prod", "version": "1.0"},
                        "promptVersion": {
                            "description": "v1",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {"role": "USER", "content": [{"text": {"text": "test"}}]}
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.5}},
                            "modelProvider": "OPENAI",
                            "modelName": "gpt-4o",
                        },
                    }
                },
                "original description",  # inherited
                {"env": "prod", "version": "1.0"},  # inherited
                id="clone-inherit-both-fields",
            ),
            pytest.param(
                {
                    "input": {
                        "name": "cloned-prompt",
                        "promptId": str(GlobalID("Prompt", "1")),
                        "description": None,
                    }
                },
                {
                    "input": {
                        "name": "original-prompt",
                        "description": "original description",
                        "metadata": {"env": "prod"},
                        "promptVersion": {
                            "description": "v1",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {"role": "USER", "content": [{"text": {"text": "test"}}]}
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.5}},
                            "modelProvider": "OPENAI",
                            "modelName": "gpt-4o",
                        },
                    }
                },
                None,  # cleared to null
                {"env": "prod"},  # inherited
                id="clone-clear-description-inherit-metadata",
            ),
            pytest.param(
                {
                    "input": {
                        "name": "cloned-prompt",
                        "promptId": str(GlobalID("Prompt", "1")),
                        "metadata": None,
                    }
                },
                {
                    "input": {
                        "name": "original-prompt",
                        "description": "original description",
                        "metadata": {"env": "prod"},
                        "promptVersion": {
                            "description": "v1",
                            "templateFormat": "MUSTACHE",
                            "template": {
                                "messages": [
                                    {"role": "USER", "content": [{"text": {"text": "test"}}]}
                                ]
                            },
                            "invocationParameters": {"openai": {"temperature": 0.5}},
                            "modelProvider": "OPENAI",
                            "modelName": "gpt-4o",
                        },
                    }
                },
                "original description",  # inherited
                {},  # cleared
                id="clone-inherit-description-clear-metadata",
            ),
        ],
    )
    async def test_clone_prompt_unset_semantics(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
        variables: dict[str, Any],
        initial_prompt_variables: dict[str, Any],
        expected_description: Optional[str],
        expected_metadata: dict[str, Any],
    ) -> None:
        # Create initial prompt
        create_result = await gql_client.execute(
            self.CREATE_CHAT_PROMPT_MUTATION, initial_prompt_variables
        )
        assert not create_result.errors
        assert create_result.data is not None

        # Clone the prompt
        result = await gql_client.execute(self.CLONE_PROMPT_MUTATION, variables)
        assert not result.errors
        assert result.data is not None

        data = result.data["clonePrompt"]
        assert data["name"] == variables["input"]["name"]
        assert data["description"] == expected_description
        assert data["metadata"] == expected_metadata
        assert isinstance(data["id"], str)

    DELETE_PROMPT_MUTATION = """
      mutation DeletePromptMutation($input: DeletePromptInput!) {
        deletePrompt(input: $input) {
          query {
            prompts(first: 50) {
              edges {
                node {
                  id
                }
              }
            }
          }
        }
      }
    """

    async def test_delete_prompt_succeeds_for_unused_prompt(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        async with db() as session:
            prompt = models.Prompt(name=Identifier("unused-prompt"))
            session.add(prompt)
            await session.flush()
            prompt_rowid = prompt.id

        result = await gql_client.execute(
            self.DELETE_PROMPT_MUTATION,
            {"input": {"promptId": str(GlobalID("Prompt", str(prompt_rowid)))}},
        )
        assert not result.errors
        assert result.data is not None

        async with db() as session:
            assert await session.scalar(select(models.Prompt).filter_by(id=prompt_rowid)) is None

    async def test_delete_prompt_fails_with_not_found(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        missing_id = str(GlobalID("Prompt", "999999"))
        result = await gql_client.execute(
            self.DELETE_PROMPT_MUTATION,
            {"input": {"promptId": missing_id}},
        )
        assert len(result.errors) == 1
        assert f"Prompt with ID '{missing_id}' not found" in result.errors[0].message
        assert result.data is None

    @pytest.mark.parametrize(
        "evaluator_names, expected_message",
        [
            pytest.param(
                ["correctness-eval"],
                "Cannot delete prompt because it is used by LLM evaluator 'correctness-eval'",
                id="single-evaluator",
            ),
            pytest.param(
                ["zeta-eval", "alpha-eval"],
                "Cannot delete prompt because it is used by LLM evaluators: 'alpha-eval', 'zeta-eval'",
                id="multiple-evaluators",
            ),
        ],
    )
    async def test_delete_prompt_fails_with_conflict_when_used_by_llm_evaluator(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
        monkeypatch: pytest.MonkeyPatch,
        evaluator_names: list[str],
        expected_message: str,
    ) -> None:
        monkeypatch.setenv(ENV_PHOENIX_MASK_INTERNAL_SERVER_ERRORS, "true")
        async with db() as session:
            prompt = models.Prompt(name=Identifier("evaluator-prompt"))
            session.add(prompt)
            await session.flush()
            prompt_rowid = prompt.id
            session.add_all(
                [
                    models.LLMEvaluator(
                        name=Identifier(name),
                        prompt_id=prompt_rowid,
                        output_configs=[],
                    )
                    for name in evaluator_names
                ]
            )

        result = await gql_client.execute(
            self.DELETE_PROMPT_MUTATION,
            {"input": {"promptId": str(GlobalID("Prompt", str(prompt_rowid)))}},
        )
        assert len(result.errors) == 1
        assert result.errors[0].message == expected_message
        assert result.data is None

        async with db() as session:
            assert (
                await session.scalar(select(models.Prompt).filter_by(id=prompt_rowid)) is not None
            )

    async def test_delete_prompt_fails_with_conflict_on_integrity_error_race(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from phoenix.server.api.helpers.prompts.delete_helpers import (
            get_prompt_referencing_llm_evaluator_names,
        )

        monkeypatch.setenv(ENV_PHOENIX_MASK_INTERNAL_SERVER_ERRORS, "true")
        async with db() as session:
            prompt = models.Prompt(name=Identifier("race-prompt"))
            session.add(prompt)
            await session.flush()
            prompt_rowid = prompt.id
            session.add(
                models.LLMEvaluator(
                    name=Identifier("race-eval"),
                    prompt_id=prompt_rowid,
                    output_configs=[],
                )
            )

        calls = 0

        async def _simulate_race(*, session: Any, prompt_id: int) -> list[str]:
            nonlocal calls
            calls += 1
            if calls == 1:
                return []
            return await get_prompt_referencing_llm_evaluator_names(
                session=session, prompt_id=prompt_id
            )

        monkeypatch.setattr(
            "phoenix.server.api.mutations.prompt_mutations.get_prompt_referencing_llm_evaluator_names",
            _simulate_race,
        )
        result = await gql_client.execute(
            self.DELETE_PROMPT_MUTATION,
            {"input": {"promptId": str(GlobalID("Prompt", str(prompt_rowid)))}},
        )
        assert len(result.errors) == 1
        assert (
            result.errors[0].message
            == "Cannot delete prompt because it is used by LLM evaluator 'race-eval'"
        )
        assert result.data is None
        assert calls == 2


@pytest.mark.usefixtures("webhooks_enabled")
async def test_every_tag_mutation_makes_its_delivery(
    auth_app: FastAPI,
    admin_secret_client: httpx2.AsyncClient,
) -> None:
    event_bus = _get_event_bus(auth_app)
    webhook = _add_webhook(event_bus)
    gql_client = AsyncGraphQLClient(admin_secret_client)

    async def execute(mutation: str, input_type: str, input: dict[str, Any]) -> dict[str, Any]:
        result = await gql_client.execute(
            f"mutation($input: {input_type}!) {{ {mutation} }}", {"input": input}
        )
        assert result.data and not result.errors, result.errors
        payload: dict[str, Any] = next(iter(result.data.values()))
        return payload

    prompt_version = {
        "templateFormat": "MUSTACHE",
        "template": {"messages": [{"role": "USER", "content": [{"text": {"text": "{{q}}"}}]}]},
        "invocationParameters": {"openai": {}},
        "modelProvider": "OPENAI",
        "modelName": "gpt-4o",
    }
    set_tag = "setPromptVersionTag(input: $input) { promptVersionTag { id } }"
    prompt = await execute(
        "createChatPrompt(input: $input) { id version { id } versionTags { id } }",
        "CreateChatPromptInput",
        {
            "name": "qa",
            "promptVersion": prompt_version,
            "tags": [{"name": "production", "description": "live"}, {"name": "staging"}],
        },
    )
    first_version_id = prompt["version"]["id"]
    production_id, staging_id = (tag["id"] for tag in prompt["versionTags"])
    prompt = await execute(
        "createChatPromptVersion(input: $input) { id version { id } }",
        "CreateChatPromptVersionInput",
        {
            "promptId": prompt["id"],
            "promptVersion": prompt_version,
            "tags": [{"name": "production"}],
        },
    )
    second_version_id = prompt["version"]["id"]
    for version_id, description in [
        (second_version_id, "live"),
        (second_version_id, "serves traffic"),
        (first_version_id, None),
    ]:
        await execute(
            set_tag,
            "SetPromptVersionTagInput",
            {"promptVersionId": version_id, "name": "production", "description": description},
        )
    await execute(
        "deletePromptVersionTag(input: $input) { prompt { id } }",
        "DeletePromptVersionTagInput",
        {"promptVersionTagId": production_id},
    )
    await execute(
        "deletePrompt(input: $input) { __typename }",
        "DeletePromptInput",
        {"promptId": prompt["id"]},
    )

    def expected_event(
        action: str, name: str, version_id: str, description: Optional[str]
    ) -> dict[str, Any]:
        return {
            "type": f"prompt_version_tag.{action}",
            "resource_type": "prompt_version_tag",
            "action": action,
            "actor": _admin_secret_actor(),
            "data": {
                "prompt_version_tag": {
                    "id": {"production": production_id, "staging": staging_id}[name],
                    "name": name,
                    "description": description,
                    "prompt_version_id": version_id,
                },
                "prompt_version": {"id": version_id},
                "prompt": {"id": prompt["id"], "name": "qa"},
            },
        }

    assert _get_delivered_payloads(event_bus, webhook_id=webhook.id) == _unordered(
        [
            expected_event("created", "production", first_version_id, "live"),
            expected_event("created", "staging", first_version_id, None),
            expected_event("updated", "production", second_version_id, "live"),
            expected_event("updated", "production", second_version_id, "serves traffic"),
            expected_event("updated", "production", first_version_id, "serves traffic"),
            expected_event("deleted", "production", first_version_id, "serves traffic"),
            expected_event("deleted", "staging", first_version_id, None),
        ]
    )
