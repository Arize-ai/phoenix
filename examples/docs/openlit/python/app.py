"""Trace a LangGraph agent instrumented by OpenLIT."""

# docs:start run
from typing import Literal

from instrumentation import tracer_provider
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from typing_extensions import NotRequired, TypedDict

llm = ChatOpenAI(model="gpt-5.4-mini")


class EmailState(TypedDict):
    subject: str
    bullet_points: str
    desired_tone: str  # for example, "formal" or "friendly"
    outline: NotRequired[str]
    draft_email: NotRequired[str]
    final_email: NotRequired[str]


def generate_outline(state: EmailState) -> dict[str, str]:
    """Generate an outline from the bullet points."""
    prompt = (
        "Create a concise outline for an email.\n"
        f"Subject: {state['subject']}\n"
        f"Bullet points:\n{state['bullet_points']}\n"
        "Return the outline as numbered points."
    )
    return {"outline": llm.invoke(prompt).text}


def write_email(state: EmailState) -> dict[str, str]:
    """Write the email from the outline in the requested tone."""
    prompt = (
        f"Write a complete email using this outline:\n{state.get('outline', '')}\n\n"
        f"Tone: {state['desired_tone']}\n"
        "Start with a greeting, use professional formatting, and keep it concise."
    )
    return {"draft_email": llm.invoke(prompt).text}


def tone_gate(state: EmailState) -> Literal["Pass", "Fail"]:
    """Check whether the draft matches the requested tone."""
    prompt = (
        f"Check whether the following email matches the desired tone {state['desired_tone']}:\n\n"
        f"{state.get('draft_email', '')}\n\n"
        "If it does, return 'Pass'. Otherwise, return 'Fail'. Return only that word."
    )
    return "Pass" if "Pass" in llm.invoke(prompt).text else "Fail"


def reform_tone(state: EmailState) -> dict[str, str]:
    """Rewrite the email to match the requested tone."""
    prompt = (
        f"Reform the following email to match a {state['desired_tone']} tone:\n\n"
        f"{state.get('draft_email', '')}\n\n"
        "Keep the content unchanged, but adjust phrasing, tone, and sign-off."
    )
    return {"final_email": llm.invoke(prompt).text}


graph = StateGraph(EmailState)
graph.add_node("outline_generator", generate_outline)
graph.add_node("email_writer", write_email)
graph.add_node("tone_reformer", reform_tone)
graph.add_edge(START, "outline_generator")
graph.add_edge("outline_generator", "email_writer")
graph.add_conditional_edges("email_writer", tone_gate, {"Pass": END, "Fail": "tone_reformer"})
graph.add_edge("tone_reformer", END)
email_chain = graph.compile()

result = email_chain.invoke(
    {
        "subject": "Quarterly Sales Recap & Next Steps",
        "bullet_points": (
            "- Q1 revenue up 18%\n- Need feedback on new pricing tiers\n"
            "- Reminder: submit pipeline forecasts by Friday"
        ),
        "desired_tone": "friendly",
    }
)
print(result.get("final_email", result.get("draft_email")))
tracer_provider.force_flush()
# docs:end run
