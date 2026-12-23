"""Trace a Graphite assistant."""

# docs:start connect
import os

from grafi.runtime import ExecutionServices, GrafiRuntime
from opentelemetry import trace
from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "graphite-app"),
    auto_instrument=True,
)
runtime = GrafiRuntime(ExecutionServices(tracer=trace.get_tracer("grafi")))
# docs:end connect

# docs:start run
import asyncio
import uuid

from grafi.assistants.assistant import Assistant
from grafi.common.events.topic_events.publish_to_topic_event import PublishToTopicEvent
from grafi.common.models.async_result import async_func_wrapper
from grafi.common.models.invoke_context import InvokeContext
from grafi.common.models.message import Message
from grafi.nodes.node import Node
from grafi.tools.llms.impl.openai_tool import OpenAITool
from grafi.topics.expressions.subscription_builder import SubscriptionBuilder
from grafi.topics.topic_impl.input_topic import InputTopic
from grafi.topics.topic_impl.output_topic import OutputTopic
from grafi.workflows.impl.event_driven_workflow import EventDrivenWorkflow

input_topic = InputTopic(name="agent_input_topic")
output_topic = OutputTopic(name="agent_output_topic")

llm_node = (
    Node.builder()
    .name("OpenAINode")
    .subscribe(SubscriptionBuilder().subscribed_to(input_topic).build())
    .tool(
        OpenAITool.builder()
        .name("OpenAITool")
        .api_key(os.environ["OPENAI_API_KEY"])
        .model("gpt-5.6-terra")
        .build()
    )
    .publish_to(output_topic)
    .build()
)

assistant = Assistant(
    name="MyAssistant",
    workflow=EventDrivenWorkflow.builder().name("my_workflow").node(llm_node).build(),
)


async def main() -> None:
    invoke_context = InvokeContext(
        conversation_id="conversation_id",
        invoke_id=uuid.uuid4().hex,
        assistant_request_id=uuid.uuid4().hex,
    )
    input_data = PublishToTopicEvent(
        invoke_context=invoke_context,
        data=[Message(role="user", content="Hello!")],
    )
    output = await async_func_wrapper(runtime.invoke(assistant, input_data))
    print(output[0].data[0].content)


asyncio.run(main())
# docs:end run

tracer_provider.force_flush()
