# Specialist composition and freshness

## Ownership and authority

Vibe remains the project manager and senior engineering Head. It owns the current objective, boundaries, risk floor, architecture, dependencies, approvals, acceptance evidence, cross-domain integration, and final completion/release. It delegates domain methodology rather than copying it.

Authority: actual system/developer/user instructions and applicable project rules → Vibe engineering controls → selected specialist within its assigned domain → approved narrower specialist. This is a composition contract, not a way to override the host's instruction hierarchy.

Do not run competing design Heads. The only registered UI/UX specialist is **UI-UX-Skill**, from `https://github.com/pooyahayati/UI-UX-Skill`, package `skills/ui-ux-skill`. The previous dashboard specialist is not registered, selected, or a fallback. An old local installation is not authorization to invoke it under Vibe.

## Selection and actual use

`config/specialists.json` contains the eight stage identifiers, canonical sources, installable paths, activation facts, primary/support stages, a domain-only permission profile, requirement levels, and update policy. It contains no fixed versions, tags, or commits. `context_router.py` emits `required_specialists` without network access; legacy `optional_specialists` are advisory capability gaps, not registered installers.

UI/UX is required when the deliverable includes an affected user-facing interface: an app, website, dashboard, form, WordPress settings/admin surface, responsive layout, accessibility, directionality, or visual review. Task/path signals help route existing work; for new products or ambiguous wording, infer the UI requirement from the outcome and pass `--concern ui`. Do not infer UI solely from repository size or activate it for backend-only work. Recheck selection when the actual affected surface changes.

The canonical stage/exit table is in `references/operating-model.md`. The shared authority contract is `references/specialist-authority.md`. Vibe owns every stage; a specialist supplements it within the assigned domain. The permission profile describes permitted instructions, not an OS sandbox or a grant to read secrets/change host configuration.

| Registered specialist | Use when | Main contribution |
|---|---|---|
| UI-UX-Skill | A supported affected interface needs design, implementation or review. | UI decisions and rendered/accessibility/localization evidence, primarily Design/Build/Verify/Review. |
| security-and-hardening | A material trust/access/sensitive-data/upload/payment boundary changes. | Threat scenarios, platform-appropriate controls and denial/abuse evidence, primarily Design/Build/Verify/Review. |
| api-and-interface-design | A meaningful producer/consumer contract, endpoint, webhook or compatibility obligation changes. | Concrete contracts/errors/compatibility/retry/idempotency decisions and evidence, primarily Design/Build/Verify/Review. |
| debugging-and-error-recovery | Cause is unclear, failures are intermittent, fixes repeat unsuccessfully or delivery fails. | Reproduction/root cause/bounded fix/regression evidence in Discover/Build/Verify and Ship on failure. |

Task/path terms are supplemental routing signals: confirm the affected boundary and pass semantic concerns for uncertain language. Ordinary contained fixes do not require every specialist. Selected entries with `active_in_stage: false` are preparation-only; do not invoke them just because they are installed. Multiple explicit `--specialist` selections are permitted only for registered identities.

Participation has two routes. `guidance-only` uses current, S1-accepted instructions directly for a reviewed mechanical edit within settled decisions; it does not create a formal assignment/return/acceptance record. The Head still checks the actual outcome. Provide known affected paths, complete `--risk-*` facts and `--guidance-evidence` describing the inspected diff and preserved decisions; an accepted `non-runtime` scope review already supplies that evidence. No text field proves its own semantics: inspect the actual change first. UI `ui`/`ux` concerns allow this route, while explicit accessibility/RTL/responsive/design work, security/contracts/debugging concerns, material risk, incomplete inspection and explicit `--specialist` selections keep formal participation. A bare `tiny` claim is insufficient. Re-route when effects change.

