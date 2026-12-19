"""Trace a LlamaIndex workflow."""

import os

from openinference.instrumentation.llama_index import LlamaIndexInstrumentor
from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "llamaindex-app"),
)
LlamaIndexInstrumentor().instrument(tracer_provider=tracer_provider)

# docs:start workflow
import asyncio

from llama_index.core.workflow import StartEvent, StopEvent, Workflow, step
from llama_index.llms.openai import OpenAI


class JokeWorkflow(Workflow):
    @step
    async def write_joke(self, event: StartEvent) -> StopEvent:
        joke = OpenAI(model="gpt-4o-mini").complete(
            f"Write a one-sentence joke about {event.topic}."
        )
        return StopEvent(result=joke.text)


async def main() -> None:
    result = await JokeWorkflow().run(topic="observability")
    print(result)


asyncio.run(main())
# docs:end workflow

tracer_provider.force_flush()
