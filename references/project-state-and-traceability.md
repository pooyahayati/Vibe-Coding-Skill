# Project State and Traceability

## Repository as persistent project memory

Conversation history is not the project database.

Keep durable **project knowledge** in the repository and Git/GitHub when another developer needs it: requirements, architecture decisions, meaningful status, tests, migrations, setup, and release history.

Keep **tool operational state** outside the repository: graph caches/state, security reports, coverage reports, agent scratch state, benchmarks, and Vibe Coding runtime metadata.

Default local operational state lives under:

`~/.vibe-coding/projects/<project-id>/`

This separation keeps the GitHub repository clean without sacrificing resumability.

## Adaptive documentation

Create only documents that earn their maintenance cost.

### Project README

Use the product's root `README.md` to take a first-time user from “What is this?” to one successful use. For an existing project, read its README, applicable project rules and recorded owner preferences before changing the layout. The owner's explicit instructions take precedence over the defaults below. Record a new or revised layout preference once in the project's maintained rules or decision notes (for example, `AGENTS.md` or `PROJECT.md`). Reuse it across edits and handoffs, including decisions to omit a section.

On first authoring, a redesign, or preparation of the README for publication, resolve the owner choices from existing project evidence first. Ask the remaining questions together in the user's language:

- Especially for GitHub, would you like to supply a header image, have one created, or omit it? For a selected image, use the actual asset above the title, a working path and short descriptive alt text.
- Which person or organization should receive credit, and which public website, if any, should be linked?
- Which license should the project use, if one has not already been declared? If sources disagree, clarify the choice before making a license claim.

Keep drafting the known parts while an answer is pending. Skip missing assets, unconfirmed attribution and unchosen license text. Keep explicit choices that the published README cannot show (such as “no image” or “no website”) with the project's layout preferences. Reuse settled answers; a typo, link repair or other narrow edit does not reopen these questions or trigger a layout rewrite.

Default reading order:

1. **Image, title and introduction.** Use the chosen header image if available. Name the product, its audience and its main benefit in one or two sentences.
2. **Quick start and first use.** Give the shortest supported route for the primary user, any essential prerequisite, one useful action and its expected visible result. A hosted app can start with an access link; a plugin with its installable package and where to find it after activation; a CLI or library with one working command or example.
3. **Documentation.** Link directly to existing guides with descriptive labels. Keep short instructions inline. Split out installation, usage, compatibility, the roadmap, release history or upgrade steps when there are multiple paths, distinct audiences or substantial detail. For a self-hosted product, link to the supported setup, including Compose when applicable. Small projects can omit an empty index; large projects can group links by audience. Reuse existing pages and verify relative links and image paths from the README's location.
4. **License, then Author.** Name the project's declared or owner-selected license and link its file when present. Put the confirmed display name last with the public website if provided.

Use the [document role catalog](project-documentation.md#role-catalog) for other project documents and the [shared lookup](project-documentation.md#paths-used-by-the-project-tools) for their locations.

## Traceability

For significant requirements:

`Requirement → Issue/Task → Acceptance Criteria → Implementation/PR → Tests → Release`

Do not invent GitHub objects when GitHub is not used.

## Identifiers

Stable IDs are useful when the project is large enough, for example `REQ-014`.

Do not add identifiers to tiny projects when they add more bookkeeping than value.

## GitHub

When GitHub is available, use Issues for work, PRs for implementation/review, Actions for CI, and Releases for stable delivery.

Use `scripts/github_traceability.py` for read-only snapshots, local requirement linkage, verification, and explicitly-applied issue creation.

GitHub is an adapter, not a hard requirement. Local traceability state is an index/cache, not a replacement for GitHub objects.

## Drift checks

Compare:
- `ARCHITECTURE.md ↔ Code`
- `PROJECT_GRAPH.md ↔ Actual major dependencies`
- `README.md ↔ Runtime/setup`
- `ROADMAP.md ↔ active milestones/issues`
- `STATUS.md ↔ repository reality`

## Handoff

Before handoff verify tests/checks, current branch/PR, objective, blockers/risks, pending decisions, graph freshness when relevant, deployment/migration state, and the next executable step.

## Repository purity

Before commit or push, run `python scripts/repository_purity.py --root . --json`. Tool-generated artifacts must not become tracked project files. See `references/local-workspace-and-repository-purity.md`.

## Local state automation

Use `python scripts/project_state.py capture --root . --json` for operational snapshots and `project_state.py drift` before handoff or risky continuation. Machine state stays local; update Git documents only when their semantic content changed. See `references/project-state-automation.md` and `references/github-traceability-automation.md`.
