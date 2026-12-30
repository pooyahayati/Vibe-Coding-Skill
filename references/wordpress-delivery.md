# WordPress Delivery Workflow

Apply the plugin requirements to new plugins, existing plugins, bug fixes and upgrades, including WooCommerce extensions. Read only the sections relevant to the change. Packaging and installation are delivery checks.

The goal is an installable plugin artifact with evidence from that exact artifact, not merely a source tree that appears correct.

For a selected local Docker/Compose option, apply `references/product-installation-and-runtime.md`: provide or reuse a suitable WordPress/database environment, install the exact plugin ZIP and exercise its requested behavior. Containers supply the environment; the plugin deliverable and install/upgrade requirements remain unchanged.

## Plugin requirements

**Minimum versions.** Put `Requires at least: 7.2` and `Requires PHP: 8.3` in the [main plugin header](https://developer.wordpress.org/plugins/plugin-basics/header-requirements/). Raise lower declarations even for maintenance releases. Respect stricter project minimums. Align the readme, dependency constraints, build and test environments. Confirm supported hosts before rollout and disclose the change to existing users. Hold deployment to an incompatible host. Never upgrade a customer's server implicitly.

Use the [WordPress 7.2 APIs](https://make.wordpress.org/core/2026/11/20/wordpress-7-2-field-guide/) and PHP 8.3 features that simplify the implementation. Avoid shims for older versions. Guard newer optional APIs so the declared minimum still works. Verify the affected behavior at the supported minimum before claiming compatibility. Only list versions actually tested under `Tested up to`.

**Requests and security.** Make both required acceptance criteria for affected runtime flows. Use the existing workflow check and evidence record. In a retained task contract bind the counts to the expected outcome and mark confirmed protection boundaries with `security_boundary: true`, a denial expectation and protected invariants. Reuse valid evidence for unchanged paths. A documentation-only edit needs no runtime exercise.

1. Before editing, choose a representative page load or action. Compare the previous build, or the same host page without the new feature, with the candidate using the same role, data, cache state and observation window. For a new flow, use an equivalent host operation and isolate the added work.
2. Set numeric limits per flow and category from the baseline, required behavior and project capacity before judging the result. Record baseline, candidate, delta and limit separately for browser requests (assets, REST, AJAX and retries), outbound HTTP attempts and database queries. Use a network trace and scoped server counters such as [HTTP API diagnostics](https://developer.wordpress.org/reference/hooks/http_api_debug/) and [query count deltas](https://developer.wordpress.org/reference/functions/get_num_queries/). Count all relevant server requests once. Keep credentials, bodies and raw SQL out of evidence.
3. Reject redundant requests, per-row fan-out, unbounded polling/retries, unexplained increases and exceeded limits. Explain necessary increases even under budget. Scope assets to their screens, batch or deduplicate work, bound timeouts and cache only across safe permission boundaries. Check an unrelated screen when global loading changes.
4. Apply the [security checks](#wordpress-security-specifics) to the same flow. Record the observed result. Missing measurements or security evidence leave the affected claim unverified and block release. A valid ZIP or a passing scanner alone cannot establish either outcome.

For example, one save that issues two identical AJAX writes fails even if the total request count is below budget. Verify that one action produces one intended change and that a denied attempt produces none.

## Stage contract

| Stage | Required result |
|---|---|
| Discovery | Decide whether the need is best met by existing configuration/capability, extending an existing plugin, or creating a new plugin. |
| Bootstrap | Confirm plugin slug/name, main plugin header, embedded version, minimum WordPress/PHP support, and required platform/plugin dependencies. |
| Implementation | Use public WordPress APIs/hooks, namespace/prefix plugin-owned symbols, and load assets only on relevant screens/requests. |
| Security | Mutations require authorization/capability checks plus request-intent protection when applicable; validate/sanitize input and escape output at the correct boundary. A nonce is not authorization. |
| Data/lifecycle | Fresh install, upgrade, deactivation, and uninstall behavior must match the documented data-retention policy. Deactivation and uninstall are different events. |
| UI | Verify actual behavior, internationalization, and RTL when the supported audience requires it. |
| WooCommerce | When relevant, use public CRUD/APIs and verify the affected HPOS and Cart/Checkout Blocks compatibility surfaces rather than assuming posts-based storage or classic checkout. |
| Delivery | Build one installable ZIP, verify its embedded version/shape, and run install/upgrade checks against that exact ZIP. |

## Product diagnostics

For new plugins or in-scope diagnostics work, apply the [shared rules](product-installation-and-runtime.md#product-diagnostics) in a plugin admin tab or a suitably restricted existing viewer. Reuse WooCommerce logging when available and adequate. Keep a distinct plugin source and site scope. Never expose or truncate a shared WordPress debug log. Use owned storage if the provider cannot isolate records safely.

Enforce appropriate capabilities and site scope server-side for listing, detail, copy, export and deletion, including REST/AJAX handlers. Protect state-changing requests against forgery. Scope queries by plugin and site even for bulk actions. Keep other plugins, multisite data and protected history intact. Reuse the [shared example](execution-and-verification.md#product-diagnostics) for the applicable installation.

## Prepared distribution source

Run project-specific build steps first. The packaging helper intentionally does not infer how a plugin builds JavaScript, CSS, Composer assets, generated files, or vendor dependencies.

Create a prepared distribution directory containing exactly the files intended for the plugin package, then package it:

```bash
python scripts/wordpress_artifact.py package \
  --source-root <prepared-plugin-dir> \
  --output <plugin.zip> \
  --slug <plugin-slug> \
  --json
```

The helper creates a deterministic ZIP with one top-level plugin directory and records the artifact SHA-256.

It rejects symlinks and malformed plugin package structure. The source must contain one root-level PHP main plugin file with `Plugin Name`, `Version` and both minimum versions in the [first 8 KiB](https://developer.wordpress.org/reference/functions/get_file_data/). Source inspection and ZIP verification reject missing, malformed or below-policy minimums.

## Artifact verification

Verify the exact artifact before installation:

```bash
python scripts/wordpress_artifact.py verify \
  --artifact <plugin.zip> \
  --expected-slug <plugin-slug> \
  --expected-version <release-version> \
  --json

python scripts/wordpress_artifact.py install-smoke \
  --artifact <plugin.zip> \
  --json
```

`install-smoke` safely extracts the ZIP into a temporary `wp-content/plugins/` shape and confirms the installed main plugin header/version. This is packaging evidence, not a substitute for a real WordPress runtime test.

## Real WordPress install and upgrade

For a delivery/release task, use a disposable or dedicated WordPress test environment and run the same artifact through WP-CLI:

```bash
python scripts/wordpress_artifact.py runtime-check \
  --artifact <plugin.zip> \
  --wordpress-root <wordpress-root> \
  --json
```

For an upgrade path, provide the previously released artifact:

```bash
python scripts/wordpress_artifact.py runtime-check \
  --previous-artifact <previous-release.zip> \
  --artifact <candidate-release.zip> \
  --wordpress-root <wordpress-root> \
  --json
```

The runtime check:

- checks WordPress and CLI PHP against the candidate's declared minimums before installing either ZIP. Check the web runtime separately if it differs from CLI PHP.
- installs/activates the exact ZIP path;
- confirms the installed version equals the ZIP header;
- for upgrades, accepts an older support floor only on the historical input ZIP and installs it before the candidate;
- deactivates/reactivates the plugin;
- records SHA-256 for the tested artifact(s).

The helper parses complete UTF-8 `stdout` for plugin lists and versions, separately from `stderr` diagnostics. Each command supports up to 1,048,576 decoded stdout characters; larger output fails explicitly before parsing. This is a parsing limit, not a subprocess memory quota. Nonzero exits, timeouts (180 seconds per command), malformed plugin JSON and empty/multiline version output fail the check. Warnings on stderr remain visible without corrupting valid stdout; warnings mixed into stdout are not silently stripped.

Step reports retain full supported `stdout`. The `stderr` field and legacy combined `output` are diagnostic tails of at most 4,000 characters, with `stderr_truncated` and `output_truncated` flags. Consumers must not parse the diagnostic `output` field as structured evidence.

Do not claim install/upgrade validation from source-only tests.

Before publishing, scan the final ZIP's extracted delivery tree with the [native Trivy release gate](security-and-dependencies.md#native-release-gate), retaining the ZIP hash in required evidence. Check shipped Composer dependencies with their native audit when relevant. Scanner success does not replace capability/nonce, input/output or protected-data checks.

The helper rejects ambiguous plugin inventory before installation. `install_kind` distinguishes `plugin-absent`, `reinstall`, `existing-installation` and `upgrade`. Only absence without a previous artifact sets `fresh_plugin_install_checked`. Existing options/tables may remain. `fresh_install_checked` and `data_freshness_verified` stay false until verified independently.

For `--previous-artifact` supply a different ZIP of the same slug with a strictly older version. The helper orders numeric dotted versions and common dev/alpha/beta/rc suffixes. Verify custom formats separately. Omit the option for a reinstall. `upgrade_checked` covers the previous-to-candidate installation sequence. Use a focused seeded-data check when stored data is at risk.

## Uninstall and retention

Uninstall may delete plugin-owned data and therefore must not be inferred from deactivation behavior.

The helper will exercise uninstall only when both flags are supplied:

```text
--exercise-uninstall --disposable-environment
```

This only verifies that uninstall completes in a disposable environment. Project-specific tests must separately verify the promised retention/deletion semantics for options, tables, uploads, scheduled events, and other owned data.

Never delete user data merely because a plugin is deactivated.

## WordPress security specifics

- Check capabilities and object/site scope on protected reads and writes, including AJAX. Specify a [REST permission callback](https://developer.wordpress.org/rest-api/extending-the-rest-api/adding-custom-endpoints/) for every route. Public access must be intentional. Protect cookie-authenticated mutations against forgery. A [nonce](https://developer.wordpress.org/apis/security/nonces/) cannot grant access.
- Validate and sanitize input, escape output for its context, and use platform APIs or prepared SQL. Restrict outbound destinations and use the [safe HTTP API](https://developer.wordpress.org/reference/functions/wp_safe_remote_get/) for user-influenced URLs. Keep secrets server-side.
- Rate-limit sensitive, expensive or abuse-prone operations server-side per appropriate actor and site. Bound repeated work even when requests are concurrent. Reuse existing platform controls when effective.
- Verify the permitted outcome and the relevant denied or malformed request. For rate-limited paths, check the boundary. Rejected requests must not disclose protected data, mutate business state or trigger downstream work.

## Plugin Check and runtime behavior

Use the official Plugin Check tool proportionately when release scope, WordPress.org compatibility, or the changed surface justifies it.

Plugin Check is standards/static evidence. It does not replace:

- installing the release ZIP;
- activating the feature;
- running the relevant user workflow;
- upgrade/lifecycle verification;
- project-specific security or data-integrity tests.

Record the Plugin Check version/result when it is used.

## WooCommerce delivery

When WooCommerce behavior is affected:

- declare/check supported WordPress and WooCommerce ranges;
- use public WooCommerce CRUD and extension APIs;
- test HPOS compatibility when order storage is involved;
- test Cart/Checkout Blocks only when the extension touches those surfaces;
- verify order/payment state transitions, retries, idempotency, and rollback/recovery according to risk.

Do not add WooCommerce compatibility ceremony to a plugin that does not use WooCommerce.

## Composer / Packagist fallback

The bundled dependency guard does not currently provide a Composer/Packagist adapter.

For PHP Composer dependencies, do not pretend the generic dependency guard verified them. Use native/official evidence first:

- inspect `composer.json` and the committed `composer.lock`;
- verify the package/version on Packagist or the package's official distribution/source;
- run `composer validate`;
- run `composer audit` for the locked dependency set when available;
- review license, provenance/source, maintenance, and necessity using the same risk principles as other dependencies.

Add a dedicated Packagist adapter only when the repeated workflow justifies maintaining it.

## Delivery evidence

A WordPress release is ready only when evidence appropriate to the change includes:

- artifact path and SHA-256;
- plugin slug and embedded version;
- declared and observed platform versions, request counts against limits and security outcomes for affected flows;
- package/install smoke result;
- real WordPress install result for delivery scope;
- upgrade result when upgrading an existing released plugin;
- relevant lifecycle/data-retention evidence;
- relevant feature/security/integration tests;
- WooCommerce compatibility evidence when applicable;
- Plugin Check evidence when justified.

The exact artifact tested should be the artifact delivered.