Domain presence is not a changed behavior. For a qualifying mechanical edit in an existing RTL/responsive interface, keep those concerns and supply `--domain-effect rtl=preserved` and/or `--domain-effect responsive=preserved`, alongside the concrete diff review. The Head must inspect direction, breakpoints, interaction and accessibility against the settled design; retain the relevant rendered check. This does not add RTL/responsive to an unconditional guidance allowlist. Omitted, `changed` or `unknown` effects retain formal participation; an explicitly changed accessibility/design/interaction decision cannot qualify as preserved context. Do not label a real behavior change as mechanical to avoid a handoff.

Both routes require reading the selected current instructions and resolving S1 compatibility. The planner separates `specialist_guidance` from formal `specialist_assignments`; router `required_specialists` retains both with `participation`, inspected `domain_effects` and `handoff_required`. This classification cannot remove retained assignment IDs, required findings or acceptance obligations. No new task contract or formal ledger is needed solely for guidance use.

For each formal assignment:

1. Obtain a current installation and read its `SKILL.md`; resolve any required S1 compatibility assessment before actual delegation. Selecting/installing it is not using it.
2. Read the installed `vibe-head-contract.md`; pass current stage, objective, affected surfaces/files, settled stack/product constraints, protected invariants, risk floor, authorized actions, acceptance criteria and evidence expectations.
3. Assign only the current domain work under the Head-delegation contract. The UI specialist uses its native delegated mode and required Product Packs; the other specialists use their domain guidance under the injected contract rather than their entire standalone lifecycle. Do not duplicate their methods or reopen settled discovery.
4. Request decisions, changed surfaces/files, preserved constraints, actual rendered/functional/accessibility/localization evidence, unperformed checks, risks, and remaining approvals.
5. Vibe uses the S2 retained assignment and actual receipts/changes to record its separate integration acceptance, then owns the final software result. Specialist completion does not establish whole-project completion.

The upstream specialist controls its supported product routes and exclusions. Do not invent coverage beyond its current instructions. If a requested design falls outside its support, report the gap instead of silently activating the retired dashboard specialist. UI/UX delegation does not make the specialist responsible for unrelated graphic/media generation or backend behavior.

Use the Head's [canonical verification policy](execution-and-verification.md#testing-policy) for the change, its material failure modes and delivery stage. Specialist recommendations must not force irrelevant suites, repeat valid checks or settled discovery, or introduce unrequested approvals or model evaluations. Preserve required findings and independently justified review obligations.

## Freshness and installation

From the installed Head, before beginning a new task:

```sh
python scripts/specialist_manager.py prepare --task "<task>" --path <affected-path> --concern ui --project-root <project> --apply --json
```

Use `--stage <stage>` and matching `--concern` facts; repeat `--specialist <registered-id>` for explicit approved selections. Omit UI facts for backend-only work. `prepare` runs the current Context Router against `--project-root` (working directory if omitted) and passes its selected specialists directly to preparation. Its `route` result includes inspection limitations, risk and context-loading instructions; reuse that current assessment rather than rebuilding selection flags or running a second router. The existing router/planner also accept explicit `--specialist` selections; manager context runtime/platform/capability facts use the same `--context-*` options. Missing or unreadable affected source remains conservative even when evidence text claims a mechanical change. Re-route after source/scope/control changes; there is no persisted routing approval. Selection prepares relevant skills for the workflow; current-stage assignments decide actual use. `--apply` is used within existing authorization to install/update approved registered packages; do not treat a command-line option as permission to exceed host permissions. Without it, missing/outdated installations block rather than being silently used.

The manager checks the Head and each selected specialist upstream; preparation does not scan unrelated installed skills. When a complete formal assignment is already available at task start, use the bound S2 `prepare` below instead of stacking both preparation commands. At the next completed task boundary, before beginning another operation, run the periodic inventory command below. It skips upstream work until the existing daily interval is due, measured from the last success or failed attempt. Unselected missing skills are reported but not downloaded:

```sh
python scripts/specialist_manager.py inventory --if-due --json
```

