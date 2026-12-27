import asyncio

# Import instrumentation before Semantic Kernel, so tracing is set up first.
from instrumentation import tracer_provider
from semantic_kernel import Kernel
from semantic_kernel.connectors.ai.open_ai import OpenAIChatCompletion
from semantic_kernel.contents import ChatHistory


async def main() -> None:
    # OpenAIChatCompletion reads OPENAI_API_KEY from the environment.
    kernel = Kernel()
    chat = OpenAIChatCompletion(ai_model_id="gpt-5.5")
    kernel.add_service(chat)

    history = ChatHistory()
    history.add_user_message("Why is the ocean salty? Answer in two sentences.")
    response = await chat.get_chat_message_content(
        chat_history=history,
        settings=chat.get_prompt_execution_settings_class()(),
    )
    print(str(response))


asyncio.run(main())
tracer_provider.force_flush()
