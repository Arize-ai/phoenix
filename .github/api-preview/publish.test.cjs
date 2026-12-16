const assert = require("node:assert/strict");
const { test } = require("node:test");
const { publishPreview } = require("./publish.cjs");
const { mkdtemp, mkdir, writeFile, rm } = require("node:fs/promises");
const { tmpdir } = require("node:os");
const { join } = require("node:path");

async function createReport(testContext, manifest) {
  const original = process.cwd();
  const directory = await mkdtemp(join(tmpdir(), "preview-"));
  process.chdir(directory);
  testContext.after(async () => {
    process.chdir(original);
    await rm(directory, { recursive: true, force: true });
  });
  await mkdir("report");
  await writeFile("report/manifest.json", JSON.stringify(manifest));
  for (const { id } of manifest) {
    await writeFile("report/" + id + ".html", "<html>" + id + "</html>");
    await writeFile("report/" + id + ".png", "image");
  }
}

function createGitHub({ current, comments }) {
  const refs = new Map();
  const commits = new Map();
  const github = {
    paginate: async () => comments,
    rest: {
      pulls: { get: async () => ({ data: current }) },
      issues: {
        createComment: async ({ body }) =>
          comments.push({
            id: comments.length + 10,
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
        listMatchingRefs: async ({ ref }) => ({
          data: Array.from(refs)
            .filter(([name]) => name === "refs/" + ref)
            .map(([name, sha]) => ({ ref: name, object: { sha } })),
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
  return { github, refs, commits };
}

function createContext(current) {
  return {
    issue: { number: 42 },
    repo: { owner: "Arize-ai", repo: "phoenix" },
    payload: { pull_request: current },
  };
}

test("one linked preview follows the PR and disappears on revert or close", async (testContext) => {
  await createReport(testContext, [
    { id: "python-client", title: "Phoenix Python Client API" },
    { id: "rest-api", title: "Phoenix REST API" },
  ]);
  const current = {
    state: "open",
    base: { ref: "feature" },
    head: { sha: "first" },
  };
  const context = createContext(current);
  const comments = [
    {
      id: 1,
      user: { login: "reviewer" },
      body: "<!-- phoenix-api-preview -->",
    },
  ];
  const { github, refs, commits } = createGitHub({ current, comments });

  await publishPreview({ github, context, changed: true });
  assert.match(comments[1].body, /previews\/\?pr=42\)/);
  assert.match(comments[1].body, /#### Phoenix Python Client API/);
  assert.match(comments[1].body, /first\/python-client\.png\)\]\(.*\?pr=42#python-client\)/);
  assert.match(comments[1].body, /first\/rest-api\.png/);
  assert.deepEqual(
    commits
      .get("first")
      .tree.map(({ path }) => path)
      .sort(),
    [
      "manifest.json",
      "python-client.html",
      "python-client.png",
      "rest-api.html",
      "rest-api.png",
    ]
  );
  const stale = {
    ...context,
    payload: { pull_request: structuredClone(current) },
  };
  current.base.ref = "release";
  await publishPreview({ github, context: stale, changed: false });
  assert.equal(refs.get("refs/heads/api-preview-42"), "first");
  current.base.ref = "feature";
  current.head.sha = "second";
  await publishPreview({ github, context: stale, changed: false });
  assert.equal(refs.get("refs/heads/api-preview-42"), "first");
  assert.equal(comments.length, 2);
  await publishPreview({ github, context, changed: true });
  assert.equal(comments.length, 2);
  assert.match(comments[1].body, /second\/python-client\.png/);
  assert.equal(refs.get("refs/heads/api-preview-42"), "second");
  await publishPreview({ github, context, changed: false });
  assert.equal(refs.size, 0);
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
  await publishPreview({ github, context, changed: false });
  assert.equal(refs.size, 0);
  assert.equal(comments[0].user.login, "reviewer");
  assert.equal(comments.length, 1);
});

test("publishing removes the earlier REST API preview", async (testContext) => {
  await createReport(testContext, [
    { id: "rest-api", title: "Phoenix REST API" },
  ]);
  const current = {
    state: "open",
    base: { ref: "main" },
    head: { sha: "head" },
  };
  const comments = [
    {
      id: 1,
      user: { login: "github-actions[bot]" },
      body: "<!-- phoenix-rest-api-preview -->\n\nold",
    },
  ];
  const { github, refs, commits } = createGitHub({ current, comments });
  refs.set("refs/heads/rest-api-preview-42", "legacy");
  commits.set("legacy", { message: "REST API preview for #42", parents: [] });

  await publishPreview({ github, context: createContext(current), changed: true });
  assert.deepEqual(Array.from(refs.keys()), ["refs/heads/api-preview-42"]);
  assert.equal(comments.length, 1);
  assert.match(comments[0].body, /^<!-- phoenix-api-preview -->/);
});

test("an invalid report publishes nothing", async (testContext) => {
  await createReport(testContext, [{ id: "../escape", title: "Escape" }]);
  const current = {
    state: "open",
    base: { ref: "main" },
    head: { sha: "head" },
  };
  const comments = [];
  const { github, refs } = createGitHub({ current, comments });
  await assert.rejects(
    publishPreview({ github, context: createContext(current), changed: true }),
    /invalid projection/
  );
  assert.equal(refs.size, 0);
  assert.equal(comments.length, 0);
});
