import asyncio
import os
from datetime import timedelta

from temporalio import activity, workflow
from temporalio.client import Client
from temporalio.contrib.opentelemetry import OpenTelemetryPlugin
from temporalio.worker import Worker

with workflow.unsafe.imports_passed_through():
    from instrumentation import tracer_provider
    from openai import AsyncOpenAI


@activity.defn
async def draft_reply(ticket: str) -> str:
    response = await AsyncOpenAI(max_retries=0).chat.completions.create(
        model="gpt-5.4-mini",
        messages=[
            {"role": "system", "content": "Draft a concise support reply."},
            {"role": "user", "content": ticket},
        ],
    )
    return response.choices[0].message.content or ""


@workflow.defn
class SupportReplyWorkflow:
    @workflow.run
    async def run(self, ticket: str) -> str:
        return await workflow.execute_activity(
            draft_reply,
            ticket,
            start_to_close_timeout=timedelta(seconds=60),
        )


async def main() -> None:
    client = await Client.connect(
        os.environ.get("TEMPORAL_ADDRESS", "localhost:7233"),
        plugins=[OpenTelemetryPlugin(add_temporal_spans=True)],
    )
    async with Worker(
        client,
        task_queue="support-replies",
        workflows=[SupportReplyWorkflow],
        activities=[draft_reply],
    ):
        reply = await client.execute_workflow(
            SupportReplyWorkflow.run,
            "My order arrived damaged. Can I get a replacement?",
            id="support-reply-1",
            task_queue="support-replies",
        )
    print(reply)
    tracer_provider.force_flush()


if __name__ == "__main__":
    asyncio.run(main())
