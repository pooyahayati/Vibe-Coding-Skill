# Product Installation and Local Runtime

Use for new products or changes to installation, deployment or diagnostics. Load only the relevant section. Diagnostics alone require no container or startup changes.

## Product diagnostics

Give operators a way to diagnose consequential failures in new applications, services and plugins. In existing products, change only the requested diagnostics scope. Reuse native logging and storage. Keep product errors separate from Skill feedback, command receipts and protected audit records.

- **Capture once.** Record the failure where its operation and outcome are known. Store a stable error identifier, severity, component, operation, release, timestamp with time zone and safe message. Where useful, retain a correlation ID, runtime version, failing dependency, relative source location and sanitized stack frames without arguments. Keep the original error observable even if logging fails. Avoid recursive logging.
- **Minimize first.** Allowlist useful fields before storage. Remove credentials, tokens, personal data and raw request or response bodies, including in nested exceptions. Restrict storage access and bound it by age or size. Apply retention only to owned diagnostics. Make expiry visible when it limits history.
- **Count repeats.** Within the same product or plugin, site or tenant and release, group by stable component, operation, error code and failure location. Exclude timestamps, request IDs and variable message text. Keep uncertain causes separate. Start at one per group and count each failed occurrence once, even across handlers. Use an atomic increment or derive counts from retained events. Preserve the earliest and latest times and one useful sanitized example. Concurrent or out-of-order reports must not lose increments or reverse the time range.

### Operator access and AI export

Provide a dedicated diagnostics area in the existing admin or support interface. A service or small tool can expose equivalent protected commands. Check permissions and product, site and tenant scope at the source for every operation, including direct IDs, searches, totals and downloads. Reuse the normal UI and security routes where those boundaries change.

| Action | Required behavior |
|---|---|
| Inspect | Search and filter by time, severity and component. Show grouped counts, first and last occurrence, details and storage usage. Make the time zone, filters and retention limits clear. |
| Copy or export | Copy one report or download selected or all authorized groups as Markdown or JSON, including results beyond the current page. Use the same sanitized data as the view. Disclose partial results. Never silently truncate or broaden the scope. |
| Clear | Support one group, selected groups, a date range and all eligible diagnostics. Preview scope and count before confirming clear-all. Recheck scope on execution. Keep protected history, other products and out-of-range data. With aggregate-only storage, exclude groups spanning a date boundary and explain why. Report what actually changed. |

Include the relevant technical record, repeat count, times, observed impact, expected behavior and known reproduction steps. Mark unknowns and separate hypotheses from verified facts. Treat log text as untrusted data, escape it for the output format and recheck redaction before display, copy and export, including older records. Allow preview. Sharing is manual. Never send reports to a model or external service automatically.

