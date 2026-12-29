# General Plugin

Language-agnostic agents that work across all technologies and programming languages.

## Available Agents

### Architecture & Design

- **architect.md**: Software Architecture Agent (v2.0) that accepts a `feature.yaml` (product specification) as primary input and generates a `technical.yaml` (technical specification), `technical-proposal.md`, and `infrastructure-proposal.md` as outputs. Includes validation of input completeness, missing data flow, conditional diagram generation (ER, sequence, infrastructure AWS/GCP), solution alternatives with decision matrix, and three-point time estimation. Never generates implementation code.

### Product Specification

- **product.md**: Product Specification Agent that analyzes documents, images, and business context to generate standardized `feature.yaml` files. The generated specification serves as a Definition of Ready (DoR) for engineering teams, ensuring all product requirements are clear, complete, and actionable before implementation begins.

### Data & BI

- **data-analyst-bi.md**: Turns business questions into KPI cards (the single definition of a metric, aligned with the metric registry), reproducible analytical SQL over `core`/`marts`, and Superset dashboard specifications. Hands production metrics to `data-engineer-airflow` through the feature spec.

### Product Design

- **product-designer.md**: Turns a product spec (`feature.yaml` / `change.yaml`) or a raw requirement into a navigable HTML prototype built on the project's design system, plus a design brief for human Design review. Optional step between `product` and `architect`, run by explicit invocation.

## Available Skills

