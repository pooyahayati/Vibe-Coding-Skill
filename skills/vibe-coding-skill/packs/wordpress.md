# WordPress Capability Pack

## Activation
A WordPress plugin/header/API signal is present.

## Constraints
- For every new or existing plugin, including fixes and WooCommerce extensions, follow [plugin requirements](../references/wordpress-delivery.md#plugin-requirements). Require WordPress 7.2+ and PHP 8.3+ in the plugin header, dependencies and runtime. Surface any loss of older host support before rollout.
- Do not modify WordPress core.
- Use WordPress APIs and lifecycle hooks when they provide the required behavior.
- Prefix or namespace plugin-owned symbols and storage identifiers to avoid collisions.
- Preserve activation/deactivation/uninstall semantics and existing multisite behavior when relevant.
- For state-changing operations, combine authorization/capability checks with request-intent protection where applicable; sanitize/validate input and escape output at the proper boundary.
- Load admin/frontend assets only where needed.
- Treat coexistence with other plugins/themes as a normal operating condition, not an edge case.

## Risks
Hook priority/order conflicts, global namespace collisions, option/autoload growth, cron duplication, REST/AJAX authorization gaps, broad asset loading, database-query regressions, and incompatible assumptions about other plugins/themes.

## Integration points
Plugin ↔ WordPress lifecycle; plugin ↔ other plugins/themes.

## Required checks
For each affected plugin flow require security evidence and separate browser, outbound HTTP and database query counts against the baseline and project limits. Reject duplicate work and unjustified increases. Reuse unchanged evidence. Check activation/upgrade when touched and shared hooks or global UI for conflicts.

When the task includes plugin release/distribution, the delivered ZIP is the verification target: confirm package shape/version, install the exact artifact in WordPress, and verify the upgrade/lifecycle path when applicable.

## Avoid
Direct core edits, raw cURL when the WordPress HTTP API fits, unconditional site-wide assets/requests, unprepared SQL, and assuming another plugin/theme is always present.

## Deeper references
Read the relevant sections only. Packaging and installation checks apply to delivery. Use [product diagnostics](../references/wordpress-delivery.md#product-diagnostics) when in scope.

Official WordPress Plugin/Common APIs documentation remains authoritative for platform behavior. Specialist WordPress skills may add depth but are optional.
