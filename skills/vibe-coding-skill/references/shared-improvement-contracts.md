# Shared Improvement Contracts (P0)

Use this reference for implementation and migration. Existing [verification](execution-and-verification.md), [specialist authority](specialist-authority.md) and [local workspace](local-workspace-and-repository-purity.md) rules remain active.

Schema-2 reports remain declared evidence. Imported remote claims remain unverified without a separate trusted resolver. A qualifying receipt proves its recorded binding and result only. Review assertion quality, host trust and specialist integration separately.

## Common identity and ownership

Each record has `format`, integer `schema_version`, and a nonempty `task_id` stable within the task. Task contracts support legacy version 1 and version 2 for the conditional R35-R39 controls; receipts and specialist assignment/return/acceptance records remain version 1. Format names are `vibe-task-contract`, `vibe-execution-receipt`, `vibe-specialist-assignment`, `vibe-specialist-return` and `vibe-head-acceptance`. Their versions are independent of the skill release, completion report and execution-plan versions.

IDs are nonempty case-sensitive strings, unique within their record collection. Preserve task, criterion, evidence-requirement and assignment IDs across plans, receipts and returns. References must resolve within the same task and accepted contract revision; an ID match alone does not establish equivalent meaning. Use timezone-aware ISO 8601 timestamps and lowercase hexadecimal SHA-256 digests. Missing required values are errors; absence of a conditional value means not applicable, not success.

The Head owns scope, risk, accepted criteria, evidence obligations and integration acceptance. Specialists contribute domain methodology and findings. Host permissions and system/developer/user/project instructions remain authoritative. No format grants permission, starts another lifecycle or changes specialist freshness policy.

## Task and behavior contract — B1/B2

