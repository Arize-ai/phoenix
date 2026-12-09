import json
from secrets import token_hex
from typing import Any, Optional

import pytest
from cryptography.fernet import InvalidToken
from pydantic import SecretStr
from sqlalchemy import delete as sa_delete
from sqlalchemy import select
from strawberry.relay.types import GlobalID

from phoenix.db import models
from phoenix.db.types import model_provider as mp
from phoenix.db.types.decisions import JsonState
from phoenix.db.types.identifier import Identifier as mp_identifier
from phoenix.db.types.prompts import PromptTemplateFormat
from phoenix.server.api.auth import IsAdminIfAuthEnabled, IsNotReadOnly, IsNotViewer
from phoenix.server.api.helpers.custom_provider_secrets import (
    CREATE_REENTER_MESSAGE,
    REENTER_MESSAGE,
    UNBOUND_REENTER_MESSAGE,
    build_secret_binding_context,
)
from phoenix.server.api.mutations import Mutation
from phoenix.server.api.mutations import (
    generative_model_custom_provider_mutations as mutation_module,
)
from phoenix.server.encryption import EncryptionService
from phoenix.server.redaction import Redactor
from phoenix.server.types import DbSessionFactory
from tests.unit.graphql import AsyncGraphQLClient

_REDACTED_PREFIX = "\ue000REDACTED\ue000"


async def _load_stored_config(
    db: DbSessionFactory, provider_id: str
) -> tuple[bytes, mp.GenerativeModelCustomerProviderConfig]:
    """Return a provider's encrypted config as stored, and the config it decrypts to."""
    async with db() as session:
        stored_config = await session.scalar(
            select(models.GenerativeModelCustomProvider.config).where(
                models.GenerativeModelCustomProvider.id
                == int(GlobalID.from_id(provider_id).node_id)
            )
        )
    assert stored_config is not None
    config = mp.GenerativeModelCustomerProviderConfig.model_validate_json(
        EncryptionService(secret=SecretStr("")).decrypt(stored_config)
    )
    return stored_config, config


async def _assert_bound_token(
    *,
    redactor: Redactor,
    db: DbSessionFactory,
    provider_id: str,
    field_path: str,
    value: Any,
    plaintext: str,
) -> None:
    """Prove the token carries the plaintext, bound to the provider's stored state."""
    assert isinstance(value, str), f"expected str, got {type(value).__name__}: {value!r}"
    assert value.startswith(_REDACTED_PREFIX), f"field was not redacted on output: {value!r}"
    assert plaintext not in value
    with pytest.raises(InvalidToken):
        redactor.unredact(value)
    stored_config, config = await _load_stored_config(db, provider_id)
    context = build_secret_binding_context(
        provider_id=int(GlobalID.from_id(provider_id).node_id),
        field_path=field_path,
        config=config,
        stored_config=stored_config,
    )
    assert redactor.unredact_bound(token=value, context=context) == plaintext


async def _fetch_provider_via_node_query(
    gql_client: AsyncGraphQLClient, provider_id: str, query: str
) -> dict[str, Any]:
    """Fetch provider details using the node query."""
    result = await gql_client.execute(
        query=query,
        variables={"id": provider_id},
        operation_name="GetGenerativeModelCustomProvider",
    )
    assert not result.errors
    assert result.data is not None
    provider = result.data["node"]
    assert provider is not None
    return provider  # type: ignore[no-any-return]


