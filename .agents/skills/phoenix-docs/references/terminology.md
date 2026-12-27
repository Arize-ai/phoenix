# Terminology

Use these terms in user-facing text: docs, UI copy, issues, PR titles and bodies, release notes, and social posts. Code identifiers keep their names.

## Evaluators

| Term | Meaning | Do not write |
| --- | --- | --- |
| Server evaluator | An evaluator that Phoenix manages and runs: LLM, code, built-in, or decision. | server eval, server-side evaluator, UI evaluator |
| Project evaluator | A server evaluator attached to a project. It scores new spans, traces, or sessions as they arrive. | online eval, online evaluator, live evaluator |
| Dataset evaluator | A server evaluator attached to a dataset. It scores runs when the dataset is used in an experiment. | dataset eval, experiment evaluator |
| SDK evaluator | An evaluator written with the Python or TypeScript evals SDK and run in your own code. | client-side eval, local evaluator |

- Online evaluation is what project evaluators do. Name the project evaluator, not the activity: "add a project evaluator", not "set up online evals".
- A quickstart nav label names the task, like its siblings ("Set up tracing", "Evaluate live traces"). The page title and body name the project evaluator.
- These terms match the REST API (`/v1/project_evaluators`, `/v1/dataset_evaluators`, `/v1/evaluators`). Keep text and API names aligned.
- A project evaluator's evaluation target is a span, a trace, or a session.
- Server and SDK describe where an evaluator is managed and runs. LLM, code, built-in, and decision describe how it judges. Combine them: "a code project evaluator", "an LLM SDK evaluator".
