"""Run Phoenix evaluators as MLflow scorers in mlflow.genai.evaluate()."""

# docs:start dataset
eval_dataset = [
    {
        "inputs": {"question": "What is the capital of France?"},
        "outputs": "Paris is the capital of France.",
        "expectations": {"context": "Paris is the capital and most populous city of France."},
    },
    {
        "inputs": {"question": "What is the capital of France?"},
        "outputs": "Berlin is the capital of France.",
        "expectations": {"context": "Paris is the capital and most populous city of France."},
    },
]
# docs:end dataset

# docs:start evaluate
import mlflow.genai
from mlflow.genai.scorers.phoenix import get_scorer

results = mlflow.genai.evaluate(
    data=eval_dataset,
    scorers=[
        get_scorer("Hallucination", model="openai:/gpt-4o"),
        get_scorer("QA", model="openai:/gpt-4o"),
    ],
)
# docs:end evaluate
print(results.metrics)
