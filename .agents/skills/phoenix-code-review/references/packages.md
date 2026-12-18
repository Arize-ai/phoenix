# Reviewing package changes

The published packages are the Python packages in `packages/` (`phoenix-client`, `phoenix-evals`, `phoenix-otel`) and the TypeScript packages in `js/packages/`. Their users upgrade on their own schedule, so a change here is held to more than `AGENTS.md` § Code Standards:

- **Compatibility.** The public API stays backwards compatible, or the break is deliberate and marked as breaking in the commit type (`feat!:`).
- **Release notes.** A changed TypeScript package has a changeset in `js/.changeset/` with the right bump for what changed: a patch for a fix, a minor for a new export or option, a major for a break.
- **Generated clients.** Clients generated from the server API are regenerated with `make openapi` when the server API changed, never edited by hand.
- **Errors.** A client surfaces the server's error detail to the caller, and validates its options before it sends a request.
- **Docs.** New public functions have docstrings or TSDoc, and the package's docs are updated. For the docs that ship inside the npm packages, see the `phoenix-typescript-package-docs` skill.
