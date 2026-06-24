---
name: vue-optimize
description: Analyzes Vue 3 component structure under client/src and reports performance and code-reuse optimization opportunities. Use when asked to review, audit, or optimize Vue components/views, or to find duplicated frontend logic.
---

# Vue Component Analysis

Produces a findings report on existing `.vue` files under `client/src/` — it does not edit code itself. Reuse fixes go through the `vue-expert` subagent per this project's CLAUDE.md ("ANY time you need to create or significantly modify a .vue file, you MUST delegate to vue-expert").

## Scope

Scan `client/src/views/*.vue`, `client/src/components/*.vue`, and `client/src/composables/*.js`. Note the project's established conventions before flagging anything against them:
- Options API style (`export default { name, setup() {...} }`), not `<script setup>`.
- Singleton composables (`useFilters`, `useI18n`) sharing module-level `ref()`s.
- Raw data in refs, derived data in computed properties.

## Performance checks

For each component, look for:

1. **`v-for` keys** — must use a stable unique field (`sku`, `order_id`, `month`), never the array `index`. This is a known project pitfall (see CLAUDE.md "Common Issues").
2. **Computed vs. method in templates** — any expensive filter/sort/reduce called directly in the template or inside a method bound to `v-for`/`v-if` should be a `computed()` instead, so it's cached between renders.
3. **Watchers doing redundant fetches** — a `watch()` that re-fetches on every dependency change when some changes don't actually affect the query (e.g. watching the whole filters object instead of the specific fields used).
4. **Unnecessary reactivity** — large static lookup tables or constants wrapped in `ref()`/`reactive()` when a plain JS object/array would do.
5. **Unkeyed or unconditioned heavy lists** — large tables rendered with no `v-show`/pagination/virtualization where the dataset could grow unbounded.
6. **Duplicate API calls** — multiple sibling components independently fetching the same endpoint on mount instead of sharing one composable/cache.
7. **Date parsing in render paths** — repeated `new Date(...)` / `.toLocaleDateString()` calls inside `v-for` loops on every re-render instead of memoized once via computed.

## Code-reuse checks

1. **Repeated template fragments** — near-identical markup blocks across views (e.g. a status badge, a stat-card grid, an items-dropdown `<details>` block) that should become a shared component or are already duplicated from an existing one (e.g. `Orders.vue`'s `.items-dropdown` pattern reused ad hoc instead of extracted).
2. **Repeated helper functions** — identical or near-identical functions (`formatDate`, `getOrderStatusClass`, `currencySymbol` computed) redefined per-component instead of pulled into a shared composable.
3. **Inline style duplication** — scoped `<style>` blocks repeating rules already defined globally in `App.vue` (stat-card, badge, table styles) instead of reusing the global classes.
4. **Filter/i18n wiring duplication** — components manually replicating logic that `useFilters()`/`useI18n()` already provide.

## Output format

Report findings grouped by file, each with: file path + line number, category (performance/reuse), a one-line description of the issue, and a concrete suggested fix. Rank findings by impact, highest first. Do not rewrite files as part of this skill — if the user wants fixes applied, hand significant `.vue` edits to the `vue-expert` subagent with the specific finding as the brief.
