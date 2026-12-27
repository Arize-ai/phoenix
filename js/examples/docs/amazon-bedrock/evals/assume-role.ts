// docs:start assume-role
import { createAmazonBedrock } from "@ai-sdk/amazon-bedrock";
import { createFaithfulnessEvaluator } from "@arizeai/phoenix-evals";
import { fromTemporaryCredentials } from "@aws-sdk/credential-providers";

const bedrock = createAmazonBedrock({
  credentialProvider: fromTemporaryCredentials({
    params: {
      RoleArn: process.env.AWS_ROLE_ARN,
      RoleSessionName: "PhoenixEvalsSession",
    },
  }),
});

const evaluator = createFaithfulnessEvaluator({
  model: bedrock("us.anthropic.claude-sonnet-4-6"),
});
// docs:end assume-role

const result = await evaluator.evaluate({
  input: "Why is the ocean salty?",
  output: "Rivers carry dissolved minerals from rocks into the sea.",
  context: "Rain weathers rocks; rivers carry the dissolved salts to the ocean.",
});
console.log(result.label, result.explanation);
