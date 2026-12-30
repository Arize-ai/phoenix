const { readFile } = require("node:fs/promises");

const marker = "<!-- phoenix-api-preview -->";
const legacyMarker = "<!-- phoenix-rest-api-preview -->";
const projectionIdPattern = /^[a-z0-9][a-z0-9-]*$/;

/**
 * @returns {Promise<Array<{id: string, title: string}>>}
 */
async function readManifest() {
  const manifest = JSON.parse(await readFile("report/manifest.json", "utf8"));
  if (!Array.isArray(manifest) || manifest.length === 0) {
    throw new Error("The report lists no projections");
  }
  for (const projection of manifest) {
    if (
      !projectionIdPattern.test(projection?.id) ||
      typeof projection.title !== "string"
    ) {
      throw new Error("The report lists an invalid projection");
    }
  }
  return manifest.map(({ id, title }) => ({
    id,
    title: title.replace(/[[\]\r\n]/g, " "),
  }));
}

/**
 * @param {{github: import("@octokit/rest").Octokit, context: import("@actions/github/lib/context").Context, branch: string, message: string}} options
 * @returns {Promise<{ref: string} | undefined>}
 */
async function findPreviewRef({ github, context, branch, message }) {
  const ref = "heads/" + branch;
  const { data: refs } = await github.rest.git.listMatchingRefs({
    ...context.repo,
    ref,
  });
  const existing = refs.find((item) => item.ref === "refs/" + ref);
  if (!existing) return undefined;
  const { data: commit } = await github.rest.git.getCommit({
    ...context.repo,
    commit_sha: existing.object.sha,
  });
  if (commit.message !== message || commit.parents.length > 0) {
    throw new Error("Refusing to replace an unrelated branch");
  }
  return { ref };
}

/**
 * @param {{github: import("@octokit/rest").Octokit, context: import("@actions/github/lib/context").Context, changed: boolean}} options
 * @returns {Promise<void>}
 */
async function publishPreview({ github, context, changed }) {
  const { git, issues, pulls } = github.rest;
  const repo = context.repo;
  const number = context.issue.number;
  const { data: current } = await pulls.get({ ...repo, pull_number: number });
  if (
    current.head.sha !== context.payload.pull_request.head.sha ||
    current.base.ref !== context.payload.pull_request.base.ref ||
    current.state !== context.payload.pull_request.state
  )
    return;

  const branch = "api-preview-" + number;
  const message = "API preview for #" + number;
  const existing = await findPreviewRef({ github, context, branch, message });
  // Before the preview covered every public API, it published REST API changes alone.
  const legacy = await findPreviewRef({
    github,
    context,
    branch: "rest-api-preview-" + number,
    message: "REST API preview for #" + number,
  });
  const publish = changed && current.state === "open";
  if (!publish && !existing && !legacy) return;

  const issue = { ...repo, issue_number: number };
  const comments = await github.paginate(issues.listComments, {
    ...issue,
    per_page: 100,
  });
  const findBotComment = (prefix) =>
    comments.find(
      (comment) =>
        comment.user?.login === "github-actions[bot]" &&
        comment.body?.startsWith(prefix)
    );
  const previous = findBotComment(marker);
  const legacyComment = findBotComment(legacyMarker);
  if (legacyComment)
    await issues.deleteComment({ ...repo, comment_id: legacyComment.id });
  if (legacy) await git.deleteRef({ ...repo, ref: legacy.ref });

  if (!publish) {
    if (previous)
      await issues.deleteComment({ ...repo, comment_id: previous.id });
    if (existing) await git.deleteRef({ ...repo, ref: existing.ref });
    return;
  }

  const manifest = await readManifest();
  // A parentless snapshot keeps old multi-megabyte reports out of the branch history.
  const paths = ["manifest.json"];
  for (const { id } of manifest) paths.push(id + ".html", id + ".png");
  const tree = [];
  for (const path of paths) {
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
  const ref = "heads/" + branch;
  if (existing) {
    await git.updateRef({ ...repo, ref, sha: commit.sha, force: true });
  } else {
    await git.createRef({ ...repo, ref: "refs/" + ref, sha: commit.sha });
  }

  const url = "https://arize-ai.github.io/phoenix/previews/?pr=" + number;
  const sections = manifest.map(({ id, title }) => {
    const image =
      "https://raw.githubusercontent.com/Arize-ai/phoenix/" +
      commit.sha +
      "/" +
      id +
      ".png";
    return (
      "#### " +
      title +
      "\n\n[![" +
      title +
      " changes](" +
      image +
      ")](" +
      url +
      "#" +
      id +
      ")"
    );
  });
  const body = [
    marker,
    "**[View the interactive public API changes](" + url + ")**",
    ...sections,
  ].join("\n\n");
  if (previous) {
    await issues.updateComment({ ...repo, comment_id: previous.id, body });
  } else {
    await issues.createComment({ ...issue, body });
  }
}

module.exports = { publishPreview };