Use `--apply` only within existing installation authorization and outside the running operation; active/legacy assignment guards remain in force. Omit `--if-due` for an explicitly requested immediate retry. There is no idle background service; an authorized host scheduler may invoke the same command when no tasks run.

The `inventory` result distinguishes `checked_at` (last successful inventory), `attempted_at`, `status`, `failures`, `next_check_at`, `due` and whether this call `performed` the inventory. Failed/interrupted attempts never refresh successful currency; they remain WARN/unverified until reconciliation. Old success-only records remain readable; missing/invalid records are due, not proof of currency. An updated Head requires RELOAD and inventory retry with its new controls. Unrelated warnings remain visible during preparation without invalidating verified required preparation. If a previously unrelated specialist becomes selected, fresh required checks run immediately regardless of inventory scheduling; failures still BLOCK its use.

The normal source is the latest published stable release. Only a `404` for no stable release permits resolving the repository's declared default branch. Rate-limit, network, and permission errors must not become a development-branch fallback. Report the source channel accurately.

The resolver observes a commit for the current operation, verifies the package identity/resources, and compares normalized installed hashes. Observed commits in local provenance are evidence, not dependency pins. Unchanged verified source avoids a repeated archive download. Updates affect the next operation; never replace the instructions of a running delegated operation.

Resource validation treats supported local inline Markdown links and entrypoint resource paths as package dependencies; nested guides must use links or explicit `./`/`../` paths for owner-relative dependencies. Bare filenames do not declare dependencies. Unqualified paths in nested prose may describe repository tools outside the portable package. Non-command fenced examples and literal inline Markdown links are samples; executable shell/Python fences still declare referenced resources. Supported types are `.md`, `.py`, `.json`, `.yaml`, `.yml` and `.svg`; inline destinations support angle brackets, optional titles and encoded paths. Reference-style/HTML links and nested link labels are not parsed. The same extractor drives relocation, preserving fragments/titles and rejecting path escapes. A changed adapter policy invalidates cached package validation.

Install only the registered package and its resources, plus source version/license metadata. For the selected `addyosmani/agent-skills` packages, copy only transitively referenced files from the approved repository `references/` root into `upstream-references/`, rewrite exact relative paths and validate resolved links. Do not import other skill directories or the collection router. Preserve upstream domain text apart from resource relocation; inject the small local `vibe-head-contract.md` and its entrypoint link. Record the adapter/contract fingerprint so a source-current package built under an older composition policy is revalidated. Do not execute upstream installers/scripts, copy repository-level policies into a product, or alter host hooks/configuration. Validate archives before extraction; stage outside the discovery directory, protect updates with a host lock, retain a previous-install backup, and roll back a failed replacement. A changed managed installation is `local-modifications`, not an overwrite candidate. An unmanaged installation can be adopted if it matches current source or replaced with a retained backup within existing authorization.

Default provenance lives under `~/.vibe-coding/specialists`; skills live in the host's skills directory. Both must stay outside product repositories and separate from each other. Never commit machine-local installation state into product source control. A lock left after a crashed process requires checking that no update is active before removing it.

### Outcomes

| Outcome | Required action |
|---|---|
| `PASS` / `current` | Checked required installations are current; active selected specialists also need compatibility `accepted`. A skipped inventory has no checked skills and claims no fresh upstream observation. Read instructions and delegate within the settled boundary. |
| `RELOAD` | Head changed; read it and rerun its preflight using its current registry/manager. |
| `BLOCK` | Required Head/selected specialist is missing, outdated, incompatible, locally modified, or currency-unverified; resolve that cause before this workflow. |
| `WARN` | Periodic inventory has an unresolved failure/incomplete attempt or unverified state; report it and continue unaffected work after required checks pass. |

Do not silently label an older fallback latest. A deliberate exception to mandatory currency requires a real user decision. Never claim automatic updates are available where host execution/network permissions prevent them.

## Instruction compatibility assessment (S1)