| Field | Type / requirement | Meaning |
|---|---|---|
| `task_id`, `objective`, `scope` | Nonempty string, nonempty string, nonempty string array | Current task and affected boundary; scope is not a permission grant. |
| `risk_tier` | Integer 0–3, excluding booleans | Known risk floor, independent of project size. |
| `risk_facts` | Optional classifier input object | Retained operation/environment/data/boundary facts and, when relevant, the Head's non-runtime scope assessment. The tier must cover its classified floor; facts are not source-verification or permission proof. |
| `acceptance_criteria` | Nonempty object array | At least one required criterion; reuse existing IDs and descriptions. |
| Criterion `id`, `description`, `required` | Nonempty string, nonempty string, boolean | Same meanings as completion schema 2. |
| Criterion `behavior` | Conditional object | Use when the description alone cannot express observable success. |
| Criterion `security_boundary` | Conditional `true` | An inspected changed security outcome: required criterion, failure expectation, protected invariants and required behavioral evidence; see [security acceptance](security-and-dependencies.md#bind-changed-security-outcomes). No inference from tier/keywords. |
| Behavior `user_action`, `expected_result` | Nonempty strings | What the user does and what can be observed; no implementation choice imposed on the user. |
| Behavior `starting_state`, `failure_expectation`, `protected_invariants` | Conditional string, conditional string, conditional string array | Include only meaningful preconditions, failure behavior and protected outcomes. Omission means not applicable. |
| `evidence_requirements` | Nonempty object array | The smallest sufficient verification obligations, selected by changed behavior and risk. |
| `verification_baseline` | Conditional object | Before changing acceptance checks, retain exact pre-change Git `revision` and concrete check/config `paths`; see [integrity review](execution-receipts.md#changed-acceptance-checks). Legacy absence means no recorded protection, not inferred review. |
| Requirement `id`, `criterion_ids`, `kind`, `origin`, `required` | String, nonempty string array, string, enum, boolean | Link each obligation to known criteria; `kind` uses the existing completion gate taxonomy. |
| Requirement `input_paths`, `input_excludes`, `artifact_paths` | Conditional string arrays | Project-relative source/config/dependency/data inputs and explicit exclusions; exact delivered artifacts when relevant. Collected execution requires a meaningful input scope; exclusions default to empty. Artifact paths may name an exact authorized file outside the source root, including the local artifact workspace. |
| Requirement `context_keys` | Conditional nonempty unique string array, version 2 | Select relevant current environment/workload/dataset keys for this obligation. Required for required performance/recovery-family evidence in version 2. Missing/empty values block collection/qualification; unrelated keys do not force reruns. Without this field legacy full-context comparison remains. |

`origin` is `collected`, `reported` or `manual`, as defined below. Every required criterion needs at least one required evidence obligation. Distinct obligations are added only when they cover different necessary outcomes or risk boundaries. Completion reports add `met` and actual `evidence_ids` to criteria; these outcome fields are not part of the pre-implementation acceptance snapshot.

A tiny task can reuse one concise description and a manual or static obligation inline. No new product document, automated test, specialist or approval follows merely from this format. Durable product decisions belong in existing project documents; tool snapshots belong outside product source control.

### Example: lightweight task contract

```json
{
  "format": "vibe-task-contract",
  "schema_version": 1,
  "task_id": "settings-label",
  "objective": "Correct the label without changing settings behavior",
  "scope": ["admin/settings.php"],
  "risk_tier": 0,
  "acceptance_criteria": [
    {"id": "label", "description": "The settings page displays the corrected label", "required": true}
  ],
  "evidence_requirements": [
    {"id": "label-view", "criterion_ids": ["label"], "kind": "visual-check", "origin": "manual", "required": true}
  ]
}
```

### Product decisions (R49)

Use optional `owner_decisions` only for material product choices in a retained version-2 task contract. Keep a single record per question with a stable ID and narrow project-relative paths. Do not duplicate visual decisions, technical details or task permissions here.

```json
{"id":"expiry","scope":["orders"],"question":"When do unpaid orders expire?","status":"pending"}
```

| Status | Additional fields | Effect |
|---|---|---|
| `pending` | None | Missing or conflicting answer. |
| `proposed` | `choice` | A suggestion, still unresolved. |
| `confirmed` | `choice`, `authority` with kind `user` or `project` | Reuse the sourced answer within scope. |
| `delegated` | `choice`, `authority` with kind `delegation` | Record the selected option under explicit, bounded delegation. |

Authority contains `kind`, an actual `reference` to the message or approved project rule and a short `statement` of its scope. Inspect the source. Never manufacture a reference. A stored record cannot authenticate a conversation or establish technical safety. Reuse the ID for the same question and paths. A revised answer requires fresh authority.

Capture decisions once with the existing `project_state.py capture --task-contract` before dependent assignments and evidence. Use the resulting contract for planning and completion. Validate plans against that retained snapshot. Pending choices hold affected workstreams and their dependents. Split independent scope when useful. Read-only proposal work may continue. A passing test cannot settle a choice. On a changed answer reconcile affected criteria, assignments and evidence through their existing revision paths.

Capture, handoff and resume preserve choices and prior sources across tasks. Disjoint tasks keep their own format. Older version-2 readers reject the extension. Reconcile a relevant version-1 contract into version 2 before recording decisions. Existing contracts without the field, completion reports and receipts retain their formats. No separate decision file is required.

### Owner design decisions (R40)

For a new interface or material redesign, use the existing task contract's optional `design_decisions` array for consequential owner choices and applicable sample acceptance. Do not run a universal color/font interview. Inspect existing authority first; obtain one focused answer or scoped delegation only for a material unresolved choice. The UI/UX specialist owns discovery and sample methodology.

Each row has a stable `id`, `kind` (`choice` or `sample`), concrete `description`, affected project-relative `scope`, `status`, `basis` and `authority`. Example proposed record:

```json
{
  "id": "primary-sample",
  "kind": "sample",
  "description": "Primary workspace layout and visual direction",
  "scope": ["src/ui"],
  "status": "proposed",
  "basis": {"reference": "DESIGN.md#primary", "revision": "sample-1"},
  "authority": null
}
```

- `proposed` is not accepted. Use `unknown` with a null basis/authority when legacy evidence is missing; absence of this optional field does not invent approval or mandate rediscovery.
- `approved` requires authority `{ "kind": "visual-approval", "reference": "<actual owner message/decision>", "actor": "<owner>", "statement": "<scoped instruction>" }`. `delegated` uses `kind: design-delegation`; it covers only the recorded choice/scope and is not sample approval. Implementation permission, silence, a screenshot or Head acceptance cannot be substituted. The Head must inspect the source; JSON fields do not authenticate a conversation.
- Reuse unchanged accepted choices without new questions. A materially changed choice/scope needs new owner authority or a proposed/unknown successor basis. Reusing the same source for a changed choice or for promotion from delegation to approval is rejected. Keep unrelated accepted choices unchanged; a new global document revision alone is not a reason to reopen them.
- `project_state.py` and contract-backed planning inherit omitted decision rows from retained project state, including across a different `task_id`. The effective returned `task_contract` and digest are the binding to use afterward. Capture new/changed records once before a relevant UI assignment; no extra approval is requested by capture. Previous values survive in `design_decision_history` in the same snapshot, not a separate ledger.
- UI assignments reference applicable records through `design_decision_ids`; returns preserve those IDs. A settled visual decision uses `{ "design_decision_id": "<id>" }` in `settled_decisions` and must resolve to approved/delegated authority. Free-text legacy/technical constraints never establish owner approval. Pending records can be assigned for proposal work; structured continuity is not final UI acceptance.

This is an additive extension for current task-contract versions 1/2 and handoff version 1. Legacy records without it remain readable and lightweight. Existing assignment reconciliation/resource isolation still applies: migrate an older retained runtime explicitly before relying on these controls. Backend-only tasks and compatible mechanical changes need no new design record, repeated owner approval or formal assignment solely because a pending design exists elsewhere.

### Design delivery acceptance (R41)

When retained design decisions overlap a structured task's scope, bind the intended outcome once in its existing contract:

```json
"design_delivery": {
  "mode": "accepted-ui",
  "decision_ids": ["primary-sample"],
  "criterion_ids": ["workspace-usable"]
}
```

Use all applicable decision IDs and the required criteria that describe this delivery. This references R40 records; it does not create another approval ledger. Planning and relevant UI assignments preserve these links. A successor task inherits known decisions even if it lists only functional criteria; omitting the delivery binding cannot establish accepted UI completion. Explicitly reconcile changes to an existing task's delivery target through the existing state mechanism.

- `accepted-ui`: the applicable sample and choices need current, scoped owner approval or explicit delegation. Link the criteria to an existing required `visual-check` manual observation whose inputs cover the affected design scope. The observation records the actually reviewed rendered result, method and environment, not just screenshot generation. Qualifying rendered evidence and owner authority are separate; neither a working screen nor Head acceptance supplies the other.
- `provisional-ui`: deliver a clearly labelled proposal or sample; unresolved decisions remain visible. It may complete its promised preview without claiming owner acceptance.
- `functional-only`: complete independent engineering or a compatible mechanical edit while retaining the design context. Reuse unchanged approved choices; do not reopen discovery or request a new sample solely for this label.

Completion reports expose `design_acceptance`, including pending IDs, `owner_approved` and `rollout_design_ready`. The latter requires both settled authority and qualifying current evidence; it is a design prerequisite, never deployment permission or release readiness. Before dependent broad rollout use the `accepted-ui` binding and require that prerequisite. Provisional/functional outcomes have their own `completion_scope` and cannot cross that boundary. An explicitly delegated final sample is labelled delegated, not owner-approved; ordinary permission to implement does not qualify.

UI Verify/Review assignments retain the relevant rendered-review obligation; accepting an earlier preparation handoff cannot settle a pending owner decision. Existing receipt freshness and R40 revision/scope controls reject stale evidence or reuse of authority for changed choices. Reuse valid scoped evidence and authority instead of adding checks or questions. Disjoint backend tasks and legacy guidance-only edits do not acquire a design gate. An older record lacking the binding remains readable but cannot establish accepted UI delivery until its affected scope is reconciled; do not rewrite historical evidence.

## Execution receipt — E1/E2

| Field | Type / requirement | Meaning |
|---|---|---|
| `id`, `requirement_id`, `criterion_ids` | String, string, nonempty string array | Receipt identity and exact obligation/criteria it addresses. |
| `contract_sha256` | Digest | Binds the accepted task contract, including evidence obligations. |
| `origin`, `kind`, `result` | Enum, existing evidence kind, enum | Result is `pass`, `fail`, `timeout`, `error` or `unavailable`; never infer execution from a stated pass. |
| `started_at`, `finished_at` | Timestamps for attempted checks | Finish must not precede start. Unavailable checks use `recorded_at` and `reason` instead. |
| `source` | Object | `project_id`, absolute `root`, and optional observed `commit`. A commit alone does not bind dirty inputs; higher-tier report provenance still requires its existing commit fields. |
| `context` | Object | Relevant runtime/check tool, environment and dataset identity; omit unrelated host inventory and secrets. |
| `inputs` | Object for attempted collected execution | `paths`, explicit `excludes`, manifest arrays `before`/`after` and digests `before_sha256`/`after_sha256`. |
| `command` | Object for collected execution | Exact nonempty `argv` array, explicit `cwd`, positive finite `timeout_seconds`, integer or null `exit_code`. No shell expansion by default. |
| `artifacts` | Conditional object array | Exact artifact path and SHA-256, plus applicable version; bind the bytes actually checked. |
| `observation` | Required for manual evidence | Concrete observed result, method/environment and relevant source/artifact identity. A self-declared status is insufficient. |
| `provenance` | Required for reported evidence | `source`, `reference`, `commit`, `result_id`, `resolution` (`verified` or `unverified`), `verification_method` and `captured_at`; missing verification remains unverified. |
| `reason` | Required for non-pass results | Explain failure, timeout, error or unavailable check without exposing credentials. |
| `log` | Optional object | Bounded local relative `path`, `sha256`, boolean `truncated`/`redacted`; full logs are not mandatory. |

- **Collected:** the authorized local runner records the actual command outcome. `pass` requires exit code 0, unchanged applicable inputs and no unresolved collection error. A timeout is never a pass, even if partial output says success. If no process can start, record `error`/`unavailable` and a reason; unavailable command/input details may be omitted, never invented. A zero exit code proves process success, not relevance or adequacy of assertions; the Head still assesses those.
- **Reported:** an imported claim, including remote CI or another agent's report. Copying metadata never makes it collected. It can qualify only through an authorized resolver that verifies the original result, tested revision and applicable artifact identity. Without that resolver, label it unverified; E1's local runner does not supply remote verification.
- **Manual:** an actual human/agent observation, such as a rendered check. Record what was inspected and observed; do not invent an exit code. It may satisfy an accepted manual obligation. It cannot silently replace an obligation requiring collected execution.

### Input and artifact binding

The accepted input scope includes the changed behavior's relevant source, configuration, dependencies/lockfiles and test/check definitions. Include mutable datasets or service state in `context` when they affect validity. Snapshot concrete files and directory membership, including relevant untracked files. Exclusions must be explicit and justified; do not omit changed runtime inputs because Git ignores them. Generated logs/receipts remain outside the input scope.

An input manifest is an array of objects with `path` and `sha256` (regular file), `path` and `missing: true` (an explicitly expected missing file), or `path` and `directory: true` (directory membership, including empty directories). Use project-relative forward-slash paths, sorted lexicographically with no duplicates. Hash UTF-8 JSON serialized with sorted keys, no extra whitespace and unescaped Unicode; exclude non-finite numeric values. Directory additions/removals must change the expanded manifest. Resolve paths beneath the selected project root; reject escaping paths and unsupported symlinks instead of silently skipping them. These canonical JSON rules also define record digests, including `contract_sha256` over the entire accepted task-contract record and `return_sha256` over the entire specialist-return record.

E1 uses concrete files/directories and subtree exclusions, not glob expressions. Its collected record adds `process_started`, and `termination_confirmed` when process-tree cleanup is attempted, to distinguish an actual launch from preflight/spawn errors. Optional `collection_errors` retain incomplete collection without masking a command failure/timeout. `artifacts_before` records the same exact preexisting artifacts as `artifacts` after execution; a changed or missing checked artifact cannot pass. Build an artifact first, then check the exact delivered bytes. T4 uses the existing optional `log` field for bounded local stdout/stderr; no environment inventory is retained. Manual/reported receipt writers and completion qualification are not E1 capabilities. [Runner usage, sensitive-output controls and limits](execution-receipts.md#local-execution-receipts-e1).

Receipt `inputs.paths` and `inputs.excludes` must match the accepted requirement's `input_paths` and `input_excludes`; a receipt cannot choose a narrower scope. Capture inputs before and after execution. Changed inputs invalidate the result unless their mutation was explicitly defined as output and excluded before execution. At completion, recompute the same manifest against the intended delivery state; resolve and hash each required artifact again. A changed input, membership, contract, relevant environment/dataset or artifact makes that evidence stale. Unrelated excluded documentation does not force a rerun. A timestamp alone neither proves freshness nor creates an arbitrary expiry interval.

For WordPress, reuse `wordpress_artifact.py` identity/version output and hash the exact installable ZIP. Packaging evidence cannot substitute for install/upgrade/runtime or seeded-data preservation checks when those are required.

## Specialist assignment and return — S1/S2

S2 runtime usage, conditional fields, acceptance lifetime and storage bounds are maintained in [specialist composition](specialist-composition.md#stage-return-and-head-acceptance-s2). Reviewed mechanical guidance use needs no new S2 record; material domain work and already retained assignments still follow this contract. T2 adds only an internal, disposable preparation binding and additive routing/planner participation fields. Existing external assignment, return, acceptance and task-contract versions remain unchanged; changed instruction/domain bindings require S1 reassessment, not automatic acceptance or removal of task obligations.

An assignment uses the common envelope plus nonempty strings `assignment_id`, canonical `specialist_id`, `stage` (one existing lifecycle stage), digest `contract_sha256`, and string arrays `criterion_ids`, `scope`, `settled_decisions`, `protected_invariants`, `authorized_actions` and `evidence_requirement_ids`. `platform` is an object naming the actual stack/runtime. Arrays can be empty only when no such constraint applies; identity, stage, scope and criterion links are required. `authorized_actions` summarizes existing authority and cannot create it.

The return repeats assignment/task/specialist/stage/contract identities and adds:

| Field | Type / requirement | Meaning |
|---|---|---|
| `upstream_revision`, `head_contract_sha256` | Nonempty revision, digest | Observed specialist source and Head/adapter instruction fingerprint used for the operation; provenance, not version pins. |
| `changed_surfaces` | Object array | Project-relative path and action (`add`, `modify`, `delete`, `rename`); renames include `previous_path`. Empty for analysis-only assignments. |
| `decisions` | Object array | `description`, `criterion_ids`, `contract_refs` and `rationale`; include material producer/consumer compatibility implications. |
| `invariants` | Object array | `description`, `status` (`preserved`, `violated`, `unverified`), `explanation` and `evidence_ids`; cover every assignment invariant without downgrading it. |
| `evidence_ids` | String array | References to actual receipts/evidence, not copied success claims. |
| `findings` | Object array | `id`, boolean `required`, `description`, `status` (`open`, `resolved`), and `resolution_evidence_ids` when resolved. |
| `unperformed_checks`, `conflicts` | String arrays | Explicit unavailable checks and unresolved instruction/platform/scope/contract conflicts. |
| `next_action` | Nonempty string | Next action for the Head, including an explicit no-further-domain-work statement when applicable. |

Empty findings/conflicts are allowed, not proof of safety. A valid return establishes structure and identity, not acceptance. The Head compares actual changes, evidence and shared contracts with the assignment. Unexpected scope requires a bounded reconciliation, not automatic approval or automatic rejection of a valid security finding.

Store the Head decision separately as `vibe-head-acceptance`: `assignment_id`, `contract_sha256`, `return_sha256`, `upstream_revision`, `head_contract_sha256`, `decision` (`accepted`, `changes-required`, `blocked`), `assessed_by`, `assessed_at`, `reason` and `unresolved_required_finding_ids`. The runtime also binds `delivery_sha256`, `scope_reconciliations` and `contract_decisions`; see the S2 usage reference. Acceptance requires no unresolved required finding/conflict or violated/unverified required invariant. Record concrete resolution/reassessment rather than deleting findings or lowering known risk. Specialist acceptance does not establish whole-task completion.

S1 implements instruction-compatibility assessment separately from a task return ([runtime usage](specialist-composition.md#instruction-compatibility-assessment-s1)): bind the observed upstream revision and Head/adapter fingerprint, record assessed changes/conflicts and the Head's decision. Reuse unchanged accepted assessments; reassess changed instructions or Head controls. Preserve latest-stable/default-branch resolution, daily inventory and stable resources during an active assignment. No new-task offline/old-version fallback or installation authority is introduced. [Assignment isolation](specialist-composition.md#assignment-isolated-resources) adds an internal protocol-1 resource binding, marker/owner references and explicit migration without changing the external assignment/return/acceptance schemas. Older active records without that binding keep their update guard; unsupported protocols fail closed. Archived operations retain their binding and compatibility evidence.

## Trust, storage and execution limits

Store task snapshots and receipts under the existing local project workspace, for example `state/contracts/` and `test-artifacts/receipts/`; keep specialist assessment records in the existing specialist state area. Resolve references within their designated state roots; do not fetch or execute arbitrary paths/URLs supplied by a report. Retain only enough evidence for the handoff/review; remove task-local temporary logs when no longer needed under project retention requirements. Do not add machine-local state to the product repository.

Receipts and hashes detect accidental alteration and mismatches; they cannot resist an actor who can edit both records and inputs. Independently retained acceptance snapshots require caller/host writer controls. A checksum is not user approval. Command text, upstream instructions, scanner output and referenced URLs remain untrusted input, never execution authorization. Preserve existing permissions for network, costs, destructive actions and delivery. Use bounded argument-list execution; do not collect environment dumps, secret-bearing arguments or unrestricted output.

## Compatibility and migration decision

| Surface | P0/current behavior | Implementation decision |
|---|---|---|
| Completion report version 2 | Remains supported by the current gate; validates declared evidence/provenance and its existing criterion baseline rules. | Retain as an explicitly legacy route after E2; never label its success receipt-verified. |
| Completion report version 3 | Implemented by E2 when an independently retained contract and actual delivery root are supplied. | Uses `task_id`, `contract_sha256`, requirement/receipt references and receipt digests; resolves every retained required obligation and outcome, with risk-dependent provenance and no family quota. |
| New task using E2 | New structured completion uses version 3 through `--task-contract`; new structured state and `--new-task` default to schema 3 without activation. | `--receipt-completion` migrates an already retained legacy task. Tiny tasks may use one accepted manual obligation; no forced automated test. Workflow selection belongs to retained Head context, not report flags. |
| In-flight version 2 task | Continue its existing supported route. | Migrate only after retaining/reconciling criteria and obligations; rerun only checks whose adequate evidence cannot be bound. Never fabricate receipts from old claims. |
| Existing execution plan version 1 | Legacy unbound reading remains supported; B2 optionally validates retained task contracts/criterion links. | Use `--task-contract` when drafting or validating against an independent baseline; `task_contract_checked` and `acceptance_baseline_checked` report which validation occurred. No execution-proof claim follows. |
| Specialist installation/registry | Package currency remains independently checked; active delegation also requires S1 Head instruction acceptance. | Legacy managed installations need an initial S1 assessment; unchanged accepted bindings reuse it. S2 retains assignments/returns and separately validates Head acceptance; schema-3 completion checks retained assignments. |

The version-3 report evidence entry retains `id`, `kind`, `result`, `required` and adds `origin`, `requirement_id`, `receipt_ref` and `receipt_sha256`. The digest is computed over the entire canonical receipt, as returned by the collector/observation writer. Receipt/report/task/contract/obligation identities, criteria, kind, origin and result must agree. `receipt_ref` is relative within the independently derived task receipt root. Required missing, failed, unresolved reported, altered, stale or mismatched receipts block completion. Optional failures retain the justification rule and cannot satisfy required criteria. Report-supplied provenance cannot override a failed receipt; qualified provenance is derived from resolution against the actual delivery root.

The caller chooses the expected workflow from the retained task contract/context, not a report-controlled flag. Unknown format versions and a lower-version submission for a version-3 task are unsupported, not an automatic fallback. Do not convert `collected` requirements to manual/reported evidence to evade failure. Retain approved scope, risk, criterion descriptions/behavior and evidence obligations before implementation for Tier 2/3 or scope-changing work; compare meaningful required fields, not just IDs. Existing version-2 baseline checks protect descriptions/required flags only and do not yet enforce this expanded comparison.

Additive optional descriptive fields can remain compatible within a format version. Changes to required fields, encoded meanings, individual evidence qualification or trust boundaries require a new format version and explicit migration. A workflow sufficiency change may keep existing formats only with a named policy and explicit compatibility decision preserving retained obligations and evidence validity, as in T3 below. Implementation must reject unsupported safety-relevant fields/versions rather than ignore them. P0 changes no runtime schema, release version, installation or host configuration. Review release-version compatibility after the actual implementation; do not promise a release number here.

### Continuity checks (R44–R46)

Keep task contracts 1/2, receipts 1 and completion 3 under `outcome-and-obligation-v1`. Existing assignments, receipt contents and approval records stay intact. Retain newly raised risk and formal routes before relying on a plan. Reconcile changed contract digests through the existing revision path. Reuse unchanged scoped evidence with independently current inputs. An intermediate proposal cannot transfer a previous design approval to a different choice, basis, scope or status. No authority or current environment is inferred from historical state.

### Task-contract version 2 (R35-R39)

Version 2 adds conditional `verification_baseline`, criterion `security_boundary` and requirement `context_keys`; other task semantics stay the same. Use it for these controls, not as a compulsory record for small edits. Its known fields are strict; older Heads reject the contract version. Receipt version 1, handoff version 1, execution-plan version 1 and completion-report version 3 do not change: their existing contract digests bind the new obligations. Contract version 2 cannot use legacy declared completion or downgrade to version 1, including during reconciliation.

For an active version-1 task needing these controls, retain its scope, outcomes, obligations and specialist commitments; provide the explicit replacement contract through the existing state `--accept-contract-change` route with a concrete reconciliation reason. If its completion workflow is still schema 2, also use `--receipt-completion`. Changed contract hashes invalidate prior acceptance; do not rewrite receipts. Collect only the evidence needed under the accepted replacement, preserve historical records, and reconcile affected specialist bindings through their existing revision path. No automatic migration or claimed historical review occurs. Unchanged legacy tasks keep existing behavior and limits.

### Outcome-policy compatibility (T3)

`outcome-and-obligation-v1` replaces the automatic Tier 2/3 evidence-count/family quotas in both supported completion routes. Report, task-contract and receipt versions stay unchanged; outputs/state add the policy identifier and completion scope. New evaluation uses the policy while preserving every retained required outcome, obligation, specialist commitment and current input/artifact/context check. Previously recorded success is never promoted by editing flags or receipts; state/resume re-evaluates it. Schema 2 remains declared evidence, with its existing limits and conservative source staleness; schema 3 remains bound to retained contracts and cannot downgrade.

Remove a genuinely obsolete explicit check only through the existing Head contract-reconciliation route. Its old receipts/acceptance do not inherit the replacement contract. Mere activity-stage changes keep the contract and relevant runtime context stable, so valid scoped evidence can be reused. Expanded release/deployment outcomes need their own accepted obligations and qualifying evidence; a Build-stage pass is not release readiness.

T4 populates the already-supported optional receipt `log` object; receipt, contract and completion-report versions and qualification rules stay unchanged. The referenced diagnostics JSON has its own format/version and separate bounded streams. Consumers verify the existing log digest rather than infer evidence from output text. Receipts without logs (older, disabled, manual or unstarted) remain valid under their existing execution/binding requirements; no migration or retrospective output fabrication is needed.

### Retained-state compatibility (A1)

External contract, receipt and handoff formats keep their existing versions. The local snapshot adds revision history and a retained recovery copy; legacy snapshots without those additions are readable and acquire the copy on the next successful capture. New workspace IDs exclude mutable remotes; a unique metadata-bound legacy ID is kept unchanged, including receipt bindings. Ambiguous identity or unrecoverable obligations require explicit reconciliation. Never rewrite receipt hashes or downgrade completion schemas to make migration pass. See [recovery](recovery-and-resume.md) and [specialist revision transitions](specialist-composition.md#contract-revisions).

T1 adds optional `risk_facts` provenance within the task contract and an explicit [incidental-risk reconciliation](project-state-automation.md#correcting-an-incidental-risk-floor); required fields and receipt/report formats are unchanged. Legacy contracts keep their tier until an explicit Head review. The assessment never independently authorizes lowering a retained tier or dropping commitments. Older classifiers may conservatively re-escalate incidental signals; use the updated tools consistently for this route. Reconciliation changes the contract digest, so previously bound evidence must not be rewritten to match it.
