from typing import Any, Union

__all__: list[str] = []


class OpenAIClientWrapper:
    def __init__(self, client: Any, model: str):
        self.client = client
        self.model = model

    def __getattr__(self, name: str) -> Any:
        return getattr(self.client, name)


def create_openai_client(model: str, is_async: bool, **kwargs: Any) -> Any:
    try:
        from openai import AsyncOpenAI, OpenAI

        kwargs.setdefault("max_retries", 0)
        if is_async:
            client: Union[AsyncOpenAI, OpenAI] = AsyncOpenAI(**kwargs)
        else:
            client = OpenAI(**kwargs)

        return OpenAIClientWrapper(client, model)
    except ImportError:
        raise ImportError("OpenAI package not installed. Run: pip install openai")


def create_azure_openai_client(model: str, is_async: bool, **kwargs: Any) -> Any:
    try:
        from openai import AsyncAzureOpenAI, AzureOpenAI

        kwargs.setdefault("max_retries", 0)
        if is_async:
            client: Union[AsyncAzureOpenAI, AzureOpenAI] = AsyncAzureOpenAI(**kwargs)
        else:
            client = AzureOpenAI(**kwargs)
        return OpenAIClientWrapper(client, model)
    except ImportError:
        raise ImportError("OpenAI package not installed. Run: pip install openai")
