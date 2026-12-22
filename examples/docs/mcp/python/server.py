import json
import os

import openai
from fastmcp import FastMCP
from phoenix.otel import register
from pydantic import BaseModel

# Connect the server to Phoenix too. register exports each span as it ends,
# so no spans are lost when the client stops the server. The stdio transport
# carries MCP messages on stdout, so turn off the banner that register prints.
tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "mcp-app"),
    auto_instrument=True,
    verbose=False,
)

# Get a tracer to add more instrumentation.
tracer = tracer_provider.get_tracer("financial-analysis-server")

client = openai.OpenAI()
MODEL = "gpt-5.6-luna"

mcp = FastMCP("Financial Analysis Server")


class StockAnalysisRequest(BaseModel):
    ticker: str
    time_period: str = "short-term"  # short-term, medium-term, long-term


@mcp.tool()
@tracer.tool(name="MCP.analyze_stock")  # adds a TOOL span for this function
def analyze_stock(request: StockAnalysisRequest) -> dict:
    """Analyzes a stock based on its ticker symbol and provides investment recommendations."""
    prompt = f"""
    Provide a detailed financial analysis for the stock ticker: {request.ticker}
    Time horizon: {request.time_period}

    Please include:
    1. Company overview
    2. Recent financial performance
    3. Key metrics (P/E ratio, market cap, etc.)
    4. Risk assessment
    5. Investment recommendation

    Format your response as a JSON object with the following structure:
    {{
        "ticker": "{request.ticker}",
        "company_name": "Full company name",
        "overview": "Brief company description",
        "financial_performance": "Analysis of recent performance",
        "key_metrics": {{
            "market_cap": "Value in billions",
            "pe_ratio": "Current P/E ratio",
            "dividend_yield": "Current yield percentage",
            "52_week_high": "Value",
            "52_week_low": "Value"
        }},
        "risk_assessment": "Analysis of risks",
        "recommendation": "Buy/Hold/Sell recommendation with explanation",
        "time_horizon": "{request.time_period}"
    }}
    """

    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
    )
    return json.loads(response.choices[0].message.content or "{}")


# ... define any additional MCP tools you wish

if __name__ == "__main__":
    mcp.run()
