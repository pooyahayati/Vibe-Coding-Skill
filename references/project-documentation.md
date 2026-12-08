# Project documentation

Use this guide when creating, splitting, renaming or organizing project documents. A role can be a section, a page, a published service or a machine-readable contract. Create a separate file when a particular reader needs an independently maintained reference.

## Choosing a home

1. Follow the owner's explicit additions, omissions, paths and combinations. Record each lasting choice once in the project's maintained rules or decision notes. Explain any effect on tool discovery, distribution or existing links before changing a required location.
2. Inspect existing pages, headings, links and consumers by purpose, including names such as `INSTALL.md`. Update the existing source. In an existing project, the new defaults apply to new files. Move existing files only on explicit request. When moving a page, fix incoming and outgoing links, images, anchors, build inputs and package references together.
3. Keep the product README in the repository or product root. Put new human-facing standalone guides in `docs/` by default. Link useful pages from the README's Documentation section. Short instructions belong with the reader's existing task. In a multi-product repository, use the relevant product boundary. Avoid empty pages and parallel hand-maintained copies.

## Role catalog

Names below are defaults. For the image, owner, license and first-use choices, follow the [project README guidance](project-state-and-traceability.md#project-readme).

| Role / usual name | What it owns and when to split it out |
|---|---|
| `README.md` | Root entry for people. Introduce the product and show one successful first use. |
| `HOW_TO_INSTALL.md` | Prerequisites and a working installation. Split from quick start for multiple platforms, services or installation paths. |
| `HOW_TO_USE.md` | Examples and user workflows after startup. Split when one README example is insufficient. |
| `PROJECT.md` | Durable problem, audience, scope and outcome for continued work. A short README or existing requirements page can cover a small product. |
| `PRD.md` | Detailed product requirements, scenarios and acceptance boundaries. Reuse it for shared product context instead of maintaining the same requirements twice. |
| `STATUS.md` | Current objective, next action, blockers and handoff. Useful for continuing work; omit for a self-contained one-session task. |
| `ROADMAP.md` | Future milestones and priority. A short next-action list fits in status. |
| `ARCHITECTURE.md` | Significant boundaries, components, data flow and constraints. Include a small dependency diagram and key decisions here. |
| `PROJECT_GRAPH.md` | Separate human-readable dependency map only if independently useful. Keep generated graph state in the tool workspace. |
| `DECISIONS.md` | Rationale and alternatives for significant choices. Split from architecture or product notes when decisions need an independent history. |
| `DESIGN.md` | Product experience, visual foundations and approval state. Give the UI/UX specialist the resolved handbook path before its first draft (normally `docs/DESIGN.md` for a new product) and retain that path through handoff. |
| `VALIDATION.md` | A reusable verification method or acceptance record for an identified reader. Keep short contributor checks in the contribution guide and transient test output outside product documents. |
| `CHANGELOG.md` | Notable changes delivered by version. Reuse an adequate existing release history. Preserve a location consumed by release tooling. |
| `UPDATES.md` | A distinct user-facing release summary or upgrade procedure when readers need it. Otherwise one release history suffices. |
| `VERSION` | Machine input only when the release system uses it. Keep the authoritative manifest, plugin header or version file where its consumer expects it. |
| `LICENSE` | Owner-selected distribution terms. Preserve required license notices in the repository root and distributed artifact as applicable. |
| `PRIVACY.md` | Actual data practices for end users when an applicable notice is needed. A maintained public page can be canonical. |
| `TERMS.md` | Owner-approved service terms when applicable. Link the authoritative user-accessible version. |
| `SECURITY.md` | Supported versions and a real private route for reporting vulnerabilities. For GitHub recognition use a supported location such as `docs/SECURITY.md`. |
| `SUPPORT.md` | Help channels and intake information. A contact in the README is enough for simple products. |
| `CONTRIBUTING.md` | Contributor setup, checks and submission process when accepting contributions or onboarding a team. |
| `AGENTS.md` | Instructions scoped to the repository or affected subtree. Keep global rules at the root and local rules at their actual scope. |
| `SKILL.md` | Required agent entrypoint at the root of each installable Agent Skill. Its frontmatter includes the skill name and description. |
| `RUNBOOK.md` | Repeatable operator procedures for a maintained service, e.g. backup, restore and evidence that data recovered. A simple startup command belongs in the install guide. |
| API contract | For an interface consumed independently, link the authoritative schema, generated reference or existing contract (e.g. OpenAPI). Use the tooling's path. Add human examples only where they help. |

Compatibility can start in installation, troubleshooting in usage or operations, and examples with the workflow they demonstrate. Preserve platform discovery files such as a WordPress directory plugin's `readme.txt`. For an Agent Skill, human install/use guides can live in repository `docs/`. Keep agent-required references, scripts and assets inside the installable skill directory and use links that resolve after installing that directory alone.

## Paths used by the project tools

Bootstrap, routing, state capture, handoff and resume share the same role lookup. For a tracked human document they reuse a single existing root or `docs/` file; new files default to `docs/`. An existing PRD can supply project context. For the README, use the root by default and reuse an existing `.github/README.md` or `docs/README.md` if the root README is absent. Keep agent instructions at their applicable scope. A conflict names both candidate paths for reconciliation.

Only when the automated roles need a nonstandard binding, record the choice once in `docs/document-paths.json`. Keys are the conventional filenames for README, status, project, roadmap, architecture, design and project graph. Values are product-relative Markdown paths, or `null` to omit a role. Several roles can share one document. An explicit binding selects the authoritative copy without migrating files. Bootstrap leaves shared content for section-level edits.

~~~json
{"PROJECT.md": "spec/product-brief.md", "PROJECT_GRAPH.md": "docs/ARCHITECTURE.md", "STATUS.md": null}
~~~
