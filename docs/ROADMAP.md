# Improvement Roadmap

Canonical progress tracker. Reviewed on 2026-12-30, Asia/Tehran. All documented improvement packages use one permanent sequence, starting at **R1**.

## Current position

| State | Position |
|---|---|
| Current phase | [R53](improvement-implementation-plan.md#r53) implemented for 1.9.6. |
| Delivery state | [WordPress plugin requirements](UPDATES.md#196--wordpress-plugin-requirements) follow R1–R52. [Release and checksum](https://github.com/pooyahayati/Vibe-Coding-Skill/releases/tag/v1.9.6). |
| Next action | Record future work in the [register](#roadmap-register). |
| Next unallocated ID | **R54** |

Previous cycle [R51–R52](improvement-implementation-plan.md#r51) shipped in [1.9.5](UPDATES.md#195--product-error-reports-and-repeat-counts) after [PR #122](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/122).

[R44–R48](improvement-implementation-plan.md#r44) shipped in [1.9.2](UPDATES.md#192--more-reliable-completion-and-recovery) after [PR #119](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/119) merged as `331574ac8e476e56b20e4732ec3d604a2d41901e`.

<a id="current-cycle-r40-r41"></a>

## Delivered cycle: R40-R41

| Priority | Package | Intended improvement | Status |
|---|---|---|---|
| 1 / High | [R40: Owner design-decision continuity](improvement-implementation-plan.md#r40) | Preserve proposal, scoped delegation and approval provenance across tasks; prevent implementation permission from silently settling visual choices. | **Complete** |
| 2 / High | [R41: Design acceptance bound to UI delivery](improvement-implementation-plan.md#r41) | Carry applicable specialist design-acceptance obligations into Head completion; functional checks alone cannot establish owner-approved design. | **Complete** |

Execution order is **R40 -> R41**; R41 depends on R40's decision provenance. Use existing contracts, project state and specialist acceptance. New or materially redesigned interfaces need only unresolved, consequential choices clarified; an unchanged approved design and small compatible edits do not trigger repeated questions or approvals. Independent engineering and explicitly provisional previews can continue while design acceptance is pending.

The [execution plan](improvement-implementation-plan.md#current-execution-boundaries) records this delivered cycle's scope, acceptance and verification.

### R40 local acceptance — 2026-11-14

- **Implemented:** Typed owner choices/sample decisions with source, scope and revision; automatic continuity through successor plans, captured state, UI assignments/returns and resume. Prior decision values are retained. Legacy context remains readable; implementation permission is not owner design authority.
- **Verified:** The affected behavior-contract module passed (13 tests); after final hardening, its two design cases and three selected handoff cases passed, including existing acceptance/revision compatibility. One extracted-package CLI case passed through successor planning, capture, handoff and resume. Structure, changed-document links, portable parity and all 16 existing deterministic policy scenarios passed; no model evaluation or full suite was run. Purity found no forbidden tracked/staged artifacts; its existing local-exclude configuration warning remains.
- **Limits:** Validation checks recorded provenance, not the authenticity of an owner's conversation or visual quality. This R40 evidence does not establish R41 acceptance; at that stage release and active installation remained 1.8.1.
- **Integration:** [PR #115](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/115) merged as `546ff26d747a424d4e20ad344c945aaebab10d91` after all selected PR checks passed, including the platform matrix. Selected checks also passed on merged main; automatic publication steps were skipped. Initial CI exposed sibling fixture imports that worked under discovery but failed under selected-module execution; the importing test modules were corrected and the affected cases passed in that execution mode before the successful CI run.

### R41 local acceptance — 2026-11-15

- **Implemented:** Existing task criteria bind applicable owner decisions to accepted UI, provisional UI or functional-only delivery. Accepted UI requires scoped authority and current rendered-review evidence; a Head-accepted preparation does not settle an owner decision. Known omitted/pending decisions cannot disappear behind functional success. Explicit delegation stays distinguishable from owner approval, and narrower completion is not design readiness for dependent rollout.
- **Verified:** The affected contract module, focused receipt/Head-handoff cases and adjacent legacy, evidence-reuse and security-state checks passed. The extracted-package successor-task path passed through plan, capture, handoff, resume and completion: missing/pending bindings blocked, matching authority passed. Structure, changed links, portable parity and all 16 existing deterministic policy scenarios passed. No full local suite, additional platform run, model evaluation or real-project mutation was used for R41.
- **Limits / delivery:** These synthetic cases prove recorded binding and evidence handling, not conversation authenticity or subjective visual quality. R41 merged in PR #116 and is released/installed as 1.9.0. Compatibility/migration and existing publication/security controls remain binding.

## Verified delivery: 1.9.0

- **Merge:** [PR #116](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/116), commit `24f989257f4eccbd5b3c4c98c7fe4242dfd1f264`; required full release baselines passed on this exact revision.
- **Publication:** [successful recovery attempt](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/43644242949/attempts/3) passed native Trivy on the final package and completed the matching draft. A failed native scanner execution and a draft-visibility interruption were retained; no tag was moved, asset replaced or control bypassed.
- **Package/install:** ZIP SHA-256 `bb77c4c7eac57ee333facb3c57bbafb4021934ad628a86dd6b0c4aa8fa18415c`; all 82 installed files match the published ZIP exactly. Managed installation selected v1.9.0 at the release commit, preserved the prior default outside discovery and passed offline installation without warnings. No live assignment or product data was changed.

## Verified maintenance delivery: 1.8.1

- **Fix:** [PR #112](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/112), merged as `2302346737646fc2b423b0e513fb6c40d044f0fd`, accepts path-bound native `repository` reports for filesystem scans while retaining image/report/finding controls. The original reproduction failed before the fix; nine focused release-gate regressions and a real Trivy 0.76.2 Git-checkout scan through the portable CLI passed afterward.
- **Release:** all six exact-revision hosted baselines passed, including [validation](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/43003269527) and the [four-platform matrix](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/43003269544). [Publication attempt 2](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/43003589544/attempts/2) completed the matching draft through bounded recovery after the initial identity-check interruption; native Trivy 0.76.2 scanned the final extracted package successfully. The tag was not moved and assets were not replaced.
- **Package and activation:** the published 82-file ZIP matches canonical release resources; SHA-256 `0bf80b054b808e883161e6a9897ad8c81e07351613c902953a766b8abd7f44db`. Managed installation selected v1.8.1 at that commit, all installed bytes match the ZIP, and offline installation plus fresh reloaded Head preflight passed without failures or warnings. The prior default is backed up outside discovery; no assignment was stopped or silently migrated.

<a id="current-cycle-r35-r39"></a>

## Delivered cycle: R35-R39

| Priority | Package | Intended improvement | Status |
|---|---|---|---|
| 1 | [R35: Verification integrity](improvement-implementation-plan.md#r35) | Detect weakened acceptance checks before a fresh passing receipt is used to claim completion. | **Complete** |
| 2 | [R36: Version-matched documentation](improvement-implementation-plan.md#r36) | Ground version-sensitive implementation in relevant sources; use Context7 preferentially with a valid fallback. | **Complete** |
| 3 | [R37: Security acceptance binding](improvement-implementation-plan.md#r37) | Turn a confirmed changed security boundary into retained, relevant acceptance/evidence obligations. | **Complete** |
| 4 | [R38: Reuse and structural growth](improvement-implementation-plan.md#r38) | Review the need for a new subsystem, runtime dependency or architectural boundary before adding maintenance cost. | **Complete** |
| 5 | [R39: Measured operational readiness](improvement-implementation-plan.md#r39) | Support performance, capacity and recovery claims with representative, scoped evidence. | **Complete** |

Historical execution order was **R35 -> R36 -> R37 -> R38 -> R39**. R37 builds on R35's evidence-integrity controls; the other ordering was primarily prioritization and integration sequencing. Acceptance of a package is not permission to exceed the user's authorized scope.

These packages address one reproduced control limitation (R35) and four evidenced coverage/execution gaps (R36-R39), not five proven product defects. No measured speed gain, product vulnerability or production-capacity result is claimed. Implementation steps, components and bounded verification belong in the [execution plan](improvement-implementation-plan.md#execution-and-validation-boundaries).

## Local acceptance evidence: R35-R39

| Package | Evidence and practical limit |
|---|---|
| R35 | Real captured failures remain blocked after an assertion is replaced by a passing no-op, including Git index-hidden changes; equivalent replacements require a current Head disposition. Extracted-package CLI and resume preserve the binding. CRLF-only checkout changes do not create false review requirements. This is integrity review, not proof of arbitrary assertion semantics. |
| R36 | Conditional routing adds only the version-matched reference and leaves the tiny route unchanged. Source/decision tracing covers incompatible-version rejection, unavailable-provider fallback and settled-evidence reuse. No provider adapter, host setup, paid call or live Context7 readiness claim. |
| R37 | Missing protective expectations and scanner-only coverage are rejected. A denial response that still mutates protected state fails actual execution/acceptance; the corrected implementation passes. Plan, security verification assignment and resume retain the obligation; advisory design remains lightweight. |
| R38 | Existing dependency/infrastructure diff signals and decision review reused. Bounded review traces: reuse an adequate existing exporter; permit a separate boundary for a demonstrated compatibility/isolation requirement; ordinary helper/copy changes need no alternatives record. Instruction review only; no new architecture detector or product refactoring. |
| R39 | Owned recovery fixture rejects wrong restored state and missing/changed required context; unrelated context retains the receipt. Required performance/recovery-family obligations in contract v2 require explicit relevant keys. Broader Head decisions retain their review scope and reuse qualified checks. No actual product load/capacity or production recovery claim. |

Validation: 105 checks from the selected behavior/routing/completion/portable suites passed; the two modules initially unavailable through package-style imports then passed all 48 checks with the existing test-helper path. The final extracted contract-v2 route and affected collector suite passed 15 checks. No blanket model evaluation, live provider calls or new test quota. Independent disposable-fixture review confirmed migration/resume, blocked downgrade, hidden-check protection and unchanged light routing; no unresolved material finding remained.

Structure, changed local links/anchors and portable mirror checks passed. Repository purity has no tracked/staged forbidden artifacts; the pre-existing optional local Git-exclude setup warning remains. The auxiliary skill-creator validator could not run because its PyYAML dependency is absent; the repository's own dependency-free structural validator passed. Graphify has no current graph, so impact analysis used source/import/caller and fixture tracing. At local implementation acceptance, hosted CI and publication had not yet run. The subsequent verified delivery is recorded below.

## Verified delivery: 1.8.0

- **Source and release:** [PR #110](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/110) merged as `8c9972710eb1c92093f643818822e47537b9a209`; stable [v1.8.0](https://github.com/pooyahayati/Vibe-Coding-Skill/releases/tag/v1.8.0) targets that exact commit. Release preparation also fixed the missing new-reference entry in the offline installation manifest; its existing regression and final CI passed.
- **Exact-commit hosted baseline:** [Validate Skill](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/41416456285), [Cross Platform Smoke](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/41416456379) (Linux Python 3.10/3.13, macOS and Windows), [Real World Repository Validation](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/41416456345), [Agent Skills Spec Compatibility](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/41416456297), [Tool Contract Tests](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/41416456311) and [WordPress Artifact Contract](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/41416456293) passed. No model evaluation/provider key was required.
- **Publication:** [Release workflow, successful recovery attempt](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/41416768256/attempts/2) enforced full readiness, built/checked the portable package and passed native Trivy's final-package secret scan. The initial attempt stopped after draft creation; bounded recovery completed the same matching draft without moving its tag or replacing assets.
- **Consumer artifact:** 82-file ZIP and checksum are published. ZIP SHA-256: `9661a87d9032ffd13522004d4781263f16aa8d5fd74d4b5f65105a50f05bb182`. Downloaded bytes match the checksum and the canonical release resources.
- **Local activation:** managed Head update selected v1.8.0 at the release commit; all 82 installed files match the published ZIP exactly. Offline installation and fresh reloaded Head preflight returned PASS without warnings/failures. Version 1.7.1 is retained as a backup outside skill discovery; no assignment was stopped or silently migrated. Existing task-contract v1 state remains supported under its documented limits.

<a id="current-cycle-r33-r34"></a>

R33-R34 are delivered history: accepted, merged in [PR #107](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/107), released in 1.7.1 and installed locally. Their specifications and evidence remain linked below.

## Roadmap register

The register counts documented implementation packages and approved follow-ups in their original execution order. Priority themes, audit findings, verification subtasks and release actions are not additional stages. The delivery column identifies the release record covering completion; it does not claim every package first appeared in that release.

Legacy aliases explain old conversations, PRs and technical references. In particular, the old 1.3.1-cycle R1-R4 are now **R11-R14**. Earlier baseline releases are context, not invented roadmap stages.

| ID | Legacy alias | Work / retained details | Status | Delivery / evidence |
|---|---|---|---|---|
| R1 | P0 | [Shared formats, trust limits and migration policy](archive/improvement-roadmap-through-1.4.0.md#r1) | **Complete** | `1.3.0` / [PR #62](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/62) |
| R2 | B1 | [Observable behavior contract](archive/improvement-roadmap-through-1.4.0.md#r2) | **Complete** | `1.3.0` / [PR #63](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/63) |
| R3 | B2 | [Behavior and acceptance propagation](archive/improvement-roadmap-through-1.4.0.md#r3) | **Complete** | `1.3.0` / [PR #64](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/64) |
| R4 | E1 | [Bounded execution-receipt collector](archive/improvement-roadmap-through-1.4.0.md#r4) | **Complete** | `1.3.0` / [PR #65](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/65) |
| R5 | E2 | [Receipt-backed completion validation](archive/improvement-roadmap-through-1.4.0.md#r5) | **Complete** | `1.3.0` / [PR #66](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/66) |
| R6 | S1 | [Specialist instruction compatibility](archive/improvement-roadmap-through-1.4.0.md#r6) | **Complete** | `1.3.0` / [PR #67](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/67) |
| R7 | S2 | [Specialist returns and Head acceptance](archive/improvement-roadmap-through-1.4.0.md#r7) | **Complete** | `1.3.0` / [PR #68](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/68) |
| R8 | I1 | [Portable workflow integration](archive/improvement-roadmap-through-1.4.0.md#r8) | **Complete** | `1.3.0` / [PR #72](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/72) |
| R9 | D1 | [User and maintainer guidance](archive/improvement-roadmap-through-1.4.0.md#r9) | **Complete** | `1.3.0` / [PR #73](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/73) |
| R10 | F1 (feedback) | [Skill feedback reporting](archive/improvement-roadmap-through-1.4.0.md#r10) | **Complete** | `1.3.0` / [PR #73](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/73) |
| R11 | R1 (1.3.1 cycle) | [Retained contract and completion controls](archive/improvement-roadmap-through-1.4.0.md#r11) | **Complete** | `1.3.1` / [PR #77](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/77) |
| R12 | R2 (1.3.1 cycle) | [Bounded platform discovery](archive/improvement-roadmap-through-1.4.0.md#r12) | **Complete** | `1.3.1` / [PR #78](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/78) |
| R13 | R3 (1.3.1 cycle) | [Consistent project-root ownership](archive/improvement-roadmap-through-1.4.0.md#r13) | **Complete** | `1.3.1` / [PR #79](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/79) |
| R14 | R4 (1.3.1 cycle) | [Accurate operational validation guidance](archive/improvement-roadmap-through-1.4.0.md#r14) | **Complete** | `1.3.1` / [PR #80](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/80) |
| R15 | Unnumbered 1.4.0 follow-up | [Native security and Trivy publication gate](archive/improvement-roadmap-through-1.4.0.md#r15) | **Complete** | `1.4.0` / [PR #85](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/85) |
| R16 | Unnumbered 1.4.0 follow-up | [Document/runtime and excluded-domain routing](archive/improvement-roadmap-through-1.4.0.md#r16) | **Complete** | `1.4.0` / [PR #85](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/85) |
| R17 | Unnumbered 1.4.0 follow-up | [Product installation and local runtime](archive/improvement-roadmap-through-1.4.0.md#r17) | **Complete** | `1.4.0` / [PR #85](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/85) |
| R18 | A1 | [Retained-state and contract continuity](archive/improvement-roadmap-through-1.5.0.md#r18) | **Complete** | `1.5.0` / [PR #90](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/90) |
| R19 | A2 | [Reliable routing and graph inputs](archive/improvement-roadmap-through-1.5.0.md#r19) | **Complete** | `1.5.0` / [PR #91](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/91) |
| R20 | A3 | [Version-bound dependency decisions](archive/improvement-roadmap-through-1.5.0.md#r20) | **Complete** | `1.5.0` / [PR #92](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/92) |
| R21 | A4 | [WordPress command output integrity](archive/improvement-roadmap-through-1.5.0.md#r21) | **Complete** | `1.5.0` / [PR #93](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/93) |
| R22 | A5 | [Stage-aware integration controls](archive/improvement-roadmap-through-1.5.0.md#r22) | **Complete** | `1.5.0` / [PR #94](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/94) |
| R23 | T1 | [Risk grounded in actual change](archive/improvement-roadmap-through-1.6.0.md#r23) | **Complete** | `1.6.0` / [PR #100](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/100) |
| R24 | T2 | [Lightweight specialist participation](archive/improvement-roadmap-through-1.6.0.md#r24) | **Complete** | `1.6.0` / [PR #100](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/100) |
| R25 | T3 | [Outcome- and stage-based verification](archive/improvement-roadmap-through-1.6.0.md#r25) | **Complete** | `1.6.0` / [PR #100](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/100) |
| R26 | T4 | [Bounded execution diagnostics](archive/improvement-roadmap-through-1.6.0.md#r26) | **Complete** | `1.6.0` / [PR #100](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/100) |
| R27 | T5 | [Change-aware CI and release checks](archive/improvement-roadmap-through-1.6.0.md#r27) | **Complete** | `1.6.0` / [PR #100](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/100) |
| R28 | H1 | [Same-contract specialist reassessment](archive/improvement-roadmap-through-1.6.1.md#r28) | **Complete** | `1.6.1` / [PR #102](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/102) |
| R29 | H2 | [Dynamic regression-test dependencies](archive/improvement-roadmap-through-1.6.1.md#r29) | **Complete** | `1.6.1` / [PR #102](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/102) |
| R30 | H3 | [Verified release recovery](archive/improvement-roadmap-through-1.6.1.md#r30) | **Complete** | `1.6.1` / [PR #102](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/102) |
| R31 | W1 (planning draft) | [Effect-based specialist participation](improvement-implementation-plan.md#r31) | **Complete** | `1.7.0` / [PR #104](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/104); scoped selection, extracted route and full hosted checks passed. |
| R32 | W2 (planning draft) | [Assignment-isolated skill updates](improvement-implementation-plan.md#r32) | **Complete** | `1.7.0` / [PR #104](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/104); two-project continuation/migration, retained history, interruption protection, cleanup and extracted-package checks passed. |
| R33 | None | [Consistent inspected specialist selection](improvement-implementation-plan.md#r33) | **Complete** | `1.7.1` / [PR #107](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/107); specialist/routing agreement, affected extracted-package route and full hosted checks passed. |
| R34 | None | [Bounded periodic specialist inventory](improvement-implementation-plan.md#r34) | **Complete** | `1.7.1` / [PR #107](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/107); bounded retry, required-selection failure, interrupted/legacy inventory, preparation reuse/invalidation and full hosted checks passed. |
| R35 | None | [Verification integrity and evidence protection](improvement-implementation-plan.md#r35) | **Complete** | `1.8.0` / [PR #110](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/110); weakened-check, equivalent-replacement and stale-review scenarios passed. |
| R36 | None | [Version-matched documentation with controlled Context7 retrieval](improvement-implementation-plan.md#r36) | **Complete** | `1.8.0` / [PR #110](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/110); conditional routing and official/local fallback checked; no live-provider claim. |
| R37 | None | [Security outcomes bound to change acceptance](improvement-implementation-plan.md#r37) | **Complete** | `1.8.0` / [PR #110](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/110); missing protection, scanner-only substitution, denial-with-mutation and retained resume checked. |
| R38 | None | [Evidence-based reuse and structural growth review](improvement-implementation-plan.md#r38) | **Complete** | `1.8.0` / [PR #110](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/110); existing decision/diff review extended; no new detector or runtime dependency. |
| R39 | None | [Measured performance, capacity and recovery](improvement-implementation-plan.md#r39) | **Complete** | `1.8.0` / [PR #110](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/110); operational conditions and scoped context binding checked; no product capacity claim. |
| R40 | None | [Owner design-decision continuity](improvement-implementation-plan.md#r40) | **Complete** | [PR #115](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/115), merge `546ff26d747a424d4e20ad344c945aaebab10d91`; verified source, unreleased. |
| R41 | None | [Design acceptance bound to UI delivery](improvement-implementation-plan.md#r41) | **Complete** | [PR #116](https://github.com/pooyahayati/Vibe-Coding-Skill/pull/116); released and installed as 1.9.0. |
| R42 | None | [Project README defaults and owner preferences](improvement-implementation-plan.md#r42) | **Implemented for 1.9.1** | [Product README guidance](../references/project-state-and-traceability.md#project-readme). |
| R43 | None | [Project document roles and path compatibility](improvement-implementation-plan.md#r43) | **Implemented for 1.9.1** | Extracted package passed mixed-layout bootstrap, routing, handoff, resume and conflict checks. [Document catalog](../references/project-documentation.md). |
| R44 | None | [Retained risk, assignments and scope](improvement-implementation-plan.md#r44) | **Complete** | Raised risk and missing assignments block stale contracts. Structured changes and both rename paths are checked. |
| R45 | None | [Receipt and scan outcomes](improvement-implementation-plan.md#r45) | **Complete** | Normalized completion status, per-criterion receipt coverage and Trivy exit codes checked. |
| R46 | None | [Design history and delivery context](improvement-implementation-plan.md#r46) | **Complete** | Tested intermediate proposals, cross-task history and scoped evidence with and without current inputs. |
| R47 | None | [WordPress installation claims](improvement-implementation-plan.md#r47) | **Complete** | Packaged ZIPs and simulated WP-CLI exercised upgrade, reinstall and invalid inventory. |
| R48 | None | [Evaluation fidelity](improvement-implementation-plan.md#r48) | **Complete** | 16 risk scenarios and 5 project cases matched their expected outcomes. Both approval directions checked. |
| R49 | None | [Decision ownership](improvement-implementation-plan.md#r49) | **Implemented in 1.9.3** | Retain unresolved questions and sourced answers. Hold dependent work and keep unrelated tasks available. |
| R50 | None | [Lean instructions](improvement-implementation-plan.md#r50) | **Implemented in 1.9.3** | Link definitive rules where they apply. Keep required controls, routing and the portable skill aligned. |
| R51 | None | [Safe product diagnostics and repeat counts](improvement-implementation-plan.md#r51) | **Implemented in 1.9.5** | Preparation and planning route the guidance. A disposable example grouped three out-of-order occurrences and separated other failures. |
| R52 | None | [Error management and AI export](improvement-implementation-plan.md#r52) | **Implemented in 1.9.5** | The same example checked sanitized copy and exports, denied access and isolated clearing. Each delivered product needs its own relevant evidence. |
| R53 | None | [WordPress plugin requirements](improvement-implementation-plan.md#r53) | **Implemented in 1.9.6** | Verified fixture installation and upgrade on WordPress 7.2 and PHP 8.3.35. Each plugin must supply its own request counts and security evidence. |

## Numbering policy

- Append the next integer after the highest allocated ID. Never restart at R1, change the prefix for a new cycle or reuse an allocated number.
- Retain completed, withdrawn or superseded entries with their actual state and evidence. A changed title, release or priority does not change the ID.
- Use the same ID in scope, dependencies, acceptance, progress updates and future PR descriptions. Historical Git commits, release/PR titles, finding IDs and runtime/schema/test identifiers stay unchanged; the legacy-alias column supplies the mapping.
- Keep current status only here. The implementation plan defines scope and acceptance; archives retain the original outcomes with normalized roadmap labels and compatible heading anchors.

## Scope and execution rules

- R51–R52 reuse product facilities and one representative failure scenario. Unrelated edits do not trigger a diagnostics retrofit or extra checks.
- Work on one package at a time. Record its branch/PR, relevant checks, acceptance, blocker and next action at meaningful transitions.
- Preserve Head authority, the sole UI/UX specialist, risk floors, required findings, scoped evidence freshness and current-source checks for new tasks.
- Reuse existing preparation caching, test selection and valid evidence. Add only meaningful missing regressions; no test-count target, coverage quota, model evaluation or new framework.
- During Build, run affected checks. Keep existing integration/publication gates, including native Trivy; do not repeat full suites after each edit.
- During implementation, synchronize changed canonical runtime resources with the portable mirror and check the affected extracted route. Planning-only edits do not change the runtime version or portable resources.
- **Complete** requires accepted behavior and merged implementation. Publication and local installation remain separate outcomes. Historical permissions do not authorize a new cycle.

## Deferred proposals

No general instruction rewrite, new workflow engine, routing cache, background service, testing quota or blanket multi-agent/model evaluation is allocated. R36 does not make Context7 installation or a paid account universal prerequisites. R37 retains native controls and Trivy as the only additional scanner. R38 does not authorize unrelated product refactoring. R39 permits only requirement-triggered operational evidence, not a universal monitoring stack or per-edit load test.

<a id="current-acceptance-evidence"></a>

## Retained local acceptance evidence: R33-R34

| Package | Verified locally |
|---|---|
| R33 | 98 existing specialist/routing tests passed, including the extended manager/router/planner agreement case for readable/missing source, changed effects and explicit selection. The affected extracted-package route passed, including the same manager-entry scenario and existing preparation reuse. Structure and portable mirror checks passed. |
| R34 | 58 specialist/handoff tests passed. Extended fixtures cover consecutive prepares, bounded/explicit inventory retry, a failed specialist becoming required, preserved last-success time, interrupted/reload/legacy records and valid required preparation despite unrelated warnings. The affected extracted-package route and all 16 existing deterministic policy scenarios passed. |

These are bounded mechanism checks, not model evaluation or a project-speed measurement. Integration, release and local activation evidence are recorded below.

## Verified delivery: 1.7.1

All release evidence below belongs to `74a57bc9397e41e919cc59d25b4dd6009676a9bd`; subsequent tracker-only commits do not change the immutable release target.

| Outcome | Evidence |
|---|---|
| Full hosted baseline | [Validate Skill](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/38913789737), [four platform jobs](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/38913789554), [repository validation](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/38913789852), [Skill specification](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/38913790531), [tool contracts](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/38913789736) and [WordPress artifact](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/38913789841) passed on the release commit. |
| Publication | [Release workflow, attempt 2](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/38914089657/attempts/2) passed readiness, native Trivy, extracted-package verification and publication. The first attempt stopped at publication after creating a draft; bounded recovery completed that draft without moving the tag or replacing assets. |
| Consumer package | Latest stable `v1.7.1` resolves to the release commit. Downloaded ZIP/checksum verified; all 81 files match canonical release resources, and the official installer's staged resources match the published package. ZIP SHA-256: `44651ab34e86d7d81be53a6b0c3a7c36f855e6578b288015c76b423ca9892ae5`. |
| Local activation | Managed Head update completed with backup/provenance and active-assignment protection. All 81 installed files match the downloaded ZIP; installed offline check and fresh Head preflight PASS, no failures or warnings. No unrelated specialist was updated and no real assignment was closed. |

## Retained local acceptance evidence: R31-R32

| Area | Verified result |
|---|---|
| R31 selection | 34 specialist tests and 64 context-routing tests passed, including preserved versus changed/unknown RTL/responsive effects, risk floors, explicit assignments and router/planner agreement. |
| R32 state and execution | 23 handoff tests passed. The added temporary-installation scenarios exercise old/new resources across two projects, actual retained-interpreter review/resume, explicit migration, findings/history, stale evidence, interrupted binding/migration, damaged resources and conservative cleanup. Relevant cases were rerun after final edits. |
| Recovery and package | Two existing recovery tests, three manifest/dependency-selection checks and two affected extracted-ZIP routes passed. Package construction included offline installation verification. Canonical runtime mirror: 79 files. |
| Policy and consistency | All 16 deterministic risk/policy scenarios passed; skill structure, local links, mirror and diff checks passed. Purity has no forbidden files; only the pre-existing optional local-exclude setup warning remains. |

These are local mechanism checks, not model evaluations or measurements of project speed. Implementation used temporary installations. Analysis used inspected source and existing tests; no new Graphify freshness claim is made. Hosted delivery and the authorized local update are verified separately below.

## Verified delivery: 1.7.0

All release evidence below belongs to `e556f0a1b41b43c6001d03739905001249be574d`; subsequent tracker-only commits do not change the immutable release target.

| Outcome | Evidence |
|---|---|
| Full hosted baseline | [Validate Skill](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/38901047295), [four platform jobs](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/38901047180), [repository validation](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/38901047358), [Skill specification](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/38901047429), [tool contracts](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/38901047396) and [WordPress artifact](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/38901047177) passed. Collected schema-2 readiness reports PASS with full scope. |
| Publication | [Release workflow, attempt 2](https://github.com/pooyahayati/Vibe-Coding-Skill/actions/runs/38901339748/attempts/2) passed readiness, native Trivy, extracted-package verification and publication. The first attempt stopped while rereading the new draft; the existing bounded recovery completed the same draft without changing its tag or replacing assets. |
| Consumer package | Published stable tag resolves to the release commit. Downloaded ZIP/checksum verified; all 81 files match canonical release resources. ZIP SHA-256: `7d362e60b897cdab14332e5b58459fbdc6d98fec3eaccd8fa1be8192e072e91b`. |
| Local activation | Managed Head update to `v1.7.0` completed with backup/provenance. Installed contents match the downloaded ZIP; installed offline check PASS, no failures or warnings. No unrelated specialist was updated and no real assignment was closed. |

## Retained planning evidence

Before implementation, the numbering-only change passed consecutive unique R1-R32 numbering and 195 local links/anchors. All 75 archival GitHub evidence references, 48 delivery-digest occurrences and 28 changed historical heading anchors were preserved. Its structure, purity and unchanged runtime mirror checks passed. Runtime implementation evidence is recorded separately above.

This is a maintained tracker, not an automatic monitor. See [contributor rules](CONTRIBUTING.md#roadmap-progress).