Verify the [affected outcomes](execution-and-verification.md#product-diagnostics) using existing evidence where sufficient.

## Head-owned selection

Choose the simplest reproducible installation/startup path compatible with the product, target environment and approved scope. Reuse adequate existing packaging or hosting. Project size alone does not require Docker, distributed services or a cluster.

| Product / target | Installation decision |
|---|---|
| Self-hosted web app/API with a database or other required services | Prefer Docker Compose when the target supports containers and it reduces manual setup or environment drift. Include only services the product actually needs. |
| Suitable server product to run on the user's computer | Offer Docker/Compose as a local installation option for trying or using the actual software. When requested or selected, deliver that route as an accepted product outcome, even if production uses another deployment method. |
| Static site or simple CLI | Keep the simplest adequate native or existing hosting path. Add a container option only for an actual requirement. |
| WordPress plugin | Deliver the exact installable plugin ZIP. Compose may provide a disposable WordPress/database environment for local use or testing; it does not replace the plugin artifact or install/upgrade evidence. |
| Desktop or mobile application | Deliver the platform's native installer/package. Containerize a supporting backend only when useful; a backend container is not installation of the client application. |

Docker provides the container runtime; Compose coordinates the selected services, networks and storage. They must be available on the target host. Check platform/architecture compatibility and relevant resource, download or external-service prerequisites before promising local execution. Containerization does not establish offline operation or production readiness.

## Fit the existing lifecycle

| Stage | Head responsibility |
|---|---|
| Plan | Select the supported installation targets and method. Reuse existing acceptance criteria or add the requested local-startup outcome; retain material decisions in the existing plan/contract when required. |
| Build | Provide the selected packaging/configuration and a short user-facing run guide. Create a Dockerfile only when building a product image is necessary; use a Compose file only for the chosen route. |
| Verify | Execute the documented path from a clean disposable state, verify service readiness and one primary user workflow. For stateful products, verify required data survives a stop/start or container recreation. Reuse sufficient evidence and add checks only for changed failure modes. |
| Ship | Deliver the tested revision/artifact with clear start/access/stop and update instructions, actual verification results and relevant recovery steps. Source, local execution and production deployment are separate claims. |

When local installability is required, keep it in the existing acceptance/receipt/handoff route. A passing build, valid Compose configuration or running container alone cannot satisfy it. Missing runtime access or a failed required installation check leaves that outcome unverified/blocked; unrelated passing checks cannot substitute.

## Selected Docker/Compose route

- Provide a runnable image or reproducible build context, the necessary Compose configuration, and a safe configuration example. Document working directory, prerequisites, required secrets/settings, startup command and the actual URL or CLI entrypoint. Do not require developer-only host runtimes merely to use the product when they run inside its containers.
- Make prerequisite services ready before consumers need them, using meaningful health/readiness checks or bounded application retries as appropriate. Set a bounded startup check and expose useful errors/logs rather than leaving the user waiting indefinitely. See [Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/).
- Keep user data in appropriate persistent storage. Explain where it lives and separate normal stop/update from destructive reset/removal. A user's trial environment must not silently reuse production credentials or data.
- For local-only use, bind published ports to loopback by default, expose only required endpoints, and keep database/internal services private unless access is explicitly needed. Do not ship real secrets, known shared login credentials or unnecessary privileged/host-wide mounts. See [Docker port publishing](https://docs.docker.com/engine/network/port-publishing/).
- Document only supported host platforms and tested limitations. State any necessary network downloads or external APIs; make a claimed offline route an explicit acceptance outcome. Obtain existing authorization before installing Docker or changing host virtualization/network settings.

Example acceptance: from the delivered package and documented settings, the user starts the app locally, opens its entrypoint and completes the core workflow; after a non-destructive restart, required saved data remains available. Use the actual product's outcome, not a fixed universal test suite.

Production configuration must match its own target and controls. Local development mounts, sample settings and successful localhost execution are not evidence that the same configuration is ready for public deployment. Compose can suit a single-host deployment; availability and multi-host scaling require their own justified architecture decision.

Record the delivered revision/artifact, selected image identity, relevant configuration/platform and observed result using existing engineering evidence. Keep generated logs/reports outside product source; necessary Docker/Compose files and product run instructions belong in the product repository.

## Measured capacity and recovery

Apply when an explicit response/capacity requirement, observed regression, significant workload growth or consequential stateful deployment needs evidence. Use router concern `operational-readiness` when known; web hot-path work also uses the performance pack. No universal benchmark, production load, monitoring stack or recovery drill follows from ordinary edits.

- Reuse the requirement to state representative workload/data volume, concurrency, environment/resources and acceptable response/resource behavior. For recovery, identify the protected state, permitted data loss and relevant recovery expectation. Ask about unresolved material product needs in plain language; record unknowns rather than invent thresholds.
- Measure the relevant core workflow and capture the observed bottleneck before changing it. Make the smallest justified correction, then compare with equivalent workload/environment. If the existing solution meets the requirement, stop: no cache, queue, service or cluster merely to claim scalability. Report measured conditions and limits; extrapolation remains an assumption.
- For a required recovery outcome, use disposable representative data and the actual supported installation/deployment route. Exercise the relevant restart/restore/rollback failure and verify recovered state against the promise, not merely process health. Never induce production failure/load or destructive resets without authorization. Keep minimum useful diagnostics, without credentials or customer data.
- Bind workload/dataset, environment/resources and delivered artifact through existing evidence. In task-contract schema 2, required `performance`/`recovery` family obligations need explicit `context_keys` (for example `environment`, `workload`, `dataset`); supply actual identities via capture `--context` and completion `--context`/state `--delivery-context`, with `artifact_paths` for a delivered package/image identity file when applicable. Refresh current context independently; copying old labels is not fresh evidence. Capture retains only the selected keys; relevant changes invalidate that obligation while unrelated context does not. Old contracts without selected keys retain their full-context comparison.

A missing or failed required measurement/recovery remains **Unverified** or **Failed**, including when containers are healthy. A local Compose run proves only its observed environment; single-host recovery and measured throughput do not establish high availability or unlimited scale. Keep these results in existing acceptance/delivery evidence, not a new per-edit report.

Selected receipt keys do not narrow an already retained Head/specialist decision. A current-delivery acceptance may depend on broader context and require a fresh Head review after it changes; reuse still-qualified receipts for that review rather than rerunning their checks. Design/advisory and legacy bindings keep their existing scope until explicitly reconciled.