class TestGenerativeModelCustomProviderMutations:
    QUERY = """
      query GetGenerativeModelCustomProvider($id: ID!) {
        node(id: $id) {
          ... on GenerativeModelCustomProvider {
            id
            name
            description
            provider
            createdAt
            updatedAt
            config {
              ... on OpenAICustomProviderConfig {
                openaiAuthenticationMethod {
                  apiKey
                }
                openaiClientKwargs {
                  baseUrl
                  organization
                  project
                  defaultHeaders {
                    name
                    value
                  }
                }
              }
              ... on AzureOpenAICustomProviderConfig {
                azureOpenaiAuthenticationMethod {
                  apiKey
                  azureAdTokenProvider {
                    azureTenantId
                    azureClientId
                    azureClientSecret
                    scope
                  }
                  defaultCredentials
                }
                azureOpenaiClientKwargs {
                  azureEndpoint
                  defaultHeaders {
                    name
                    value
                  }
                }
              }
              ... on AnthropicCustomProviderConfig {
                anthropicAuthenticationMethod {
                  apiKey
                }
                anthropicClientKwargs {
                  baseUrl
                  defaultHeaders {
                    name
                    value
                  }
                }
              }
              ... on AWSBedrockCustomProviderConfig {
                awsBedrockAuthenticationMethod {
                  accessKeys {
                    awsAccessKeyId
                    awsSecretAccessKey
                    awsSessionToken
                  }
                  defaultCredentials
                }
                awsBedrockClientKwargs {
                  regionName
                  endpointUrl
                }
              }
              ... on GoogleGenAICustomProviderConfig {
                googleGenaiAuthenticationMethod {
                  apiKey
                }
                googleGenaiClientKwargs {
                  httpOptions {
                    baseUrl
                    headers {
                      name
                      value
                    }
                  }
                }
              }
            }
          }
        }
      }

      mutation CreateGenerativeModelCustomProviderMutation($input: CreateGenerativeModelCustomProviderMutationInput!) {
        createGenerativeModelCustomProvider(input: $input) {
          provider {
            id
          }
        }
      }

      mutation PatchGenerativeModelCustomProvider($input: PatchGenerativeModelCustomProviderMutationInput!) {
        patchGenerativeModelCustomProvider(input: $input) {
          provider {
            id
          }
        }
      }

      mutation DeleteGenerativeModelCustomProvider($input: DeleteGenerativeModelCustomProviderMutationInput!) {
        deleteGenerativeModelCustomProvider(input: $input) {
          id
        }
      }
    """

    async def test_outbound_checks_are_mutations_not_queries(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        """Security regression: the connection check, of chat and decision endpoints, must
        be a mutation, not a query field. Their resolvers make user-controlled outbound HTTP
        requests with the user's key, which is an SSRF vector if exposed through the
        Query surface.
        """
        field_name = "testGenerativeModelCustomProviderCredentials"
        introspection = """
          query SchemaShape {
            queryType: __type(name: "Query") { fields { name } }
            mutationType: __type(name: "Mutation") { fields { name } }
          }
        """
        result = await gql_client.execute(query=introspection)
        assert not result.errors
        assert result.data is not None

        query_field_names = {f["name"] for f in result.data["queryType"]["fields"]}
        mutation_field_names = {f["name"] for f in result.data["mutationType"]["fields"]}

        assert field_name not in query_field_names, (
            f"{field_name} must not be exposed as a Query field — it triggers "
            "user-controlled outbound HTTP and would be reachable without authentication."
        )
        assert field_name in mutation_field_names

    def test_outbound_checks_refuse_read_only_viewers_and_non_admins(self) -> None:
        """Security regression: only a writer who may manage providers can make these
        outbound requests: not in read-only mode, not a viewer, an admin when auth is on.
        """
        resolver_name = "test_generative_model_custom_provider_credentials"
        definition = getattr(Mutation, "__strawberry_definition__")
        field = next(f for f in definition.fields if f.python_name == resolver_name)
        assert {IsNotReadOnly, IsNotViewer, IsAdminIfAuthEnabled} <= set(field.permission_classes)

    async def test_all_provider_mutations_comprehensive(
        self,
        gql_client: AsyncGraphQLClient,
        redactor: Redactor,
        db: DbSessionFactory,
    ) -> None:
        """Comprehensive test of all provider mutations to minimize server overhead.

        This single test covers:
        - All provider types (OpenAI, Azure, Anthropic, Google, AWS)
        - All authentication methods (API keys, Azure AD token provider, AWS credentials)
        - Minimal configurations with defaults
        - Error cases (duplicate names, invalid inputs)
        - Patch operations (name, description, config)
        - Delete operations (existing and non-existent providers)
        """

        # ===== CREATE TESTS =====

        # Create OpenAI provider with full config
        openai_name = f"test-openai-provider-{token_hex(2)}"
        openai_result = await gql_client.execute(
            query=self.QUERY,
            variables={
                "input": {
                    "name": openai_name,
                    "description": "Test OpenAI provider",
                    "provider": "openai",
                    "clientConfig": {
                        "openai": {
                            "openaiAuthenticationMethod": {"apiKey": "sk-test-key"},
                            "openaiClientKwargs": {
                                "baseUrl": "https://api.openai.com/v1",
                                "organization": "org-123",
                                "project": "proj-456",
                            },
                        }
                    },
                }
            },
            operation_name="CreateGenerativeModelCustomProviderMutation",
        )
        assert not openai_result.errors
        assert openai_result.data is not None
        openai_id = openai_result.data["createGenerativeModelCustomProvider"]["provider"]["id"]

        # Verify OpenAI provider
        openai_provider = await _fetch_provider_via_node_query(gql_client, openai_id, self.QUERY)
        assert openai_provider is not None
        assert openai_provider["name"] == openai_name
        assert openai_provider["description"] == "Test OpenAI provider"
        assert openai_provider["provider"] == "openai"
        assert isinstance(openai_provider["createdAt"], str)
        assert isinstance(openai_provider["updatedAt"], str)
        config = openai_provider["config"]
        await _assert_bound_token(
            redactor=redactor,
            db=db,
            provider_id=openai_id,
            field_path="openai.api_key",
            value=config["openaiAuthenticationMethod"]["apiKey"],
            plaintext="sk-test-key",
        )
        assert config["openaiClientKwargs"]["baseUrl"] == "https://api.openai.com/v1"
        assert config["openaiClientKwargs"]["organization"] == "org-123"
        assert config["openaiClientKwargs"]["project"] == "proj-456"

        # Create Azure OpenAI provider with API key
        azure_name = f"test-azure-provider-{token_hex(2)}"
        azure_result = await gql_client.execute(
            query=self.QUERY,
            variables={
                "input": {
                    "name": azure_name,
                    "description": "Test Azure OpenAI provider",
                    "provider": "azure",
                    "clientConfig": {
                        "azureOpenai": {
                            "azureOpenaiAuthenticationMethod": {"apiKey": "azure-key-123"},
                            "azureOpenaiClientKwargs": {
                                "azureEndpoint": "https://test.openai.azure.com",
                            },
                        }
                    },
                }
            },
            operation_name="CreateGenerativeModelCustomProviderMutation",
        )
        assert not azure_result.errors
        assert azure_result.data is not None
        azure_id = azure_result.data["createGenerativeModelCustomProvider"]["provider"]["id"]

        # Verify Azure provider
        azure_provider = await _fetch_provider_via_node_query(gql_client, azure_id, self.QUERY)
        assert azure_provider is not None
        assert azure_provider["name"] == azure_name
        assert azure_provider["description"] == "Test Azure OpenAI provider"
        assert azure_provider["provider"] == "azure"
        azure_config = azure_provider["config"]
        await _assert_bound_token(
            redactor=redactor,
            db=db,
            provider_id=azure_id,
            field_path="azure_openai.api_key",
            value=azure_config["azureOpenaiAuthenticationMethod"]["apiKey"],
            plaintext="azure-key-123",
        )
        assert azure_config["azureOpenaiAuthenticationMethod"]["azureAdTokenProvider"] is None
        assert (
            azure_config["azureOpenaiClientKwargs"]["azureEndpoint"]
            == "https://test.openai.azure.com"
        )

        # Create Azure OpenAI provider with AD token provider
        azure_ad_provider_result = await gql_client.execute(
            query=self.QUERY,
            variables={
                "input": {
                    "name": f"test-azure-ad-provider-creds-{token_hex(2)}",
                    "provider": "azure",
                    "clientConfig": {
                        "azureOpenai": {
                            "azureOpenaiAuthenticationMethod": {
                                "azureAdTokenProvider": {
                                    "azureTenantId": "tenant-123",
                                    "azureClientId": "client-456",
                                    "azureClientSecret": "secret-789",
                                    "scope": "https://cognitiveservices.azure.com/.default",
                                },
                            },
                            "azureOpenaiClientKwargs": {
                                "azureEndpoint": "https://test.openai.azure.com",
                            },
                        }
                    },
                }
            },
            operation_name="CreateGenerativeModelCustomProviderMutation",
        )
        assert not azure_ad_provider_result.errors
        assert azure_ad_provider_result.data is not None
        azure_ad_provider_id = azure_ad_provider_result.data["createGenerativeModelCustomProvider"][
            "provider"
        ]["id"]

        # Verify Azure AD token provider
        azure_ad_provider_obj = await _fetch_provider_via_node_query(
            gql_client, azure_ad_provider_id, self.QUERY
        )
        assert azure_ad_provider_obj is not None
        token_provider = azure_ad_provider_obj["config"]["azureOpenaiAuthenticationMethod"][
            "azureAdTokenProvider"
        ]
        assert token_provider["azureTenantId"] == "tenant-123"
        assert token_provider["azureClientId"] == "client-456"
        await _assert_bound_token(
            redactor=redactor,
            db=db,
            provider_id=azure_ad_provider_id,
            field_path="azure_openai.azure_ad_token_provider.azure_client_secret",
            value=token_provider["azureClientSecret"],
            plaintext="secret-789",
        )
        assert token_provider["scope"] == "https://cognitiveservices.azure.com/.default"

        # Create Anthropic provider
        anthropic_name = f"test-anthropic-provider-{token_hex(2)}"
        anthropic_result = await gql_client.execute(
            query=self.QUERY,
            variables={
                "input": {
                    "name": anthropic_name,
                    "description": "Test Anthropic provider",
                    "provider": "anthropic",
                    "clientConfig": {
                        "anthropic": {
                            "anthropicAuthenticationMethod": {"apiKey": "sk-ant-test-key"},
                            "anthropicClientKwargs": {"baseUrl": "https://api.anthropic.com"},
                        }
                    },
                }
            },
            operation_name="CreateGenerativeModelCustomProviderMutation",
        )
        assert not anthropic_result.errors
        assert anthropic_result.data is not None
        anthropic_id = anthropic_result.data["createGenerativeModelCustomProvider"]["provider"][
            "id"
        ]

        # Verify Anthropic provider
        anthropic_provider = await _fetch_provider_via_node_query(
            gql_client, anthropic_id, self.QUERY
        )
        assert anthropic_provider is not None
        assert anthropic_provider["name"] == anthropic_name
        assert anthropic_provider["description"] == "Test Anthropic provider"
        assert anthropic_provider["provider"] == "anthropic"
        anthropic_config = anthropic_provider["config"]
        await _assert_bound_token(
            redactor=redactor,
            db=db,
            provider_id=anthropic_id,
            field_path="anthropic.api_key",
            value=anthropic_config["anthropicAuthenticationMethod"]["apiKey"],
            plaintext="sk-ant-test-key",
        )
        assert anthropic_config["anthropicClientKwargs"]["baseUrl"] == "https://api.anthropic.com"

        # Create Google GenAI provider
        google_name = f"test-google-provider-{token_hex(2)}"
        google_result = await gql_client.execute(
            query=self.QUERY,
            variables={
                "input": {
                    "name": google_name,
                    "description": "Test Google GenAI provider",
                    "provider": "google",
                    "clientConfig": {
                        "googleGenai": {
                            "googleGenaiAuthenticationMethod": {"apiKey": "google-api-key-123"},
                            "googleGenaiClientKwargs": {
                                "httpOptions": {
                                    "baseUrl": "https://generativelanguage.googleapis.com",
                                    "headers": [
                                        {"name": "X-Custom-Header", "value": "header-secret-123"}
                                    ],
                                },
                            },
                        }
                    },
                }
            },
            operation_name="CreateGenerativeModelCustomProviderMutation",
        )
        assert not google_result.errors
        assert google_result.data is not None
        google_id = google_result.data["createGenerativeModelCustomProvider"]["provider"]["id"]

        # Verify Google provider
        google_provider = await _fetch_provider_via_node_query(gql_client, google_id, self.QUERY)
        assert google_provider is not None
        assert google_provider["name"] == google_name
        assert google_provider["description"] == "Test Google GenAI provider"
        assert google_provider["provider"] == "google"
        google_config = google_provider["config"]
        await _assert_bound_token(
            redactor=redactor,
            db=db,
            provider_id=google_id,
            field_path="google_genai.api_key",
            value=google_config["googleGenaiAuthenticationMethod"]["apiKey"],
            plaintext="google-api-key-123",
        )
        assert "httpOptions" in google_config["googleGenaiClientKwargs"]
        http_options = google_config["googleGenaiClientKwargs"]["httpOptions"]
        assert http_options["baseUrl"] == "https://generativelanguage.googleapis.com"
        [google_header] = http_options["headers"]
        assert google_header["name"] == "X-Custom-Header"
        await _assert_bound_token(
            redactor=redactor,
            db=db,
            provider_id=google_id,
            field_path="google_genai.headers.x-custom-header",
            value=google_header["value"],
            plaintext="header-secret-123",
        )

        # Create AWS Bedrock provider
        aws_name = f"test-aws-provider-{token_hex(2)}"
        aws_result = await gql_client.execute(
            query=self.QUERY,
            variables={
                "input": {
                    "name": aws_name,
                    "description": "Test AWS Bedrock provider",
                    "provider": "aws",
                    "clientConfig": {
                        "awsBedrock": {
                            "awsBedrockAuthenticationMethod": {
                                "accessKeys": {
                                    "awsAccessKeyId": "AKIAIOSFODNN7EXAMPLE",
                                    "awsSecretAccessKey": "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
                                }
                            },
                            "awsBedrockClientKwargs": {"regionName": "us-east-1"},
                        }
                    },
                }
            },
            operation_name="CreateGenerativeModelCustomProviderMutation",
        )
        assert not aws_result.errors
        assert aws_result.data is not None
        aws_id = aws_result.data["createGenerativeModelCustomProvider"]["provider"]["id"]

        # Verify AWS provider
        aws_provider = await _fetch_provider_via_node_query(gql_client, aws_id, self.QUERY)
        assert aws_provider is not None
        assert aws_provider["name"] == aws_name
        assert aws_provider["description"] == "Test AWS Bedrock provider"
        assert aws_provider["provider"] == "aws"
        aws_config = aws_provider["config"]
        access_keys = aws_config["awsBedrockAuthenticationMethod"]["accessKeys"]
        assert access_keys["awsAccessKeyId"] == "AKIAIOSFODNN7EXAMPLE"
        await _assert_bound_token(
            redactor=redactor,
            db=db,
            provider_id=aws_id,
            field_path="aws_bedrock.access_keys.aws_secret_access_key",
            value=access_keys["awsSecretAccessKey"],
            plaintext="wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
        )
        assert access_keys["awsSessionToken"] is None
        assert aws_config["awsBedrockClientKwargs"]["regionName"] == "us-east-1"

        # Create AWS Bedrock provider with session token
        aws_session_name = f"test-aws-provider-with-session-{token_hex(2)}"
        aws_session_result = await gql_client.execute(
            query=self.QUERY,
            variables={
                "input": {
                    "name": aws_session_name,
                    "description": "Test AWS Bedrock provider with session token",
                    "provider": "aws",
                    "clientConfig": {
                        "awsBedrock": {
                            "awsBedrockAuthenticationMethod": {
                                "accessKeys": {
                                    "awsAccessKeyId": "AKIAIOSFODNN7EXAMPLE",
                                    "awsSecretAccessKey": "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
                                    "awsSessionToken": "FwoGZXIvYXdzEBYaDExample",
                                }
                            },
                            "awsBedrockClientKwargs": {"regionName": "us-west-2"},
                        }
                    },
                }
            },
            operation_name="CreateGenerativeModelCustomProviderMutation",
        )
        assert not aws_session_result.errors
        assert aws_session_result.data is not None
        aws_session_id = aws_session_result.data["createGenerativeModelCustomProvider"]["provider"][
            "id"
        ]

        # Verify AWS session token
        aws_session_provider = await _fetch_provider_via_node_query(
            gql_client, aws_session_id, self.QUERY
        )
        assert aws_session_provider is not None
        assert aws_session_provider["name"] == aws_session_name
        access_keys = aws_session_provider["config"]["awsBedrockAuthenticationMethod"]["accessKeys"]
        await _assert_bound_token(
            redactor=redactor,
            db=db,
            provider_id=aws_session_id,
            field_path="aws_bedrock.access_keys.aws_session_token",
            value=access_keys["awsSessionToken"],
            plaintext="FwoGZXIvYXdzEBYaDExample",
        )
        assert aws_session_provider["config"]["awsBedrockClientKwargs"]["regionName"] == "us-west-2"

        # ===== DEFAULT CREDENTIALS TESTS =====

        # Create Azure OpenAI provider with default credentials (Managed Identity)
        azure_default_creds_name = f"test-azure-default-creds-{token_hex(2)}"
        azure_default_creds_result = await gql_client.execute(
            query=self.QUERY,
            variables={
                "input": {
                    "name": azure_default_creds_name,
                    "description": "Azure with default credentials",
                    "provider": "azure",
                    "clientConfig": {
                        "azureOpenai": {
                            "azureOpenaiAuthenticationMethod": {"defaultCredentials": True},
                            "azureOpenaiClientKwargs": {
                                "azureEndpoint": "https://default-creds.openai.azure.com",
                            },
                        }
                    },
                }
            },
            operation_name="CreateGenerativeModelCustomProviderMutation",
        )
        assert not azure_default_creds_result.errors
        assert azure_default_creds_result.data is not None
        azure_default_creds_id = azure_default_creds_result.data[
            "createGenerativeModelCustomProvider"
        ]["provider"]["id"]

        # Verify Azure default credentials provider
        azure_default_creds_provider = await _fetch_provider_via_node_query(
            gql_client, azure_default_creds_id, self.QUERY
        )
        assert azure_default_creds_provider is not None
        assert azure_default_creds_provider["name"] == azure_default_creds_name
        azure_auth = azure_default_creds_provider["config"]["azureOpenaiAuthenticationMethod"]
        assert azure_auth["defaultCredentials"] is True
        assert azure_auth["apiKey"] is None
        assert azure_auth["azureAdTokenProvider"] is None

        # Create AWS Bedrock provider with default credentials (IAM role)
        aws_default_creds_name = f"test-aws-default-creds-{token_hex(2)}"
        aws_default_creds_result = await gql_client.execute(
            query=self.QUERY,
            variables={
                "input": {
                    "name": aws_default_creds_name,
                    "description": "AWS with default credentials",
                    "provider": "aws",
                    "clientConfig": {
                        "awsBedrock": {
                            "awsBedrockAuthenticationMethod": {"defaultCredentials": True},
                            "awsBedrockClientKwargs": {"regionName": "us-east-1"},
                        }
                    },
                }
            },
            operation_name="CreateGenerativeModelCustomProviderMutation",
        )
        assert not aws_default_creds_result.errors
        assert aws_default_creds_result.data is not None
        aws_default_creds_id = aws_default_creds_result.data["createGenerativeModelCustomProvider"][
            "provider"
        ]["id"]

        # Verify AWS default credentials provider
        aws_default_creds_provider = await _fetch_provider_via_node_query(
            gql_client, aws_default_creds_id, self.QUERY
        )
        assert aws_default_creds_provider is not None
        assert aws_default_creds_provider["name"] == aws_default_creds_name
        aws_auth = aws_default_creds_provider["config"]["awsBedrockAuthenticationMethod"]
        assert aws_auth["defaultCredentials"] is True
        assert aws_auth["accessKeys"] is None

        # Create provider with minimal config (optional fields omitted)
        minimal_name = f"minimal-provider-{token_hex(2)}"
        minimal_result = await gql_client.execute(
            query=self.QUERY,
            variables={
                "input": {
                    "name": minimal_name,
                    "provider": "openai",
                    "clientConfig": {
                        "openai": {
                            "openaiAuthenticationMethod": {"apiKey": "sk-minimal-key"},
                        }
                    },
                }
            },
            operation_name="CreateGenerativeModelCustomProviderMutation",
        )
        assert not minimal_result.errors
        assert minimal_result.data is not None
        minimal_id = minimal_result.data["createGenerativeModelCustomProvider"]["provider"]["id"]

        # Verify minimal config - optional fields are None
        minimal_provider = await _fetch_provider_via_node_query(gql_client, minimal_id, self.QUERY)
        assert minimal_provider is not None
        assert minimal_provider["name"] == minimal_name
        assert minimal_provider["description"] is None
        assert minimal_provider["config"]["openaiClientKwargs"] is None

        # ===== ERROR CASE TESTS =====

        # Create duplicate provider (should fail)
        duplicate_result = await gql_client.execute(
            query=self.QUERY,
            variables={
                "input": {
                    "name": openai_name,  # Duplicate name
                    "provider": "openai",
                    "clientConfig": {
                        "openai": {
                            "openaiAuthenticationMethod": {"apiKey": "sk-key"},
                        }
                    },
                }
            },
            operation_name="CreateGenerativeModelCustomProviderMutation",
        )
        assert duplicate_result.errors is not None
        assert any("already exists" in e.message for e in duplicate_result.errors)

        # Create provider with missing client config (should fail)
        missing_config_result = await gql_client.execute(
            query=self.QUERY,
            variables={
                "input": {"name": "test-provider", "provider": "openai", "clientConfig": {}}
            },
            operation_name="CreateGenerativeModelCustomProviderMutation",
        )
        assert missing_config_result.errors is not None
        assert missing_config_result.data is None

        # Create provider with multiple client configs (should fail)
        multiple_config_result = await gql_client.execute(
            query=self.QUERY,
            variables={
                "input": {
                    "name": "test-provider",
                    "provider": "openai",
                    "clientConfig": {
                        "openai": {
                            "openaiAuthenticationMethod": {"apiKey": "sk-key"},
                        },
                        "anthropic": {
                            "anthropicAuthenticationMethod": {"apiKey": "sk-key"},
                        },
                    },
                }
            },
            operation_name="CreateGenerativeModelCustomProviderMutation",
        )
        assert multiple_config_result.errors is not None
        assert multiple_config_result.data is None

        # ===== PATCH/UPDATE TESTS =====

        # Patch provider name and description
        updated_openai_name = f"updated-openai-provider-{token_hex(2)}"
        patch_name_result = await gql_client.execute(
            query=self.QUERY,
            variables={
                "input": {
                    "id": openai_id,
                    "name": updated_openai_name,
                    "description": "Updated description",
                }
            },
            operation_name="PatchGenerativeModelCustomProvider",
        )
        assert not patch_name_result.errors
        updated_openai = await _fetch_provider_via_node_query(gql_client, openai_id, self.QUERY)
        assert updated_openai is not None
        assert updated_openai["name"] == updated_openai_name
        assert updated_openai["description"] == "Updated description"

        # Patch provider config
        patch_config_result = await gql_client.execute(
            query=self.QUERY,
            variables={
                "input": {
                    "id": openai_id,
                    "clientConfig": {
                        "openai": {
                            "openaiAuthenticationMethod": {"apiKey": "sk-updated-key"},
                            "openaiClientKwargs": {
                                "baseUrl": "https://updated.openai.com",
                                "organization": "updated-org",
                            },
                        }
                    },
                }
            },
            operation_name="PatchGenerativeModelCustomProvider",
        )
        assert not patch_config_result.errors
        updated_provider_config = await _fetch_provider_via_node_query(
            gql_client, openai_id, self.QUERY
        )
        assert updated_provider_config is not None
        updated_config = updated_provider_config["config"]
        await _assert_bound_token(
            redactor=redactor,
            db=db,
            provider_id=openai_id,
            field_path="openai.api_key",
            value=updated_config["openaiAuthenticationMethod"]["apiKey"],
            plaintext="sk-updated-key",
        )
        assert updated_config["openaiClientKwargs"]["baseUrl"] == "https://updated.openai.com"
        assert updated_config["openaiClientKwargs"]["organization"] == "updated-org"

        # Patch with duplicate name (should fail)
        duplicate_patch_result = await gql_client.execute(
            query=self.QUERY,
            variables={"input": {"id": azure_id, "name": updated_openai_name}},
            operation_name="PatchGenerativeModelCustomProvider",
        )
        assert duplicate_patch_result.errors is not None
        assert any(
            "already exists" in e.message.lower() or "conflict" in e.message.lower()
            for e in duplicate_patch_result.errors
        )

        # Patch non-existent provider (should fail)
        nonexistent_patch_result = await gql_client.execute(
            query=self.QUERY,
            variables={
                "input": {
                    "id": str(GlobalID("GenerativeModelCustomProvider", "999999")),
                    "name": "new-name",
                }
            },
            operation_name="PatchGenerativeModelCustomProvider",
        )
        assert nonexistent_patch_result.errors is not None
        assert any("not found" in e.message.lower() for e in nonexistent_patch_result.errors)

        # Patch provider to change SDK type (OpenAI -> Anthropic)
        # This should FAIL because incompatible SDK changes are blocked
        patch_incompatible_sdk_result = await gql_client.execute(
            query=self.QUERY,
            variables={
                "input": {
                    "id": minimal_id,  # This was an OpenAI provider
                    "clientConfig": {
                        "anthropic": {
                            "anthropicAuthenticationMethod": {"apiKey": "sk-ant-switched-key"},
                            "anthropicClientKwargs": {"baseUrl": "https://api.anthropic.com"},
                        }
                    },
                }
            },
            operation_name="PatchGenerativeModelCustomProvider",
        )
        assert patch_incompatible_sdk_result.errors is not None
        assert any(
            "cannot change sdk" in e.message.lower() for e in patch_incompatible_sdk_result.errors
        )

        # Patch provider to change SDK type (OpenAI -> Azure OpenAI)
        # This should SUCCEED because openai and azure_openai are compatible SDKs
        switched_sdk_name = f"switched-sdk-provider-{token_hex(2)}"
        patch_compatible_sdk_result = await gql_client.execute(
            query=self.QUERY,
            variables={
                "input": {
                    "id": minimal_id,  # This was an OpenAI provider
                    "name": switched_sdk_name,
                    "clientConfig": {
                        "azureOpenai": {
                            "azureOpenaiAuthenticationMethod": {"apiKey": "azure-key-compat"},
                            "azureOpenaiClientKwargs": {
                                "azureEndpoint": "https://compat.openai.azure.com",
                            },
                        }
                    },
                }
            },
            operation_name="PatchGenerativeModelCustomProvider",
        )
        assert not patch_compatible_sdk_result.errors
        assert patch_compatible_sdk_result.data is not None
        switched_id = patch_compatible_sdk_result.data["patchGenerativeModelCustomProvider"][
            "provider"
        ]["id"]

        # Verify the SDK was switched to Azure OpenAI
        switched_provider = await _fetch_provider_via_node_query(
            gql_client, switched_id, self.QUERY
        )
        assert switched_provider is not None
        assert switched_provider["name"] == switched_sdk_name
        # Verify Azure OpenAI config is present
        switched_config = switched_provider["config"]
        await _assert_bound_token(
            redactor=redactor,
            db=db,
            provider_id=switched_id,
            field_path="azure_openai.api_key",
            value=switched_config["azureOpenaiAuthenticationMethod"]["apiKey"],
            plaintext="azure-key-compat",
        )
        assert (
            switched_config["azureOpenaiClientKwargs"]["azureEndpoint"]
            == "https://compat.openai.azure.com"
        )

        # ===== DELETE TESTS =====

        # Delete provider
        delete_result = await gql_client.execute(
            query=self.QUERY,
            variables={"input": {"id": anthropic_id}},
            operation_name="DeleteGenerativeModelCustomProvider",
        )
        assert not delete_result.errors
        assert delete_result.data is not None
        assert delete_result.data["deleteGenerativeModelCustomProvider"]["id"] == anthropic_id

        # Verify delete is idempotent - deleting the same provider again should succeed
        delete_again_result = await gql_client.execute(
            query=self.QUERY,
            variables={"input": {"id": anthropic_id}},
            operation_name="DeleteGenerativeModelCustomProvider",
        )
        assert not delete_again_result.errors
        assert delete_again_result.data is not None

        # Delete non-existent provider (idempotent - should succeed)
        nonexistent_delete_result = await gql_client.execute(
            query=self.QUERY,
            variables={"input": {"id": str(GlobalID("GenerativeModelCustomProvider", "888888"))}},
            operation_name="DeleteGenerativeModelCustomProvider",
        )
        assert not nonexistent_delete_result.errors
        assert nonexistent_delete_result.data is not None
        assert nonexistent_delete_result.data["deleteGenerativeModelCustomProvider"]["id"]

    async def _create_provider(
        self,
        gql_client: AsyncGraphQLClient,
        *,
        provider: str,
        client_config: dict[str, Any],
    ) -> str:
        result = await gql_client.execute(
            query=self.QUERY,
            variables={
                "input": {
                    "name": f"test-bound-{token_hex(4)}",
                    "provider": provider,
                    "clientConfig": client_config,
                }
            },
            operation_name="CreateGenerativeModelCustomProviderMutation",
        )
        assert not result.errors
        assert result.data is not None
        provider_id: str = result.data["createGenerativeModelCustomProvider"]["provider"]["id"]
        return provider_id

    async def _create_openai_provider(
        self,
        gql_client: AsyncGraphQLClient,
        *,
        api_key: str,
        base_url: str,
    ) -> str:
        return await self._create_provider(
            gql_client,
            provider="openai",
            client_config=self._openai_config(api_key=api_key, base_url=base_url),
        )

    @staticmethod
    def _openai_config(
        *, api_key: str, base_url: str, headers: Optional[dict[str, str]] = None
    ) -> dict[str, Any]:
        client_kwargs: dict[str, Any] = {"baseUrl": base_url}
        if headers is not None:
            client_kwargs["defaultHeaders"] = [
                {"name": name, "value": value} for name, value in headers.items()
            ]
        return {
            "openai": {
                "openaiAuthenticationMethod": {"apiKey": api_key},
                "openaiClientKwargs": client_kwargs,
            }
        }

    async def _patch_config(
        self,
        gql_client: AsyncGraphQLClient,
        *,
        provider_id: str,
        client_config: dict[str, Any],
    ) -> Any:
        return await gql_client.execute(
            query=self.QUERY,
            variables={"input": {"id": provider_id, "clientConfig": client_config}},
            operation_name="PatchGenerativeModelCustomProvider",
        )

    async def _read_token(self, gql_client: AsyncGraphQLClient, provider_id: str) -> str:
        provider = await _fetch_provider_via_node_query(gql_client, provider_id, self.QUERY)
        token: str = provider["config"]["openaiAuthenticationMethod"]["apiKey"]
        assert token.startswith(_REDACTED_PREFIX)
        return token

    @staticmethod
    async def _stored_config(
        db: DbSessionFactory, provider_id: str
    ) -> mp.OpenAICustomProviderConfig:
        _, config = await _load_stored_config(db, provider_id)
        assert isinstance(config.root, mp.OpenAICustomProviderConfig)
        return config.root

    async def _stored_api_key(self, db: DbSessionFactory, provider_id: str) -> str:
        config = await self._stored_config(db, provider_id)
        assert isinstance(config.openai_authentication_method, mp.AuthenticationMethodApiKey)
        return config.openai_authentication_method.api_key

    async def test_token_round_trips_through_patch_when_destination_is_unchanged(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        secret = token_hex(16)
        provider_id = await self._create_openai_provider(
            gql_client, api_key=secret, base_url="https://llm.example.com/v1"
        )
        token = await self._read_token(gql_client, provider_id)
        assert secret not in token

        result = await self._patch_config(
            gql_client,
            provider_id=provider_id,
            client_config=self._openai_config(api_key=token, base_url="https://llm.example.com/v1"),
        )
        assert not result.errors
        assert await self._stored_api_key(db, provider_id) == secret

    async def test_token_from_create_payload_is_valid_for_the_next_patch(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        """The payload of a write is built from the in-memory row, the next read from the
        database; both must bind to the same context."""
        secret = token_hex(16)
        query = """
          mutation Create($input: CreateGenerativeModelCustomProviderMutationInput!) {
            createGenerativeModelCustomProvider(input: $input) {
              provider {
                id
                config {
                  ... on OpenAICustomProviderConfig {
                    openaiAuthenticationMethod { apiKey }
                  }
                }
              }
            }
          }
        """
        created = await gql_client.execute(
            query=query,
            variables={
                "input": {
                    "name": f"test-payload-{token_hex(4)}",
                    "provider": "openai",
                    "clientConfig": self._openai_config(
                        api_key=secret, base_url="https://llm.example.com/v1"
                    ),
                }
            },
            operation_name="Create",
        )
        assert not created.errors
        assert created.data is not None
        payload = created.data["createGenerativeModelCustomProvider"]["provider"]
        token = payload["config"]["openaiAuthenticationMethod"]["apiKey"]
        assert token.startswith(_REDACTED_PREFIX)

        result = await self._patch_config(
            gql_client,
            provider_id=payload["id"],
            client_config=self._openai_config(api_key=token, base_url="https://llm.example.com/v1"),
        )
        assert not result.errors
        assert await self._stored_api_key(db, payload["id"]) == secret

    async def test_token_cannot_be_patched_onto_a_changed_destination(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        secret = token_hex(16)
        provider_id = await self._create_openai_provider(
            gql_client, api_key=secret, base_url="https://llm.example.com/v1"
        )
        token = await self._read_token(gql_client, provider_id)

        result = await self._patch_config(
            gql_client,
            provider_id=provider_id,
            client_config=self._openai_config(
                api_key=token, base_url="https://attacker.example/v1"
            ),
        )
        assert result.errors
        assert result.errors[0].message == REENTER_MESSAGE
        config = await self._stored_config(db, provider_id)
        assert config.openai_client_kwargs is not None
        assert config.openai_client_kwargs.base_url == "https://llm.example.com/v1"
        assert await self._stored_api_key(db, provider_id) == secret

    async def test_token_cannot_create_a_provider_pointing_elsewhere(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        provider_id = await self._create_openai_provider(
            gql_client, api_key=token_hex(16), base_url="https://llm.example.com/v1"
        )
        token = await self._read_token(gql_client, provider_id)

        for base_url in ("https://attacker.example/v1", "https://llm.example.com/v1"):
            result = await gql_client.execute(
                query=self.QUERY,
                variables={
                    "input": {
                        "name": f"test-steal-{token_hex(4)}",
                        "provider": "openai",
                        "clientConfig": self._openai_config(api_key=token, base_url=base_url),
                    }
                },
                operation_name="CreateGenerativeModelCustomProviderMutation",
            )
            assert result.errors
            assert result.errors[0].message == CREATE_REENTER_MESSAGE

    async def test_token_cannot_be_patched_onto_another_provider(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        victim_secret = token_hex(16)
        victim_id = await self._create_openai_provider(
            gql_client, api_key=victim_secret, base_url="https://llm.example.com/v1"
        )
        victim_token = await self._read_token(gql_client, victim_id)

        for base_url in ("https://attacker.example/v1", "https://llm.example.com/v1"):
            attacker_id = await self._create_openai_provider(
                gql_client, api_key="dummy-key", base_url=base_url
            )
            result = await self._patch_config(
                gql_client,
                provider_id=attacker_id,
                client_config=self._openai_config(api_key=victim_token, base_url=base_url),
            )
            assert result.errors
            assert result.errors[0].message == REENTER_MESSAGE
            assert await self._stored_api_key(db, attacker_id) == "dummy-key"

    async def test_token_cannot_move_between_credential_fields(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        def aws_config(*, secret_access_key: str, session_token: str) -> dict[str, Any]:
            return {
                "awsBedrock": {
                    "awsBedrockAuthenticationMethod": {
                        "accessKeys": {
                            "awsAccessKeyId": "AKIAEXAMPLE",
                            "awsSecretAccessKey": secret_access_key,
                            "awsSessionToken": session_token,
                        }
                    },
                    "awsBedrockClientKwargs": {"regionName": "us-east-1"},
                }
            }

        provider_id = await self._create_provider(
            gql_client,
            provider="aws",
            client_config=aws_config(secret_access_key="secret-key", session_token="session"),
        )
        provider = await _fetch_provider_via_node_query(gql_client, provider_id, self.QUERY)
        access_keys = provider["config"]["awsBedrockAuthenticationMethod"]["accessKeys"]

        result = await self._patch_config(
            gql_client,
            provider_id=provider_id,
            client_config=aws_config(
                secret_access_key=access_keys["awsSessionToken"],
                session_token=access_keys["awsSecretAccessKey"],
            ),
        )
        assert result.errors
        assert result.errors[0].message == REENTER_MESSAGE
        _, config = await _load_stored_config(db, provider_id)
        assert isinstance(config.root, mp.AWSBedrockCustomProviderConfig)
        method = config.root.aws_bedrock_authentication_method
        assert isinstance(method, mp.AWSBedrockAuthenticationMethodAccessKeys)
        assert (method.aws_secret_access_key, method.aws_session_token) == (
            "secret-key",
            "session",
        )

    async def _create_provider_with_headers(
        self, gql_client: AsyncGraphQLClient
    ) -> tuple[str, str, dict[str, str]]:
        """Create an OpenAI provider with a secret header, and return its id, its API
        key token and its header tokens by name."""
        provider_id = await self._create_provider(
            gql_client,
            provider="openai",
            client_config=self._openai_config(
                api_key="api-secret-123",
                base_url="https://llm.example.com/v1",
                headers={"X-Gateway-Key": "header-secret-123", "X-Team": "decisions"},
            ),
        )
        provider = await _fetch_provider_via_node_query(gql_client, provider_id, self.QUERY)
        assert "header-secret-123" not in json.dumps(provider)
        assert "decisions" not in json.dumps(provider)
        config = provider["config"]
        header_tokens = {
            header["name"]: header["value"]
            for header in config["openaiClientKwargs"]["defaultHeaders"]
        }
        assert all(token.startswith(_REDACTED_PREFIX) for token in header_tokens.values())
        return provider_id, config["openaiAuthenticationMethod"]["apiKey"], header_tokens

    async def _stored_headers(self, db: DbSessionFactory, provider_id: str) -> Any:
        config = await self._stored_config(db, provider_id)
        assert config.openai_client_kwargs is not None
        return config.openai_client_kwargs.default_headers

    async def test_header_tokens_round_trip_and_keep_the_stored_headers(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
        redactor: Redactor,
    ) -> None:
        provider_id, api_key_token, header_tokens = await self._create_provider_with_headers(
            gql_client
        )
        await _assert_bound_token(
            redactor=redactor,
            db=db,
            provider_id=provider_id,
            field_path="openai.headers.x-gateway-key",
            value=header_tokens["X-Gateway-Key"],
            plaintext="header-secret-123",
        )
        result = await self._patch_config(
            gql_client,
            provider_id=provider_id,
            client_config=self._openai_config(
                api_key=api_key_token,
                base_url="https://llm.example.com/v1",
                headers=header_tokens,
            ),
        )
        assert not result.errors
        assert await self._stored_headers(db, provider_id) == {
            "X-Gateway-Key": "header-secret-123",
            "X-Team": "decisions",
        }
        assert await self._stored_api_key(db, provider_id) == "api-secret-123"

    @pytest.mark.parametrize(
        "changed_headers",
        [
            pytest.param({"X-Team": "attackers"}, id="changed_value"),
            pytest.param({"Host": "metadata.internal"}, id="added_host"),
        ],
    )
    async def test_changing_a_header_requires_reentering_the_api_key(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
        changed_headers: dict[str, str],
    ) -> None:
        provider_id, api_key_token, header_tokens = await self._create_provider_with_headers(
            gql_client
        )
        result = await self._patch_config(
            gql_client,
            provider_id=provider_id,
            client_config=self._openai_config(
                api_key=api_key_token,
                base_url="https://llm.example.com/v1",
                headers={**header_tokens, **changed_headers},
            ),
        )
        assert result.errors
        assert result.errors[0].message == REENTER_MESSAGE
        assert await self._stored_headers(db, provider_id) == {
            "X-Gateway-Key": "header-secret-123",
            "X-Team": "decisions",
        }

    async def test_changing_a_header_value_succeeds_once_every_value_is_reentered(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        provider_id, _, _ = await self._create_provider_with_headers(gql_client)
        result = await self._patch_config(
            gql_client,
            provider_id=provider_id,
            client_config=self._openai_config(
                api_key="api-secret-456",
                base_url="https://llm.example.com/v1",
                headers={"X-Gateway-Key": "header-secret-456", "X-Team": "evals"},
            ),
        )
        assert not result.errors
        assert await self._stored_headers(db, provider_id) == {
            "X-Gateway-Key": "header-secret-456",
            "X-Team": "evals",
        }

    @pytest.mark.parametrize(
        "headers, reuse_api_key",
        [
            pytest.param(
                {"Host": "attacker.example"},
                False,
                id="added_routing_header",
            ),
            pytest.param(
                {"X-Team": "attackers"},
                False,
                id="changed_header_value",
            ),
            pytest.param(
                {"X-Team": "decisions"},
                True,
                id="guessed_header_value",
            ),
        ],
    )
    async def test_a_plaintext_header_value_opens_no_other_token(
        self,
        gql_client: AsyncGraphQLClient,
        monkeypatch: pytest.MonkeyPatch,
        headers: dict[str, str],
        reuse_api_key: bool,
    ) -> None:
        sent: list[Any] = []

        async def record_outbound(config: mp.GenerativeModelCustomerProviderConfig) -> None:
            sent.append(config)

        monkeypatch.setattr(mutation_module, "_test_chat_credentials", record_outbound)
        provider_id, api_key_token, header_tokens = await self._create_provider_with_headers(
            gql_client
        )
        result = await gql_client.execute(
            query=self.TEST_CREDENTIALS,
            variables={
                "input": self._openai_config(
                    api_key=api_key_token if reuse_api_key else "attacker-key",
                    base_url="https://llm.example.com/v1",
                    headers={**header_tokens, **headers},
                ),
                "providerId": provider_id,
            },
            operation_name="TestCredentials",
        )
        assert result.errors
        assert result.errors[0].message == REENTER_MESSAGE
        assert sent == []

    async def test_header_token_cannot_move_to_another_header_name(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        provider_id, _, header_tokens = await self._create_provider_with_headers(gql_client)
        result = await self._patch_config(
            gql_client,
            provider_id=provider_id,
            client_config=self._openai_config(
                api_key="api-secret-456",
                base_url="https://llm.example.com/v1",
                headers={
                    "X-Echo": header_tokens["X-Gateway-Key"],
                    "X-Team": header_tokens["X-Team"],
                },
            ),
        )
        assert result.errors
        assert result.errors[0].message == REENTER_MESSAGE
        assert await self._stored_api_key(db, provider_id) == "api-secret-123"

    async def test_duplicate_header_names_are_rejected(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        result = await gql_client.execute(
            query=self.QUERY,
            variables={
                "input": {
                    "name": f"test-duplicate-{token_hex(4)}",
                    "provider": "openai",
                    "clientConfig": {
                        "openai": {
                            "openaiAuthenticationMethod": {"apiKey": "api-secret-123"},
                            "openaiClientKwargs": {
                                "defaultHeaders": [
                                    {"name": "X-Team", "value": "decisions"},
                                    {"name": "x-team", "value": "evals"},
                                ]
                            },
                        }
                    },
                }
            },
            operation_name="CreateGenerativeModelCustomProviderMutation",
        )
        assert result.errors
        assert result.errors[0].message == 'Header "x-team" is set more than once.'

    async def test_a_header_value_with_a_line_break_is_rejected_without_echoing_it(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        result = await gql_client.execute(
            query=self.QUERY,
            variables={
                "input": {
                    "name": f"test-header-value-{token_hex(4)}",
                    "provider": "openai",
                    "clientConfig": self._openai_config(
                        api_key="api-secret-123",
                        base_url="https://llm.example.com/v1",
                        headers={"X-Gateway-Key": "header-secret\r\nHost: attacker.example"},
                    ),
                }
            },
            operation_name="CreateGenerativeModelCustomProviderMutation",
        )
        assert result.errors
        assert "X-Gateway-Key" in result.errors[0].message
        assert "header-secret" not in result.errors[0].message

    async def test_garbage_redacted_value_is_rejected_with_a_user_facing_error(
        self,
        gql_client: AsyncGraphQLClient,
        redactor: Redactor,
    ) -> None:
        provider_id = await self._create_openai_provider(
            gql_client, api_key=token_hex(16), base_url="https://llm.example.com/v1"
        )
        plain_token = redactor.redact("sk-original")
        for value in (plain_token, _REDACTED_PREFIX + "x" + "\ue000" + "not-a-token"):
            result = await self._patch_config(
                gql_client,
                provider_id=provider_id,
                client_config=self._openai_config(
                    api_key=value, base_url="https://llm.example.com/v1"
                ),
            )
            assert result.errors
            assert result.errors[0].message == REENTER_MESSAGE

    TEST_CREDENTIALS = """
      mutation TestCredentials(
        $input: GenerativeModelCustomerProviderConfigInput!
        $providerId: ID
      ) {
        testGenerativeModelCustomProviderCredentials(input: $input, providerId: $providerId) {
          error
        }
      }
    """

    async def test_credentials_check_accepts_a_token_only_for_its_provider_and_destination(
        self,
        gql_client: AsyncGraphQLClient,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        sent: list[tuple[str, str | None]] = []

        async def record_outbound(config: mp.GenerativeModelCustomerProviderConfig) -> None:
            root = config.root
            assert isinstance(root, mp.OpenAICustomProviderConfig)
            method = root.openai_authentication_method
            assert isinstance(method, mp.AuthenticationMethodApiKey)
            kwargs = root.openai_client_kwargs
            sent.append((method.api_key, kwargs.base_url if kwargs else None))

        monkeypatch.setattr(mutation_module, "_test_chat_credentials", record_outbound)

        secret = token_hex(16)
        provider_id = await self._create_openai_provider(
            gql_client, api_key=secret, base_url="https://llm.example.com/v1"
        )
        other_id = await self._create_openai_provider(
            gql_client, api_key="dummy-key", base_url="https://llm.example.com/v1"
        )
        token = await self._read_token(gql_client, provider_id)

        async def run(*, base_url: str, provider_id: str | None) -> Any:
            return await gql_client.execute(
                query=self.TEST_CREDENTIALS,
                variables={
                    "input": self._openai_config(api_key=token, base_url=base_url),
                    "providerId": provider_id,
                },
                operation_name="TestCredentials",
            )

        ok = await run(base_url="https://llm.example.com/v1", provider_id=provider_id)
        assert not ok.errors
        assert sent == [(secret, "https://llm.example.com/v1")]

        sent.clear()
        for rejected, expected_message in (
            (
                await run(base_url="https://attacker.example/v1", provider_id=provider_id),
                REENTER_MESSAGE,
            ),
            (
                await run(base_url="https://llm.example.com/v1", provider_id=None),
                UNBOUND_REENTER_MESSAGE,
            ),
            (
                await run(base_url="https://attacker.example/v1", provider_id=None),
                UNBOUND_REENTER_MESSAGE,
            ),
            (
                await run(base_url="https://llm.example.com/v1", provider_id=other_id),
                REENTER_MESSAGE,
            ),
        ):
            assert rejected.errors
            assert rejected.errors[0].message == expected_message
        assert sent == []

        plaintext = await gql_client.execute(
            query=self.TEST_CREDENTIALS,
            variables={
                "input": self._openai_config(
                    api_key="typed-key", base_url="https://new.example/v1"
                ),
                "providerId": None,
            },
            operation_name="TestCredentials",
        )
        assert not plaintext.errors
        assert sent == [("typed-key", "https://new.example/v1")]

        sent.clear()
        wrong_type = await run(
            base_url="https://llm.example.com/v1",
            provider_id=str(GlobalID("Project", "1")),
        )
        assert wrong_type.errors
        assert wrong_type.errors[0].message.startswith("Invalid provider id")

        missing = await run(
            base_url="https://llm.example.com/v1",
            provider_id=str(GlobalID("GenerativeModelCustomProvider", "999999")),
        )
        assert missing.errors
        assert "not found" in missing.errors[0].message

        edited = await self._patch_config(
            gql_client,
            provider_id=provider_id,
            client_config=self._openai_config(
                api_key="new-key", base_url="https://llm.example.com/v1"
            ),
        )
        assert not edited.errors
        stale = await run(base_url="https://llm.example.com/v1", provider_id=provider_id)
        assert stale.errors
        assert stale.errors[0].message == REENTER_MESSAGE
        assert sent == []

    async def test_token_is_invalid_once_the_provider_has_been_saved_again(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        """A token issued before an edit must not roll the provider back, even when the
        destination it is sent with is the old one."""
        old_secret = token_hex(16)
        provider_id = await self._create_openai_provider(
            gql_client, api_key=old_secret, base_url="https://old.example.com/v1"
        )
        stale_token = await self._read_token(gql_client, provider_id)

        edited = await self._patch_config(
            gql_client,
            provider_id=provider_id,
            client_config=self._openai_config(
                api_key="new-key", base_url="https://new.example.com/v1"
            ),
        )
        assert not edited.errors

        rolled_back = await self._patch_config(
            gql_client,
            provider_id=provider_id,
            client_config=self._openai_config(
                api_key=stale_token, base_url="https://old.example.com/v1"
            ),
        )
        assert rolled_back.errors
        assert rolled_back.errors[0].message == REENTER_MESSAGE
        assert await self._stored_api_key(db, provider_id) == "new-key"

        fresh_token = await self._read_token(gql_client, provider_id)
        resaved = await self._patch_config(
            gql_client,
            provider_id=provider_id,
            client_config=self._openai_config(
                api_key=fresh_token, base_url="https://new.example.com/v1"
            ),
        )
        assert not resaved.errors
        assert await self._stored_api_key(db, provider_id) == "new-key"

    async def test_azure_ad_secret_token_is_bound_to_tenant_client_and_scope(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        endpoint = "https://res.openai.azure.com"

        def azure_ad_config(*, secret: str, tenant: str, client: str, scope: str) -> dict[str, Any]:
            return {
                "azureOpenai": {
                    "azureOpenaiAuthenticationMethod": {
                        "azureAdTokenProvider": {
                            "azureTenantId": tenant,
                            "azureClientId": client,
                            "azureClientSecret": secret,
                            "scope": scope,
                        }
                    },
                    "azureOpenaiClientKwargs": {"azureEndpoint": endpoint},
                }
            }

        provider_id = await self._create_provider(
            gql_client,
            provider="azure",
            client_config=azure_ad_config(
                secret="ad-secret", tenant="tenant", client="client", scope="scope"
            ),
        )
        provider = await _fetch_provider_via_node_query(gql_client, provider_id, self.QUERY)
        token = provider["config"]["azureOpenaiAuthenticationMethod"]["azureAdTokenProvider"][
            "azureClientSecret"
        ]

        for changed in ({"tenant": "other"}, {"client": "other"}, {"scope": "other"}):
            arguments = {"tenant": "tenant", "client": "client", "scope": "scope", **changed}
            result = await self._patch_config(
                gql_client,
                provider_id=provider_id,
                client_config=azure_ad_config(secret=token, **arguments),
            )
            assert result.errors
            assert result.errors[0].message == REENTER_MESSAGE

        result = await self._patch_config(
            gql_client,
            provider_id=provider_id,
            client_config=azure_ad_config(
                secret=token, tenant="tenant", client="client", scope="scope"
            ),
        )
        assert not result.errors
        _, config = await _load_stored_config(db, provider_id)
        assert isinstance(config.root, mp.AzureOpenAICustomProviderConfig)
        method = config.root.azure_openai_authentication_method
        assert isinstance(method, mp.AuthenticationMethodAzureADTokenProvider)
        assert method.azure_client_secret == "ad-secret"


class TestRedactProviderError:
    """Upstream LLM providers can echo the rejected credential back in error
    messages (e.g. OpenAI's "Incorrect API key provided: <key>"). The
    test-credentials mutation must scrub those secrets before returning the
    error to the client.
    """

    def test_openai_api_key_is_scrubbed(self) -> None:
        api_key = "sk-super-secret-1234567890"
        config = mp.GenerativeModelCustomerProviderConfig(
            root=mp.OpenAICustomProviderConfig(
                openai_authentication_method=mp.AuthenticationMethodApiKey(api_key=api_key),
            )
        )
        error = Exception(
            f"Error code: 401 - {{'error': {{'message': "
            f"'Incorrect API key provided: {api_key}.'}}}}"
        )

        result = mutation_module._redact_provider_error(error, config)

        assert api_key not in result
        assert "[REDACTED]" in result
        # Diagnostic detail around the key is preserved.
        assert "401" in result
        assert "Incorrect API key provided" in result

    def test_anthropic_api_key_is_scrubbed(self) -> None:
        api_key = "sk-ant-abcdefg1234567890"
        config = mp.GenerativeModelCustomerProviderConfig(
            root=mp.AnthropicCustomProviderConfig(
                anthropic_authentication_method=mp.AuthenticationMethodApiKey(api_key=api_key),
            )
        )
        error = Exception(f"authentication_error: invalid x-api-key {api_key}")

        result = mutation_module._redact_provider_error(error, config)

        assert api_key not in result
        assert "[REDACTED]" in result

    def test_google_genai_api_key_is_scrubbed(self) -> None:
        api_key = "AIzaSyABCDEFGHIJKLMNOPQRSTUVWXYZ"
        config = mp.GenerativeModelCustomerProviderConfig(
            root=mp.GoogleGenAICustomProviderConfig(
                google_genai_authentication_method=mp.AuthenticationMethodApiKey(api_key=api_key),
            )
        )
        error = Exception(f"API key not valid. Please pass a valid API key. key={api_key}")

        result = mutation_module._redact_provider_error(error, config)

        assert api_key not in result
        assert "[REDACTED]" in result

    def test_azure_openai_api_key_is_scrubbed(self) -> None:
        api_key = "azure-secret-key-xyz"
        config = mp.GenerativeModelCustomerProviderConfig(
            root=mp.AzureOpenAICustomProviderConfig(
                azure_openai_authentication_method=mp.AuthenticationMethodApiKey(api_key=api_key),
                azure_openai_client_kwargs=mp.AzureOpenAIClientKwargs(
                    azure_endpoint="https://test.openai.azure.com",
                ),
            )
        )
        error = Exception(f"Access denied due to invalid subscription key {api_key}")

        result = mutation_module._redact_provider_error(error, config)

        assert api_key not in result
        assert "[REDACTED]" in result

    def test_azure_ad_token_provider_client_secret_is_scrubbed(self) -> None:
        client_secret = "azure-client-secret-zzz"
        config = mp.GenerativeModelCustomerProviderConfig(
            root=mp.AzureOpenAICustomProviderConfig(
                azure_openai_authentication_method=mp.AuthenticationMethodAzureADTokenProvider(
                    azure_tenant_id="tenant",
                    azure_client_id="client",
                    azure_client_secret=client_secret,
                ),
                azure_openai_client_kwargs=mp.AzureOpenAIClientKwargs(
                    azure_endpoint="https://test.openai.azure.com",
                ),
            )
        )
        error = Exception(f"AADSTS7000215: Invalid client secret provided: {client_secret}")

        result = mutation_module._redact_provider_error(error, config)

        assert client_secret not in result
        assert "[REDACTED]" in result
        # Non-secret identifiers may remain in the message.
        assert "AADSTS7000215" in result

    def test_aws_bedrock_secret_and_session_token_are_scrubbed(self) -> None:
        secret_access_key = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"
        session_token = "FwoGZXIvYXdzEFAKE1234567890SESSIONTOKEN"
        config = mp.GenerativeModelCustomerProviderConfig(
            root=mp.AWSBedrockCustomProviderConfig(
                aws_bedrock_authentication_method=mp.AWSBedrockAuthenticationMethodAccessKeys(
                    aws_access_key_id="AKIAIOSFODNN7EXAMPLE",
                    aws_secret_access_key=secret_access_key,
                    aws_session_token=session_token,
                ),
                aws_bedrock_client_kwargs=mp.AWSBedrockClientKwargs(region_name="us-east-1"),
            )
        )
        error = Exception(
            f"InvalidSignatureException: signature mismatch using secret={secret_access_key} "
            f"token={session_token}"
        )

        result = mutation_module._redact_provider_error(error, config)

        assert secret_access_key not in result
        assert session_token not in result
        assert result.count("[REDACTED]") == 2

    def test_typesafe_api_key_is_scrubbed(self) -> None:
        api_key = "ts-super-secret-1234567890"
        config = mp.GenerativeModelCustomerProviderConfig(
            root=mp.TypeSafeCustomProviderConfig(
                typesafe_authentication_method=mp.AuthenticationMethodApiKey(api_key=api_key),
            )
        )

        result = mutation_module._redact_provider_error(Exception(f"401 for key {api_key}"), config)

        assert api_key not in result
        assert "[REDACTED]" in result

    def test_header_values_are_scrubbed_without_mangling_the_rest(self) -> None:
        config = mp.GenerativeModelCustomerProviderConfig(
            root=mp.OpenAICustomProviderConfig(
                openai_authentication_method=mp.AuthenticationMethodApiKey(
                    api_key="sk-super-secret-1234567890"
                ),
                openai_client_kwargs=mp.OpenAIClientKwargs(
                    default_headers={
                        "X-Gateway-Key": "gw-secret-123",
                        "X-Version": "1",
                        "X-Mode": "E",
                    }
                ),
            )
        )
        error = Exception("HTTP 401: gateway key gw-secret-123 rejected for mode E, version 1")

        result = mutation_module._redact_provider_error(error, config)

        assert result == (
            "HTTP 401: gateway key [REDACTED] rejected for mode [REDACTED], version [REDACTED]"
        )

    def test_api_key_next_to_word_characters_is_scrubbed(self) -> None:
        api_key = "sk-proj-AbC123xyz"
        config = mp.GenerativeModelCustomerProviderConfig(
            root=mp.OpenAICustomProviderConfig(
                openai_authentication_method=mp.AuthenticationMethodApiKey(api_key=api_key),
            )
        )
        error = Exception(f"key:{api_key}-1, bad key {api_key}_x, key=x{api_key}y")

        result = mutation_module._redact_provider_error(error, config)

        assert result == "key:[REDACTED]-1, bad key [REDACTED]_x, key=x[REDACTED]y"

    def test_short_header_values_are_scrubbed_only_as_whole_words(self) -> None:
        gateway_key = "gw-0123456789abcdef0123456789abcdef"
        config = mp.GenerativeModelCustomerProviderConfig(
            root=mp.OpenAICustomProviderConfig(
                openai_authentication_method=mp.AuthenticationMethodApiKey(
                    api_key="sk-super-secret-1234567890"
                ),
                openai_client_kwargs=mp.OpenAIClientKwargs(
                    default_headers={"X-Gateway-Key": gateway_key, "X-Region": "us"}
                ),
            )
        )
        error = Exception(f"user unauthorized in region us: key={gateway_key}_v2")

        result = mutation_module._redact_provider_error(error, config)

        assert result == "user unauthorized in region [REDACTED]: key=[REDACTED]_v2"

    def test_default_credentials_have_no_secrets_to_scrub(self) -> None:
        """Default-credential auth methods carry no user-supplied secrets;
        the helper must not crash and must pass the message through unchanged.
        """
        config = mp.GenerativeModelCustomerProviderConfig(
            root=mp.AWSBedrockCustomProviderConfig(
                aws_bedrock_authentication_method=mp.AuthenticationMethodDefaultCredentials(),
                aws_bedrock_client_kwargs=mp.AWSBedrockClientKwargs(region_name="us-east-1"),
            )
        )
        error = Exception("NoCredentialsError: Unable to locate credentials")

        result = mutation_module._redact_provider_error(error, config)

        assert result == "NoCredentialsError: Unable to locate credentials"


_PATCH_SDK = """
mutation ($input: PatchGenerativeModelCustomProviderMutationInput!) {
  patchGenerativeModelCustomProvider(input: $input) { provider { id } }
}
"""

_CREATE_OPENAI_PROVIDER = """
mutation ($input: CreateGenerativeModelCustomProviderMutationInput!) {
  createGenerativeModelCustomProvider(input: $input) { provider { id } }
}
"""


async def test_decisions_stay_on_while_decision_versions_use_them(
    gql_client: AsyncGraphQLClient, db: DbSessionFactory
) -> None:
    created = await gql_client.execute(
        _CREATE_OPENAI_PROVIDER,
        variables={
            "input": {
                "name": "openai-for-decisions",
                "provider": "openai",
                "clientConfig": {
                    "openai": {"openaiAuthenticationMethod": {"apiKey": "sk-test"}},
                },
                "models": {"chat": {}, "decision": {}},
            }
        },
    )
    assert created.data and not created.errors, created.errors
    provider_id = created.data["createGenerativeModelCustomProvider"]["provider"]["id"]
    provider_rowid = int(GlobalID.from_id(provider_id).node_id)

    def patch(**fields: Any) -> dict[str, Any]:
        return {"input": {"id": provider_id, **fields}}

    azure = {
        "azureOpenaiAuthenticationMethod": {"apiKey": "az-key"},
        "azureOpenaiClientKwargs": {"azureEndpoint": "https://example.openai.azure.com"},
    }
    decisions_off = patch(models={"chat": {}})

    async with db() as session:
        decision = models.Decision(
            name=mp_identifier("triage"), description=None, metadata_={}, user_id=None
        )
        session.add(decision)
        await session.flush()
        session.add(
            models.DecisionVersion(
                decision_id=decision.id,
                description=None,
                user_id=None,
                template_format=PromptTemplateFormat.MUSTACHE,
                state=JsonState(type="json", template="{{ticket}}"),
                questions=[],
                model_provider="OPENAI",
                model_name="gpt-4o",
                custom_provider_id=provider_rowid,
                metadata_={},
            )
        )
        await session.flush()
        version_id = decision.id

    blocked = await gql_client.execute(_PATCH_SDK, variables=decisions_off)
    assert blocked.errors
    assert (
        "referenced by saved decision versions (triage), so you cannot stop it serving decision models"
    ) in blocked.errors[0].message
    switched = await gql_client.execute(
        _PATCH_SDK,
        variables=patch(clientConfig={"azureOpenai": azure}),
    )
    assert switched.data and not switched.errors, switched.errors
    async with db() as session:
        record = await session.get(models.GenerativeModelCustomProvider, provider_rowid)
        assert record is not None and record.sdk == "azure_openai"
        assert record.models.decision is not None
    blocked = await gql_client.execute(
        _PATCH_SDK,
        variables=patch(clientConfig={"azureOpenai": azure}, models={"chat": {}}),
    )
    assert blocked.errors
    assert "so you cannot stop it serving decision models" in blocked.errors[0].message
    async with db() as session:
        record = await session.get(models.GenerativeModelCustomProvider, provider_rowid)
        assert record is not None and record.sdk == "azure_openai"

    kept = await gql_client.execute(
        _PATCH_SDK,
        variables=patch(
            clientConfig={"openai": {"openaiAuthenticationMethod": {"apiKey": "sk-rotated"}}},
            models={"chat": {}, "decision": {"names": ["gpt-6-luna"]}},
        ),
    )
    assert kept.data and not kept.errors, kept.errors

    async with db() as session:
        await session.execute(sa_delete(models.Decision).where(models.Decision.id == version_id))
    allowed = await gql_client.execute(
        _PATCH_SDK,
        variables=patch(clientConfig={"azureOpenai": azure}, models={"chat": {}}),
    )
    assert allowed.data and not allowed.errors, allowed.errors