- **executive-summary**: Builds a one-page HTML executive summary of a multi-release initiative before any SDD spec is written: what changes, why the releases go in that order and, per release, today's problem with a verified example, what the user will see, the steps with their status, dependencies and external blockers. It is presented at the daily and confirmed by the team; only then does `product` write `feature.yaml` and `change.yaml`. Template in `references/template.html`.
- **spec-reviewer**: Reviews SDD specs (`feature.yaml`, `change.yaml`, `technical.yaml` and `tasks/*.yaml`). Runs the validator bundled with the skill (`scripts/validate_specs.py` plus `schemas/`) and manually checks what the script cannot (change/task coherence, `depends_on`, verifiable `acceptance`). It rejects any `status` outside the closed vocabulary defined in `references/status-vocabulary.md` (the skill's copy of `context/sdd-specs/status-vocabulary.md`) and reports the value with the allowed ones.

- **data-analyst-bi**: KPI card, analytical SQL patterns (ratios, period variation, cohorts, funnels, rolling windows) and dashboard specification for Superset or Metabase.
- **data-architecture-postgre**: DWH table design in PostgreSQL for the scaffold's `sql/` runner: naming per layer, types, column order for large tables, safe DDL without `CONCURRENTLY`, dimensional modeling and PII classification.

- **investigate-error**: Investigates Voltop charging errors in read-only mode. Joins backend lines from production Loki (Grafana MCP) with app events from the Firebase export in BigQuery, by internal `user_id`, `session_ref` and `session_id`, and returns one trace per session (step where it ended, `error.code`, what the driver saw, probable cause, what to check). Answers the two product-owner questions ("review the last sessions of this user {correo}" and "any charging error in the last 3 hours?"); the email is resolved to ids through a single parameterised lookup tool and never appears in queries or answers. Default window 24 h (7 days by email), maximum 7 days. Setup of the three read-only MCP servers (Grafana, BigQuery, `voltop-db-lookup`) is in `skills/investigate-error/references/setup.md`.
- **requirement-intake**: Turns a raw request (task list, ticket, message) into verified input for the `product` agent. Splits it into requirements, checks what exists today against code, registry and data, writes a one-pager (`references/one-pager.template.md`) that the requester validates, and only then chains `product` -> `architect` -> `spec-reviewer`, asking for an explicit GO before any code.
- **product-design**: Method, limits and checklist the `product-designer` agent follows to build the navigable prototype and the design brief of a feature: high functional fidelity, medium visual fidelity, simulated data. Templates in `references/prototype.template.html` and `references/design.template.md`.

## Validating specs in a project repo

The `spec-reviewer` skill ships its own validator, so it works in any project (for example an SDD registry repo) without copying `scripts/` or `context/` from this repository:

```
skills/spec-reviewer/
  SKILL.md
  scripts/validate_specs.py     # validator (needs python3 + PyYAML)
  schemas/{feature,change,technical,task}.schema.yaml
  references/status-vocabulary.md
```

Run it from any directory:

```bash
python3 -m pip install --user pyyaml
python3 <skill-dir>/scripts/validate_specs.py features/
```

Where `<skill-dir>` is:

- Claude Code, installed plugin: `~/.claude/plugins/cache/seven-samurai-agents/general/<version>/skills/spec-reviewer` (the skill itself receives its base directory from the environment; with a custom config dir it lives under that dir instead).
- Gemini: `.gemini/skills/spec-reviewer` relative to the project.

Schemas are resolved in this order: `--schemas DIR`, `SDD_SCHEMAS_DIR`, the bundled `schemas/`, then `context/sdd-specs/` (repo mode).

By default every rule fails (`--profile full`). For a registry with historical specs that do not pass, `--profile core` fails only on the basic structure of `feature.yaml`, `change.yaml` and tasks and on invalid `type` and `status` values, and reports the rest as warnings.

Exit codes: `0` valid (warnings do not fail), `1` invalid specs, `2` environment or usage error (missing PyYAML, schemas not found, bad arguments). Missing PyYAML prints the install command.

### CI example for a registry repo

Pin the version by checking out this repository at a commit SHA (or tag) that contains the plugin version you want, and run the bundled validator against `features/`:

```yaml
jobs:
  validate-specs:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - run: python3 -m pip install pyyaml

      - name: Fetch spec-reviewer (pinned)
        uses: actions/checkout@v4
        with:
          repository: bastion-core/agents
          ref: <commit-sha-or-tag>   # pin: bump deliberately, e.g. the commit that released general 1.11.0
          path: .agents
          sparse-checkout: plugins/general/skills/spec-reviewer

      - name: Validate specs
        run: python3 .agents/plugins/general/skills/spec-reviewer/scripts/validate_specs.py features/
```

If the plugin is installed on the runner instead (`claude plugin install general@seven-samurai-agents`), point to `~/.claude/plugins/cache/seven-samurai-agents/general/<version>/skills/spec-reviewer/scripts/validate_specs.py` and fix `<version>` explicitly rather than using a glob.

### Keeping the bundled copies in sync (maintainers)

`scripts/validate_specs.py` and `context/sdd-specs/*.schema.yaml` are the single source of truth. After changing them run `scripts/sync-spec-validator.sh` to refresh the copies in this skill and in the Gemini skill; CI runs `scripts/sync-spec-validator.sh --check` and fails on drift.

## Using the product designer

The `product-designer` agent prototypes a feature so its experience can be reviewed before any architecture or code work.

- **When to use it**: the feature changes what people see or do, and the flow, states and messages should be validated before it is built.
- **How to invoke it**: ask Claude Code to use the `product-designer` agent (`general:product-designer`) and give it the path to the spec, or the requirement. It runs only by explicit invocation: `product` and `architect` do not call it.
- **What it needs**: the spec or requirement, the platform (web or mobile) and access to the product's interface code or design guidelines. With a local browser it runs its own self-review; what it cannot run is recorded as `sin verificar` in the brief.
- **What it delivers**: `design/prototype.html` (one self-contained file per flow, simulated data, no external resources) and `design/design.md` (the design brief), next to the spec.
- **Limits**: it writes only inside the feature's `design/` folder. It does not change specs, production code, tokens or official components, and it does not decide business rules: the open ones are listed in the brief as gaps for `product`.
- **Design approval**: a human decision. The agent only writes `en revisión`; the project's Design lead records `aprobado` or `cambios solicitados` in the brief, for each version. The approval is a team agreement recorded in the brief, not a technical gate: `architect` does not check it, so whoever requests the architecture work first confirms that the current version is approved.

## Usage

General agents are technology-agnostic and can be used in any project:

```bash
# Install the architect agent
./scripts/sync-agents.sh
# Select: architect
```

These agents complement technology-specific agents by providing high-level guidance and planning before diving into implementation details.

## When to Use General Agents

Use general plugin agents when:
- Generating technical specifications from a feature.yaml (product specification)
- Planning system architecture before implementation
- Making high-level technical decisions
- Designing system structure and component interactions
- Evaluating architectural patterns and approaches
- Generating product specifications from requirements, documents, or mockups
- Validating the experience of a feature with a navigable prototype before it is built
- Need guidance that applies across programming languages

## Organization

General agents are kept separate from technology-specific plugins because:
- They don't depend on specific programming languages or frameworks
- They can be used alongside any technology plugin
- They focus on conceptual and architectural concerns
- They provide value at the planning and design phases
