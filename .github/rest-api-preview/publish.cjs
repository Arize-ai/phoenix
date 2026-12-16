const { readFile } = require("node:fs/promises");

const marker = "<!-- phoenix-rest-api-preview -->";
const artifactRoute =
  "/repos/{owner}/{repo}/pulls/{pull_number}/artifacts/{identifier}";
const artifactRequest = {
  identifier: "REST API changes",
  headers: { "X-GitHub-Api-Version": "2026-03-10" },
};

/**
 * @param {{github: import("@octokit/rest").Octokit, context: import("@actions/github/lib/context").Context, changed: boolean}} options
 * @returns {Promise<void>}
 */
async function publishPreview({ github, context, changed }) {
  const { git, issues, pulls } = github.rest;
  const repo = context.repo;
  const number = context.issue.number;
  const branch = "rest-api-preview-" + number;
  const ref = "heads/" + branch;
  const { data: current } = await pulls.get({ ...repo, pull_number: number });
  if (
    current.head.sha !== context.payload.pull_request.head.sha ||
    current.base.ref !== context.payload.pull_request.base.ref ||
    current.state !== context.payload.pull_request.state
  )
    return;

  const { data: refs } = await git.listMatchingRefs({ ...repo, ref });
  const existing = refs.find((item) => item.ref === "refs/" + ref);
  const publish = changed && current.state === "open";
  if (!publish && !existing) return;

  const issue = { ...repo, issue_number: number };
  const comments = await github.paginate(issues.listComments, {
    ...issue,
    per_page: 100,
  });
  const previous = comments.find(
    (comment) =>
      comment.user?.login === "github-actions[bot]" &&
      comment.body?.startsWith(marker)
  );

  const message = "REST API preview for #" + number;
  if (existing) {
    const { data: previousCommit } = await git.getCommit({
      ...repo,
      commit_sha: existing.object.sha,
    });
    if (
      previousCommit.message !== message ||
      previousCommit.parents.length > 0
    ) {
      throw new Error("Refusing to replace an unrelated branch");
    }
  }
  if (!publish) {
    if (previous)
      await issues.deleteComment({ ...repo, comment_id: previous.id });
    await git.deleteRef({ ...repo, ref });
    try {
      await github.request("DELETE " + artifactRoute, {
        ...repo,
        pull_number: number,
        ...artifactRequest,
      });
    } catch (error) {
      if (error.status !== 404) throw error;
    }
    return;
  }

  // A parentless snapshot keeps old multi-megabyte reports out of the branch history.
  const tree = [];
  for (const path of ["rest-api.html", "rest-api.png"]) {
    const content = await readFile("report/" + path, "base64");
    const { data: blob } = await git.createBlob({
      ...repo,
      content,
      encoding: "base64",
    });
    tree.push({ path, sha: blob.sha, type: "blob", mode: "100644" });
  }
  const { data: snapshot } = await git.createTree({ ...repo, tree });
  const { data: commit } = await git.createCommit({
    ...repo,
    tree: snapshot.sha,
    parents: [],
    message,
  });
  if (existing) {
    await git.updateRef({ ...repo, ref, sha: commit.sha, force: true });
  } else {
    await git.createRef({ ...repo, ref: "refs/" + ref, sha: commit.sha });
  }

  const url = "https://arize-ai.github.io/phoenix/previews/?pr=" + number;
  const image =
    "https://raw.githubusercontent.com/Arize-ai/phoenix/" +
    commit.sha +
    "/rest-api.png";
  const body = [
    marker,
    "**[View interactive REST API changes](" + url + ")**",
    "[![REST API changes](" + image + ")](" + url + ")",
  ].join("\n\n");
  if (previous) {
    await issues.updateComment({ ...repo, comment_id: previous.id, body });
  } else {
    await issues.createComment({ ...issue, body });
  }
  await github.request("PUT " + artifactRoute, {
    ...repo,
    pull_number: number,
    ...artifactRequest,
    type: "embedded_html",
    body: await readFile("report/rest-api.html", "utf8"),
    commit_oid: current.head.sha,
  });
}

module.exports = { publishPreview };
