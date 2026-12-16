const assert = require("node:assert/strict");
const { test } = require("node:test");
const { publishPreview } = require("./publish.cjs");
const { mkdtemp, mkdir, writeFile, rm } = require("node:fs/promises");
const { tmpdir } = require("node:os");
const { join } = require("node:path");

test("one linked preview follows the PR and disappears on revert or close", async (testContext) => {
  const original = process.cwd();
  const directory = await mkdtemp(join(tmpdir(), "preview-"));
  process.chdir(directory);
  testContext.after(async () => {
    process.chdir(original);
    await rm(directory, { recursive: true, force: true });
  });
  await mkdir("report");
  await writeFile("report/rest-api.html", "<html>API</html>");
  await writeFile("report/rest-api.png", "image");

  const current = {
    state: "open",
    base: { ref: "feature" },
    head: { sha: "first" },
  };
  const context = {
    issue: { number: 42 },
    repo: { owner: "Arize-ai", repo: "phoenix" },
    payload: { pull_request: current },
  };
  const comments = [
    {
      id: 1,
      user: { login: "reviewer" },
      body: "<!-- phoenix-rest-api-preview -->",
    },
  ];
  const refs = new Map();
  const commits = new Map();
  const artifacts = new Map();
  const github = {
    request: async (route, { identifier, ...artifact }) => {
      if (route.startsWith("PUT ")) {
        artifacts.set(identifier, artifact);
      } else if (!artifacts.delete(identifier)) {
        throw Object.assign(new Error("Not Found"), { status: 404 });
      }
    },
    paginate: async () => comments,
    rest: {
      pulls: { get: async () => ({ data: current }) },
      issues: {
        createComment: async ({ body }) =>
          comments.push({
            id: 2,
            user: { login: "github-actions[bot]" },
            body,
          }),
        updateComment: async ({ comment_id, body }) => {
          comments.find((comment) => comment.id === comment_id).body = body;
        },
        deleteComment: async ({ comment_id }) =>
          comments.splice(
            comments.findIndex((comment) => comment.id === comment_id),
            1
          ),
      },
      git: {
        listMatchingRefs: async () => ({
          data: Array.from(refs, ([ref, sha]) => ({ ref, object: { sha } })),
        }),
        createBlob: async ({ content }) => ({ data: { sha: content } }),
        createTree: async ({ tree }) => ({ data: { sha: tree } }),
        createCommit: async (commit) => {
          commits.set(current.head.sha, commit);
          return { data: { sha: current.head.sha } };
        },
        getCommit: async ({ commit_sha }) => ({
          data: commits.get(commit_sha),
        }),
        createRef: async ({ ref, sha }) => refs.set(ref, sha),
        updateRef: async ({ ref, sha }) => refs.set("refs/" + ref, sha),
        deleteRef: async ({ ref }) => refs.delete("refs/" + ref),
      },
    },
  };
  await publishPreview({ github, context, changed: true });
  assert.match(comments[1].body, /previews\/\?pr=42\)/);
  assert.deepEqual(
    {
      type: artifacts.get("REST API changes").type,
      body: artifacts.get("REST API changes").body,
      commit_oid: artifacts.get("REST API changes").commit_oid,
    },
    { type: "embedded_html", body: "<html>API</html>", commit_oid: "first" }
  );
  const stale = {
    ...context,
    payload: { pull_request: structuredClone(current) },
  };
  current.base.ref = "release";
  await publishPreview({ github, context: stale, changed: false });
  assert.equal(refs.get("refs/heads/rest-api-preview-42"), "first");
  current.base.ref = "feature";
  current.head.sha = "second";
  await publishPreview({ github, context: stale, changed: false });
  assert.equal(refs.get("refs/heads/rest-api-preview-42"), "first");
  assert.equal(comments.length, 2);
  await publishPreview({ github, context, changed: true });
  assert.equal(comments.length, 2);
  assert.match(comments[1].body, /previews\/\?pr=42\)/);
  assert.match(comments[1].body, /second\/rest-api.png/);
  assert.equal(refs.get("refs/heads/rest-api-preview-42"), "second");
  assert.equal(artifacts.get("REST API changes").commit_oid, "second");
  await publishPreview({ github, context, changed: false });
  assert.equal(refs.size, 0);
  assert.equal(artifacts.size, 0);
  assert.equal(comments.length, 1);
  await publishPreview({ github, context, changed: true });
  const snapshot = commits.get("second");
  commits.set("second", { message: "unrelated", parents: [] });
  await assert.rejects(
    publishPreview({ github, context, changed: false }),
    /unrelated branch/
  );
  assert.equal(refs.size, 1);
  assert.equal(comments.length, 2);
  commits.set("second", snapshot);
  current.state = "closed";
  artifacts.clear();
  await publishPreview({ github, context, changed: false });
  assert.equal(refs.size, 0);
  assert.equal(comments[0].user.login, "reviewer");
  assert.equal(comments.length, 1);
});