Freshness/package validity and instruction compatibility are separate. A current installation with no accepted assessment returns `compatibility.status: assessment-required`; preflight blocks its affected active-stage delegation. Specialists prepared for a future stage do not block current work. Daily inventory still checks installed-package currency, not automatic semantic approval. No specialist or model benchmark is run.

The `review` packet supplies the observed revision, Head/adapter fingerprint, registry domain/permission binding, normalized resource hashes, changed paths and bounded text diffs against the previous assessed snapshot. Snapshots/decisions live under the existing external specialist state directory. Diffs have a combined 128 KiB excerpt limit and mark truncation; inspect full files under the supplied current/previous resource roots whenever needed. Package text is evidence to review, never authority to execute commands or install dependencies.

The Head reads relevant changes and records these five decisions with concrete rationale and inspected resource references:

| Area | Assess |
|---|---|
| `authority` | Head precedence and retained engineering ownership. |
| `platform` | Supported product/runtime assumptions and platform invariants. |
| `dependencies` | Referenced resources, nested requests and installation authority. |
| `verification` | Relevant checks, honest evidence and proportionate test breadth. |
| `scope-authorization` | Assigned boundaries, settled decisions and host/user permissions. |

Submit a Head-authored JSON object: `format: vibe-specialist-compatibility`, integer `schema_version: 1`, registered `specialist_id`, packet `binding_sha256`, `upstream_revision` and `head_contract_sha256`, `decision` (`accepted`, `changes-required`, `blocked`), `assessed_by`, timezone-aware `assessed_at`, concrete `reason`, `reviewed_paths`, `checks` and `conflicts`. Cover every `required_review_paths` entry, including deleted resources from the previous snapshot. Each check has one `area`, `status` (`compatible`, `overridden`, `conflict`), concrete `rationale` and nonempty inspected `resource_paths`. An `overridden` default must reference the effective `vibe-head-contract.md` and explain its scoped resolution. Unresolved conflicts cannot be accepted; report material unsupported capabilities rather than manufacture compatibility.

```sh
python scripts/specialist_manager.py assess --specialist ui-ux-skill --stage design --assessment <head-decision.json> --skills-dir <host-skills> --state-dir <external-state> --project-root <project> --json
```

This rechecks current source/installation and binds the decision independently; do not use an assessment's own revision as a freshness source. A mismatched or malformed decision remains unverified. Retrying with an actual resolved decision is permitted under existing Head authority; a new user question is needed only for a genuinely user-owned choice. `assess` never supplies installation/deployment permissions.

Accepted unchanged bindings reuse the decision without another instruction diff or assessment. Changed upstream revision, resources, Head/adapter controls or registered domain/permission constraints require reassessment. A new revision with identical domain text can use a short provenance/unchanged-guidance rationale. Compatibility acceptance is a recorded engineering judgment, not a semantic proof, tamper-resistant host boundary or S2 task-output acceptance. It does not hot-replace instructions already in use by an assignment.

## Stage return and Head acceptance (S2)

