# Agent Skills

An agent skill for creating and running sandboxes on the Daytona platform.

Agent skills are packages of instructions and reference files that a coding agent loads when a task needs them. They let an agent carry out a task correctly without a person explaining each step in the prompt.

Daytona publishes one agent skill for creating and running sandboxes, with references and practical patterns for Daytona v2 and Daytona v0. Its entrypoint selects the version that a task uses, and each version has its own guide and reference files.

Use the agent skill to give a coding agent the patterns for sandboxes without pasting the docs into its prompt. Install it once for each agent that works with sandboxes. An agent that cannot install skills can read the hosted entrypoint at [daytona.com/SKILL.md](https://www.daytona.com/SKILL.md) instead.

## Installation

Installation places a skill where an agent looks for skills, so the agent can load it in every session.

### Skills

The skills installer is a command-line tool that adds a skill from a repository to the agents on a computer.

```bash
npx skills add https://github.com/daytona/skills --skill daytona
```

### Claude Code (Plugin)

A Claude Code plugin is a package that Claude Code installs from a marketplace, and it can carry skills.

```bash
claude plugin marketplace add daytona/skills
claude plugin install daytona@daytona --scope user
```

Scope options: `user` (all projects), `project` (shared via git), `local` (gitignored).

### Manual

A manual installation copies the skill into the skills directory of an agent by hand, for an agent that no installer supports.

```bash
git clone https://github.com/daytona/skills.git
```

Copy the `daytona` subdirectory into your agent's `skills` directory:

| **Agent**    | **Skill directory**              |
| ------------ | -------------------------------- |
| Claude Code  | **`~/.claude/skills/`**          |
| Cursor       | **`~/.cursor/skills/`**          |
| OpenCode     | **`~/.config/opencode/skills/`** |
| OpenAI Codex | **`~/.codex/skills/`**           |
| Windsurf     | **`~/.windsurf/skills/`**        |

## Usage

Usage of a skill is the moment an agent reads it into its context. An agent matches each request against the description of a skill, and loads the skill when the request fits.

The agent skill loads when a request involves sandboxes or the platform around them. Its hosted entrypoint links to the markdown version of each docs page instead of the reference files.

Ask for sandbox work in plain words, and the agent loads the skill on its own. To load it for a request that does not mention sandboxes, name the skill in the prompt.

## Structure

The structure of a skill is the layout of its files: an entrypoint that an agent reads first, and reference files that it opens only when a task needs them. A small entrypoint keeps the context of an agent free for the task.

The structure of the agent skill is one entrypoint and one folder of references for each version. Each version folder holds a guide and the reference for each interface of that version.

Read the guide of a version first, and open its references only for the details of one call. Keep the folders in place when you copy the skill, because the entrypoint links to the references by their relative paths.

```text
skills/daytona/
├── references/
│   ├── daytona-v0/
│   │   ├── api/             # API reference
│   │   ├── cli.md           # CLI reference
│   │   ├── go-sdk/          # Go SDK reference
│   │   ├── java-sdk/        # Java SDK reference
│   │   ├── platform/        # Platform reference
│   │   ├── python-sdk/      # Python SDK reference
│   │   │   ├── async/       # Async Python SDK reference
│   │   │   └── sync/        # Sync Python SDK reference
│   │   ├── README.md        # Daytona v0 guide
│   │   ├── ruby-sdk/        # Ruby SDK reference
│   │   └── typescript-sdk/  # TypeScript SDK reference
│   └── daytona-v2/
│       ├── api/             # API reference
│       ├── cli/             # CLI reference
│       ├── platform/        # Platform reference
│       ├── python-sdk/      # Python SDK feature guides
│       │   └── reference/   # Python SDK class and method reference
│       ├── README.md        # Daytona v2 guide
│       └── typescript-sdk/  # TypeScript SDK feature guides
│           └── reference/   # TypeScript SDK class and method reference
└── SKILL.md                 # Entrypoint that selects the version
```
