"""Trace a Pydantic AI agent that has instructions and a tool."""

from instrumentation import tracer_provider

# docs:start tools
from pydantic import BaseModel, Field
from pydantic_ai import Agent, RunContext
from pydantic_ai.capabilities import Instrumentation
from pydantic_ai.models.instrumented import InstrumentationSettings


class WeatherInfo(BaseModel):
    location: str
    temperature: float = Field(description="Temperature in Celsius")
    condition: str
    humidity: int = Field(description="Humidity percentage")


# Create an agent with instructions and a tool
weather_agent = Agent(
    "openai:gpt-4o",
    output_type=WeatherInfo,
    instructions="You are a helpful weather assistant. Always provide accurate weather information.",
    capabilities=[Instrumentation(InstrumentationSettings(version=2))],
)


@weather_agent.tool
async def get_weather_data(ctx: RunContext[object], location: str) -> str:
    """Get current weather data for a location."""
    # Mock weather data - replace with a call to a real weather service
    mock_data = {"temperature": 22.5, "condition": "partly cloudy", "humidity": 65}
    return f"Weather in {location}: {mock_data}"


# Run the agent with tool usage
result = weather_agent.run_sync("What's the weather like in Paris?")
print(result)
# docs:end tools

tracer_provider.force_flush()
