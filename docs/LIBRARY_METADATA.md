# Library block in the frontmatter

The `library` block is optional metadata in the frontmatter of an agent (`plugins/*/agents/*.md`) or a skill
(`plugins/*/skills/*/SKILL.md`). It gives each entry a stable identity so the Capsule Code platform can track
it in its agent library and catalog, even when the entry is renamed.

Claude Code does not use this block: it ignores frontmatter keys it does not know, so adding it does not
change how the agent or skill is loaded or invoked. The copies under `gemini/` do not carry the block.

## Example

```yaml
---
name: backend-py
description: Backend Python Development Agent specializing in Clean Architecture ...
model: inherit
color: green
routing:
  stacks:
  - python
library:
  id: 3f2b8c1e-6a4d-4f0e-9b7a-2d5c8e1f4a60
---
```

## Keys

| Key | Meaning | Value |
|---|---|---|
| `id` | Stable identity of the entry. It does not change when the entry is renamed or its description changes. | Lowercase UUID v4, for example `3f2b8c1e-6a4d-4f0e-9b7a-2d5c8e1f4a60`. |

`id` is the only key allowed inside `library`.

## Rules

- The block goes at the end of the frontmatter, after every other key (including `routing`).
- The Capsule Code platform sets the block when it opens a proposal. A new entry gets a new UUID v4; an edit
  keeps the existing `library.id`, and an entry that still has no block gets a new one in that PR.
- Never edit or reuse an existing `library.id` by hand. Copying an agent or skill to create a new one must
  replace the id with a fresh UUID v4 (for example `python3 -c "import uuid; print(uuid.uuid4())"`).
- A file without the block is still valid; it just has no stable identity in the platform until a proposal
  adds one.

## Proposing changes from Capsule Code

Members with access to Capsule Code (administrator, developer, product or data analyst roles) can propose a
new agent or skill, or an edit to an existing one, from **Settings > AI > Library**.

When a proposal is submitted the platform opens one pull request against `main` per proposal, following the
`general:github-workflow` conventions (branch, commit and PR text in English). The PR contains:

- the agent or skill file, with the `library` block set by the platform;
- the version bump of the plugin in its `plugin.json` and in `.claude-plugin/marketplace.json`;
- the line for the entry in the plugin `README.md`;
- who proposed the change and their role, in the PR description.

The platform never merges, approves or closes pull requests. Only an administrator of this repository reviews
and merges them on GitHub. When the PR is merged, the platform syncs its catalog from `main`.

## Branch protection on main

`.github/CODEOWNERS` assigns the administrators team as code owner of the whole repository. Branch protection
on `main` must be configured as follows (Settings > Branches > Branch protection rules, or an equivalent
ruleset):

- Require a pull request before merging.
- Require approvals: 1.
- Require review from Code Owners.
- Dismiss stale pull request approvals when new commits are pushed.
- Require status checks to pass before merging, with the required check `Validate Agent Files` (the `validate`
  job of `.github/workflows/validate-agents.yml`).

With this configuration a PR opened by the platform cannot be merged without the approval of a code owner, and
a merge that breaks the frontmatter is blocked by the validation job.

## Validation

`scripts/validate-agents.sh` accepts files without `library`. When the block exists it checks that:

- the whole frontmatter is valid YAML;
- `library` is a mapping whose only key is `id`;
- `id` is a lowercase UUID v4 (`^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$`).

It also checks across the repository that no `library.id` is repeated between files; a repeated id fails and
lists both paths.

When adding or changing the block, bump the plugin version in its `plugin.json` and in
`.claude-plugin/marketplace.json`.
