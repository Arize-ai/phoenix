from instrumentation import tracer_provider
from pydantic import BaseModel
from pydantic_ai import Agent
from pydantic_ai.capabilities import Instrumentation
from pydantic_ai.models.instrumented import InstrumentationSettings


# Define your Pydantic model
class LocationModel(BaseModel):
    city: str
    country: str


# Create and configure the agent
agent = Agent(
    "openai:gpt-4o",
    output_type=LocationModel,
    capabilities=[Instrumentation(InstrumentationSettings(version=2))],
)

# Run the agent
result = agent.run_sync("The windy city in the US of A.")
print(result)

tracer_provider.force_flush()