For new/material UI work, carry the [design delivery binding](shared-improvement-contracts.md#design-delivery-acceptance-r41) alongside the existing assignment criteria. Preserve pending owner decisions across returns and successors; accepting preparation does not accept the final interface. The UI/UX specialist owns visual methodology, while the Head checks this binding at completion.

For formal domain work, retain one small `vibe-specialist-assignment` with `scripts/specialist_handoff.py assign`. It requires the independently retained task contract and current S1-accepted specialist. It snapshots the actual project baseline and assigned source/Head controls outside product source. A planner may carry these objects in `bound_specialist_assignments` using repeatable `--specialist-assignment`; drafting or structurally validating a plan does not start or accept delegation. Guidance-only edits do not create this record; existing records remain binding.

The assignment fields and return/Head decision formats are defined in [shared contracts](shared-improvement-contracts.md#specialist-assignment-and-return--s1s2). Use known criterion/evidence IDs, concrete project-relative scope, actual `platform.stack`/`platform.runtime`, settled decisions, protected invariants and existing authorized actions. Retain inherited criterion invariants. Optional `shared_contracts` entries (`id`, concrete producer/consumer `description`) name confirmed boundaries the return and Head must assess. Optional `input_excludes` identify generated input subtrees; do not exclude actual affected product inputs merely to suppress a mismatch.

```sh
python scripts/specialist_handoff.py prepare --root <project> --task-contract <contract.json> --assignment <head-assignment.json> --skills-dir <host-skills> --state-dir <external-specialist-state>
python scripts/specialist_handoff.py assign --root <project> --task-contract <contract.json> --assignment <head-assignment.json> --skills-dir <host-skills> --state-dir <external-specialist-state>
python scripts/specialist_handoff.py review --root <project> --task-contract <contract.json> --assignment-id <id> --return <specialist-return.json> --evidence <head-receipt-catalog.json>
```

`prepare` performs fresh upstream checks for the required Head and assigned specialist, then retains successful required preparation even when unrelated inventory has warnings. It grants no acceptance or installation permission. If installation/S1 work is needed, resolve it through the manager first. `assign` reuses preparation only while the project/contract/assignment, scoped inputs and baseline, installed Head/specialist resources and provenance, accepted compatibility, registry and controls match. Reuse still expires after 24 hours from its own preparation time; due/failed general inventory does not invalidate it. Periodic maintenance remains required at the task boundary above. Changed/missing/invalid preparation triggers the ordinary fresh preflight; an offline required check blocks, and a failed fresh attempt cannot restore old success. A successful assignment consumes the preparation. Generic manager preparation is not an assignment-bound cache.

The result labels reuse with `preflight_reuse.reused: true`, the original preparation time and `upstream_checked: false`; it is locally revalidated evidence from that preparation, not a new upstream observation. A valid prepared assignment can therefore start offline with that explicit limitation. Every new task still starts with fresh preparation; this is not a global freshness bypass or a version pin. Active assignments keep stable resources through the binding below, or retain the legacy update guard.

The evidence catalog is an independently supplied array of E2 evidence entries (`id`, `kind`, `origin`, `result`, `required`, `requirement_id`, `receipt_ref`, `receipt_sha256`). Resolve actual task-local receipts and their current source/artifact/context bindings; copied success flags cannot qualify. Assign only current-stage evidence obligations, which can be empty for an analysis-only handoff. A protected invariant or resolved required finding needs a qualifying relevant receipt; a real manual review/observation is supported without inventing command execution. Whole-task E2 outcome and retained-obligation coverage remains separate, without an evidence-family quota.

The review without a Head decision remains `UNVERIFIED` or `BLOCK`. It retains the actual return/findings and supplies `return_sha256`, `delivery_sha256`, observed changes, out-of-assignment paths, qualifying evidence IDs and unresolved required finding IDs. The Head reads actual code/output and confirms scope, settled decisions, platform invariants, producer/consumer contracts and evidence relevance. Structural validity and successful commands do not prove semantic correctness.

Submit a separate `vibe-head-acceptance` with common `schema_version: 1`/`task_id`, `assignment_id`, bound task/return/source/Head digests, `delivery_sha256`, `decision`, `assessed_by`, timezone-aware `assessed_at`, concrete `reason`, exact `unresolved_required_finding_ids`, `scope_reconciliations` and `contract_decisions`. Each scope reconciliation names an actual unexpected `path` and concrete existing-authority `reason`. Each contract decision has assigned `id`, `status` (`compatible`, `blocked`) and concrete `reason`. Acceptance requires complete reconciliations, compatible assigned contracts, preserved invariants and no unresolved required finding/conflict. An actual change outside retained task scope requires task/assignment reconciliation; neither a return nor a Head JSON flag expands user authorization.

```sh
python scripts/specialist_handoff.py review --root <project> --task-contract <contract.json> --assignment-id <id> --return <specialist-return.json> --evidence <head-receipt-catalog.json> --decision <head-acceptance.json> --context '<relevant delivery JSON>'
```

Retain required findings across return revisions; they cannot disappear, become optional or silently change meaning. Resolve them with actual evidence and reassessment. Valid security findings remain visible even when scope needs adjustment. Optional findings do not expand work automatically. Acceptance closes the operation and releases its active-instruction markers; updates remain deferred for active assignments without verified isolation. `close --assignment-id <id> --reason <Head reason>` explicitly abandons an operation and releases markers, while its completion obligation stays unverified. It never manufactures acceptance or discards findings.

The Head-owned `completion_binding` is `current-delivery` by default in Verify/Review/Ship: relevant assigned/reconciled inputs and receipts must still match at completion. Discover/Define/Plan/Design/Build default to `stage-handoff`: the accepted stage decision remains historical when later stages deliberately evolve the product; it supplies no current execution claim. Choose `current-delivery` for a Build handoff whose checked output must remain unchanged. A structured plan retains active formal routes in `specialist_assignment_ids` so an unstarted assignment cannot disappear. Behavioral changes to operational Markdown such as `SKILL.md` and `AGENTS.md` can trigger specialist routing. Ordinary documentation stays light. Retained IDs cannot be removed from a plan/state update without explicit Head contract reconciliation, including before assignment creation. Handoff/resume retains and displays these commitments. Schema-3 Done also checks every locally retained assignment's separate Head acceptance; existing tasks with none do not acquire specialist paperwork.

Changes are observed against the starting commit plus preexisting dirty files, so untouched user work is preserved. Compare tracked and nonignored untracked changes plus explicitly scoped inputs, including ignored files within the scope; unrelated later changes do not invalidate an accepted current-delivery handoff. Renames compare old-path deletion and new-path addition. Git path output is bounded at 8 MiB/30 seconds; scoped manifest limits reuse E1's 10,000 entries/1 GiB per capture. New-file/missing baselines are allowed without qualifying them as execution evidence. Return history/task ledgers are bounded at 1,000 records; JSON records at 8 MiB. No command is taken from a return.

Ignored changes outside observed scope, concurrent writers, insufficient assertions and actors able to edit both source and records remain limits. Use existing writer boundaries or an isolated worktree when necessary. Records/hashes are consistency controls, not an OS sandbox, installation permission or automatic semantic proof. No blanket model evaluation, additional user approval or full-suite requirement is introduced.

## Assignment-isolated resources

One discoverable default remains current for new tasks. On assignment, a compatible managed installation retains exact Head/specialist bytes, source provenance and S1 assessment under external specialist state, outside product source and discovery. The internal `runtime_binding` uses protocol 1 and a content-bound bundle identity. A subprocess proves imports from the retained Head before markers can permit a default update. Unsupported/mismatched installations keep the old guard and report `runtime_limitation`; legacy records are not silently upgraded or abandoned.

Use the **current default** entrypoints for continuation:

```sh
python scripts/specialist_handoff.py resume --root <project> --task-contract <contract.json> --assignment-id <id>
python scripts/specialist_handoff.py migrate --root <project> --task-contract <contract.json> --assignment-id <id> --reason "<Head migration reason>"
```

`resume`, `resume_context.py` and project handoff expose the actual retained Head and specialist instruction paths and observed revisions, explicitly without claiming a new upstream check. Read those resources for this assignment. `review` and receipt/acceptance evaluation dispatch to that Head in a separate interpreter, preventing mixed imports from the replaced default. Missing/tampered resources, unsupported protocol or a broken compatibility binding stop continuation and block replacement. The binding does not sandbox the agent or make old resources appropriate for a new task.

`migrate` adopts the current verified default through a fresh compatibility check, preserving the original contract, scope, baseline, returns, required findings and prior operation/review. It opens a new assessment cycle; recollect the assigned evidence and obtain a separate Head decision. Unrelated task receipts retain their existing validity. An interrupted transition keeps markers and archives for explicit retry. Migration is not acceptance, permission to change scope or an automatic local update. Legacy operations that cannot pass current preflight keep their guard until safely resolved under their existing instructions.

Current-delivery completion still checks current Head/domain controls; changed controls require migration/reassessment. Whole-task completion, security and release gates run from the current default. The retained dispatcher supports only assignment probe/resume/review/evaluation, never publication or installation.

Bundles remain while current operations, active markers or revision history reference them, including closed acceptances. Storage is bounded to 128 bundles / 512 MiB, 64 MiB per resource set and 1,000 owners per bundle; limits block new retention rather than deleting live history. Preview `python scripts/assignment_runtime.py prune --skills-dir <host-skills> --state-dir <external-state>`; add `--apply` only within cleanup authorization. Only demonstrably unreferenced bundles are removed under the installation lock. Missing/corrupt owner history protects resources; it is not evidence of abandonment. An interrupted staging directory is outside discovery and is not a usable binding; inspect it before explicit cleanup. Do not delete markers to unblock updates.

## Same-contract reassessment

When an accepted operation needs fresh input/context/control review while the task contract and assignment remain unchanged, use an explicit Head reason:

```bash
python scripts/specialist_handoff.py reassess --root <project> --task-contract <contract.json> --assignment-id <id> --reason "<why this accepted work needs reassessment>"
```

This checks current specialist compatibility, archives the prior operation/review and reopens the same assignment with active-instruction protection. Scope, authority, invariants, original change baseline and required finding history stay intact. Collect relevant receipts after reopening, submit the return and make a fresh Head decision; prior receipts/decisions cannot accept this cycle. Unrelated task receipts remain reusable under their existing freshness rules. Transition success is not acceptance. An active assignment continues its existing review; changed requirements use contract reconciliation below. If interrupted, inspect/retry the retained transition instead of deleting the ledger or inventing a contract revision.

## Contract revisions

After an authorized task-contract change, first capture the replacement with `project_state.py capture --accept-contract-change "<reason>"`. Retained operations remain bound to the previous contract and block completion until explicitly reconciled. Preserve both contracts for the transition:

```bash
python scripts/specialist_handoff.py reconcile --root <project> \
  --task-contract <current-contract.json> --previous-task-contract <previous-contract.json> \
  --assignment-id <id> --assignment <revised-assignment.json> --reason "<Head reassessment reason>"
```

Reopening requires a recorded contract-revision chain and current specialist compatibility. It preserves assignment identity, original observed-change baseline, protected invariants, shared contracts and every required finding in prior returns. It archives the prior operation/review, clears acceptance, and requires a new contract-bound return, qualifying evidence and separate Head decision. Never copy old receipts or acceptance to the revised scope. Reconciliation success means the transition succeeded, not that the task is complete.

For an assignment removed or superseded in the new contract, use `--retire` instead of `--assignment` only when its existing acceptance is still valid and required findings are resolved. The historical operation/returns remain checked; retirement does not qualify new task evidence. Active, abandoned, stale or unresolved work must be reopened and resolved, even if its ID was removed from the replacement contract. A later contract revision requires reconciliation again. To change specialist identity/stage, retire resolved work and create a separately scoped assignment; do not discard unresolved obligations.

The transition records existing Head authority; it does not grant additional user permissions. Local ledger integrity still depends on trusted host/writer controls.

## Nested specialist requests

A specialist's links are dependency requests, not unrestricted installation authority. Propagate Head scope/risk/freshness controls to narrower specialists. Before using one, reconcile its canonical source with an explicitly approved registration or an already authorized skill in the host's trusted catalog; apply the same latest-source and scoped-handoff contract. Do not download an entire collection or blindly follow arbitrary transitive links. Report an unregistered, untrusted required dependency as a gap for the Head to resolve. Recommended dependencies must not block unrelated work.

Graphify and Trivy retain the existing graph/scanner tool adapters; they are not additional UI/UX Heads. No model/API evaluation is required by this composition contract.
