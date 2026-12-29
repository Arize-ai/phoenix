import type { APIRequestContext } from "@playwright/test";
import { expect } from "@playwright/test";

/** Creates a decision evaluator that asks one yes/no question, and returns its id. */
export async function createDecisionEvaluator({
  request,
  name,
}: {
  request: APIRequestContext;
  name: string;
}): Promise<string> {
  const decisionResponse = await request.post("/graphql", {
    data: {
      operationName: "CreateDecisionForTest",
      query: `
        mutation CreateDecisionForTest($input: CreateDecisionInput!) {
          createDecision(input: $input) {
            version {
              id
            }
          }
        }
      `,
      variables: {
        input: {
          name,
          version: {
            templateFormat: "MUSTACHE",
            state: { json: "{{input}}" },
            questions: [
              {
                predicate: {
                  name: "is_helpful",
                  instructions: "Is the response helpful?",
                },
              },
            ],
            modelProvider: "OPENAI",
            modelName: "gpt-4o-mini",
          },
        },
      },
    },
  });
  expect(decisionResponse.ok()).toBeTruthy();
  const decisionBody = await decisionResponse.json();
  expect(decisionBody.errors).toBeUndefined();
  const evaluatorResponse = await request.post("/v1/evaluators", {
    data: {
      type: "decision",
      name,
      decision: {
        selector: {
          type: "version",
          decision_version_id: decisionBody.data.createDecision.version.id,
        },
      },
    },
  });
  expect(evaluatorResponse.ok()).toBeTruthy();
  return (await evaluatorResponse.json()).data.id;
}
