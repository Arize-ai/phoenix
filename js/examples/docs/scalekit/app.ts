import { provider, scalekit } from "./instrumentation.js";
import { createTracedToolExecutor } from "./traced-tools.js";

const executeTool = createTracedToolExecutor(scalekit.actions);

try {
  const result = await executeTool({
    toolName: "github_issue_get",
    connector: "github-connect",
    identifier: "test-user",
    toolInput: { owner: "octocat", repo: "Hello-World", issue_number: 1 },
  });
  console.log(result.data);
} finally {
  await provider.shutdown();
}
