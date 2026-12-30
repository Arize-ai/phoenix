"""Use Gemini as the judge model for a Phoenix evaluator."""

# docs:start evals
from phoenix.evals import LLM
from phoenix.evals.metrics import FaithfulnessEvaluator

llm = LLM(provider="google", model="gemini-2.5-flash")

evaluator = FaithfulnessEvaluator(llm=llm)
result = evaluator.evaluate(
    eval_input={
        "input": "What is the capital of France?",
        "output": "Paris is the capital of France.",
        "context": "Paris is the capital and largest city of France.",
    }
)
result[0].pretty_print()
# docs:end evals
