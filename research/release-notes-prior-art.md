# Prior art for `release-notes` — drafting release notes from git history

**Research date / access date:** 2026-12-22. Every URL below was accessed on 2026-12-22 unless a publication date is given.

**Scope.** Prepares a new `release-notes` skill that turns a repository's git history (commits, tags, merged pull requests) into accurate, audience-appropriate release notes. It covers content standards and writing guidance, git and `gh` collection methods, tool behavior and limits, documented failure modes, skill-authoring and evaluation conventions, similar public skills, and a draft `SKILL.md`.

**Method.** 4 subagents: standards & outcomes; method & tooling; failure modes & skill design; prior art. Each was briefed for 6–12 searches plus opening pages; search counts were **not logged** by three of the four subagents (a process gap, see Gaps). The lead then opened 34 pages itself — including 7 candidate `SKILL.md` files — and checked 15 repositories' license, stars and last-push dates via the GitHub API on 2026-12-22. Local paths checked: this repo's `skills/`, `~/.agents/skills` (52 skills), `~/.config/opencode/skills` (20 skills); `~/.claude/skills` does not exist.

**Limits.** No candidate skill was executed, only read; no release-notes skill exists in the repo or installed locally. GitHub Docs pages show no last-updated dates. Findings from subagents that the lead did not re-open are labelled **(subagent)**. Sources that disagree are reported in §5 rather than resolved silently.

---

## 1. Summary

- **Worth building, as an editorial workflow over deterministic git facts.** Use git for the range and commit data, optionally `gh` for PR labels/titles, and write user-facing notes with the diff as the source of truth. Do not build another tagging/publishing pipeline.
- **No examined skill combines all three pieces**: deterministic fact collection, diff-level verification, and explicit per-entry honesty labels. The closest are `changelog-from-git` (script + rewrite), `changelog-writing` (editorial workflow + verification gate), `changelog-studio` (fact/notes split + citation lint), and `prepare-release` (net-diff reconciliation, AGPL).
- **Keep a Changelog 2.0.0 (published 2026-06-07) is the current convention**, not 1.1.0. It keeps six categories, says breaking changes belong inside `Changed`/`Removed` with an inline `**Breaking:**` marker, and insists “machines can draft, but humans curate.”
- **Conventions genuinely conflict** on tense, category order, separate breaking-change sections, and whether refactors are excluded. The skill must detect and follow the repo's existing convention first and use one stated default only when none exists.
- **Version bump**: SemVer 2.0.0 maps breaking → MAJOR, backward-compatible feature/deprecation → MINOR, backward-compatible fix → PATCH; pre-1.0 is policy-dependent. Suggest the bump with the commits that drove it; never apply it unasked.
- **`gh` has traps**: `gh release create` auto-creates a missing tag from the default branch and creates a release even with no new commits; `--verify-tag` and `--fail-on-no-commits` exist, and the latter does nothing on a first release.
- **Skill conventions**: `description` states what + when within 1,024 characters; `SKILL.md` under ~500 lines; gotchas and checklists are high-value; non-interactive commands only; trigger evals should include near-miss negatives.

---

## 2. Research setup

| Subagent | Area | Searches / opens | Verified by lead |
| --- | --- | --- | --- |
| S1 — Standards & outcomes | Keep a Changelog, SemVer, Conventional Commits, GitHub auto notes, release-please / semantic-release / git-cliff conventions, real-world examples | Briefed 6–12; count not logged; 30+ URLs listed | 11 of its sources re-opened; one error corrected (used Keep a Changelog 1.1.0; 2.0.0 is current) |
| S2 — Method & tooling | git ranges and formats, `gh` CLI, tool limitations, unreleased/version flow, breaking-change extraction, edge cases | Briefed 6–12; count not logged; 50+ URLs listed | 10 sources re-opened (Git docs, `gh` manuals, semantic-release, git-cliff) |
| S3 — Failure modes & skill design | Documented release-note mistakes, skill authoring, evaluation, SKILL.md format, CLI-wrapper pitfalls | Briefed 6–12; count not logged; 40+ URLs listed | 11 sources re-opened (Keep a Changelog 2.0.0, Common Changelog, GitLab, Kubernetes, agentskills.io pages, GDS, gh manual) |
| S4 — Prior art | Local + skills.sh + GitHub scan for similar skills; opened candidate `SKILL.md`/scripts | `npx skills find` + GitHub API lookups + web searches (2 hit HTTP 429, retried); 30 skill files listed as opened | 7 candidate `SKILL.md` files re-opened + GitHub API license/activity for 15 repos |
| Lead | Framing, verification, synthesis, this note, draft skill | 34 pages opened; 15 repo metadata lookups | — |

**Provenance.** Every claim marked `[High · verified]` and citing a page the lead opened was checked by the lead. Claims that rest only on a subagent's read are marked **(subagent)** where they appear. The routing proxy for `skill-research` itself is a separate note and not part of this research.

---

## 3. Findings by sub-question

### Q1. What content conventions govern changelogs and release notes?

**Answer.** Three different things are often conflated: version numbers (SemVer), a changelog file convention (Keep a Changelog, Common Changelog), and commit-message syntax (Conventional Commits). None is a universal release-notes format.

- `[High · verified]` **Keep a Changelog 2.0.0** (published 2026-06-07) defines a convention, not a formal standard. It prescribes six change types — `Added`, `Changed`, `Deprecated`, `Removed`, `Fixed`, `Security` — and says “There are only six types on purpose”; `Dependencies` are not a type and `Known issues` belong on the version or in the issue tracker. It requires `Unreleased` at the top, newest version first, `YYYY-MM-DD` dates, linkable versions/sections, and a note of which versioning scheme is used (not necessarily SemVer). Breaking changes usually go under `Changed` or `Removed`, marked inline with `**Breaking:**`, “rather than collecting breaks into a separate section,” stating what breaks, which interface the versioning scheme covers, and a short upgrade note or migration link. It separates changelog (the ongoing record) from release notes (a one-release announcement drawn from it). On automation: “machines can draft, but humans curate.”
  - Source: Keep a Changelog 2.0.0 — https://keepachangelog.com/en/2.0.0/ (published 2026-06-07) *(lead)*.
- `[High · verified]` **Keep a Changelog 1.1.0** is still reachable at `/en/1.1.0/` and was the version one subagent relied on; its core categories match 2.0.0, but 2.0.0 adds the breaking-change placement rule, the changelog-vs-release-notes section, and the AI/curation guidance. Cite 2.0.0 as current.
  - Source: Keep a Changelog 1.1.0 — https://keepachangelog.com/en/1.1.0/ *(lead)*.
- `[High · verified]` **Semantic Versioning 2.0.0** is normative for version numbers only (it defines no changelog sections). It requires a declared public API; MAJOR for backward-incompatible public-API changes, MINOR for backward-compatible functionality and *must* increment MINOR when public API functionality is deprecated, PATCH for backward-compatible bug fixes; releases are immutable; `0.y.z` is initial development where anything MAY change; deprecation means documenting it, shipping a minor release with the deprecation, and keeping at least one minor release before removal in a major. It says `v1.2.3` is a tag name, not a SemVer version.
  - Source: Semantic Versioning 2.0.0 — https://semver.org/ (no date shown) *(lead)*.
- `[High · verified]` **Conventional Commits 1.0.0** is normative for commit messages, not changelog prose. Format `<type>[optional scope]: <description>`; `feat` MUST mean a new feature and `fix` MUST mean a bug fix; other types are allowed but not mandated; breaking changes MUST be marked with `!` before the colon or a footer `BREAKING CHANGE: <description>` (uppercase; `BREAKING-CHANGE` synonymous). It maps `fix` → PATCH, `feat` → MINOR, and any breaking change → MAJOR. Revert behavior is explicitly left to tooling.
  - Source: Conventional Commits 1.0.0 — https://raw.githubusercontent.com/conventional-commits/conventionalcommits.org/master/content/v1.0.0/index.md (site fetch failed; spec source used; no date shown) *(lead)*.
- `[High · verified]` **GitHub auto-generated release notes** include “a list of merged pull requests, a list of contributors to the release, and a link to a full changelog,” and GitHub tells the user to “Check the generated notes to ensure they include all (and only) the information you want to include.” Categories come from PR labels/authors configured in `.github/release.yml`: options include `changelog.exclude.labels`, `exclude.authors`, `categories[].title`, `categories[].labels` (`*` is the catch-all for PRs that matched no earlier category), and per-category excludes. Official example categories: `Breaking Changes 🛠` (labels `Semver-Major`, `breaking-change`), `Exciting New Features 🎉` (`Semver-Minor`, `enhancement`), `Other Changes` (`*`). No GitHub documentation reviewed says it parses Conventional Commits.
  - Source: GitHub Docs, “Automatically generated release notes” — https://docs.github.com/en/repositories/releasing-projects-on-github/automatically-generated-release-notes (no date shown) *(lead)*.
- `[High · verified]` **Common Changelog** (MIT, style guide derived from Keep a Changelog) is stricter: four categories only (`Changed`, `Added`, `Removed`, `Fixed`), no `Unreleased`, imperative-mood change lines, references to commits/PRs/issues required or expected, authors after references, `**Breaking:**` prefix with breaking items listed first in their category, and `YYYY-MM-DD` dates. It excludes dotfile changes, dev-only dependency bumps, minor style changes and docs formatting; it says refactorings, supported-runtime changes, code using new language features, and previously undocumented docs must *not* be excluded. It calls Conventional Commits an antipattern for changelogs and warns against full automation.
  - Source: Common Changelog — https://common-changelog.org/ (undated) *(lead)*.
- `[High · verified]` **Organizational guides conflict with each other by design:**
  - Elastic: titles imperative present tense, max 80 characters; descriptions third-person present, max 600 characters; focus on user impact, not implementation; breaking changes always include `impact` and `action` fields (“Be prescriptive—tell users exactly what to do”); anti-patterns include vague titles, internal references, PR-style titles, unnecessary technical detail. — https://www.elastic.co/docs/contribute-docs/content-types/changelogs (undated) *(lead)*.
  - GDS Way (UK Government Digital Service): headings for breaking changes, new features, deprecated features, bug fixes; active voice addressed to users (“You can now…”, “You must change…”); avoid “We’ve fixed…”, passive voice, images, in-depth reasons; essential update guidance stays in the note rather than behind a link; after-code only. Last reviewed 2026-03-19; the page’s next review date (2026-09-19) had passed at access. — https://gds-way.digital.cabinet-office.gov.uk/manuals/release-notes.html *(lead)*.
  - GitLab: entries come from commits with a `Changelog` git trailer; required for database migrations, security fixes, user-facing changes, client-facing API changes, advanced-search migrations; excluded: fixes for regressions introduced and fixed in the same release, developer-facing changes (refactoring, tech debt, tests), experiments, docs-only MRs. Entries must make sense with zero context. — https://docs.gitlab.com/development/changelog/ (undated) *(lead)*.
  - Kubernetes: release notes required for user- or operator-visible changes; not for tests, build infrastructure, or fixes for unreleased bugs. A note needs an Added/Changed/Fixed/Removed/Deprecated indicator, an “Action required” indicator when relevant, the affected API/config/CLI name, and a docs link; write in past tense (“Added”, not “Add”). — https://raw.githubusercontent.com/kubernetes/community/master/contributors/guide/release-notes.md (undated) *(lead)*.
- `[High · verified — examples, subagent-opened]` Real-world formats differ by audience: Stripe's API changelog (date-based API versions, columns Title / Affected Products / Breaking change? / Category, breaking entries with “Why is this a breaking change?”, “Impact”, “Upgrade” per SDK); GitHub Changelog (continuous feed tagged Release / Improvement / Announcement / Retired); VS Code release notes (versioned pages with Release highlights, themed sections, deprecations, contributor thanks). — Sources: https://docs.stripe.com/changelog, https://github.blog/changelog/, https://code.visualstudio.com/updates (accessed 2026-12-22) *(subagent)*.

### Q2. How should breaking changes, deprecations and version bumps be handled?

**Answer.** Signals are only signals; the diff decides.

- `[High · verified]` **Detection signals:** `!` in the type/scope prefix and a `BREAKING CHANGE:` / `BREAKING-CHANGE:` footer (Conventional Commits 1.0.0); PR labels such as `breaking-change` / `Semver-Major` (GitHub docs example, customized via `.github/release.yml`); changes that remove or rename public APIs, flags, config keys, platforms, or change defaults (release-please, git-cliff, Common Changelog, Keep a Changelog 2.0.0).
- `[High · verified]` **Tool conventions differ on syntax:** release-please documents `feat!`, `fix!`, `refactor!` as major; semantic-release's default Angular convention docs say the `BREAKING CHANGE:` token “must be in the footer of the commit” (whether it also accepts `!` is not documented); git-cliff marks breaking commits from `!` or the footer and its default template emits `[**breaking**]`. — Sources: release-please README, semantic-release intro, git-cliff config (all *(lead)*).
- `[High · verified]` **Version bump mapping:** SemVer 2.0.0 rules above; release-please default: “Breaking changes bump the major version, features bump the minor version, bugfixes bump the patch version” (subagent-opened `docs/customizing.md`); git-cliff `--bump`: `fix:` → PATCH, `feat:` → MINOR, `scope!` → MAJOR; Conventional Commits FAQ: `fix` → PATCH, `feat` → MINOR, breaking → MAJOR. — Sources: https://raw.githubusercontent.com/googleapis/release-please/main/docs/customizing.md *(subagent)*; https://git-cliff.org/docs/usage/bump-version/ *(lead)*; Conventional Commits *(lead)*.
- `[High · verified]` **Pre-1.0 is policy-dependent:** SemVer says anything MAY change in `0.y.z`; release-please has `bump-minor-pre-major` / `bump-patch-for-minor-pre-major`; semantic-release's initial release defaults to `1.0.0` and does not support starting at `0.0.1`; git-cliff documents a zero-based versioning configuration. Do not assert one pre-1.0 rule. — Sources: semver.org; release-please `docs/manifest-releaser.md` *(subagent)*; semantic-release FAQ *(subagent)*; git-cliff bump docs *(lead)*.
- `[High · verified]` **Migration notes are human-authored.** No official docs for release-please, semantic-release, git-cliff, or GitHub auto notes describe deriving migration steps automatically from commits; semantic-release's shareable-config guide asks for “a migration section in your changelog with exact before/after examples,” and release-notes guidance (Elastic, GDS, Kubernetes) requires an explicit impact/action or “You must change…” statement. Tool docs warn that commit footers alone “are rarely enough” (changelog-from-git prior art) and that migration steps must be verified against the diff.
- `[High · verified]` **Deprecations:** announce in a release that removes nothing, name the replacement and the earliest version that removes it (Keep a Changelog 2.0.0; SemVer FAQ: document, ship a minor with the deprecation, keep at least one minor before removal in a major). Keep a Changelog 2.0.0 also says to always record deprecations, removals, and breaking changes.

### Q3. How do you collect the raw material reliably from git?

**Answer.** Use set-based ranges, pin the previous tag explicitly, choose consciously between `--first-parent` and `--no-merges`, and format fields machine-readably.

- `[High · verified]` `r1..r2` means commits reachable from `r2` excluding those reachable from `r1`. `--first-parent` follows only the first parent at merges (mainline view); `--no-merges` drops merge commits but still walks merged branches — they answer different questions. `--pretty=format:` accepts `%H`, `%h`, `%s`, `%b`, `%B`, `%an`, `%aI`, `%as`, etc.; `--reverse` reverses order. — Sources: gitrevisions and git-log manuals, https://git-scm.com/docs/gitrevisions and https://git-scm.com/docs/git-log (manual changes dated 2026-12-21, Git 2.98.0) *(lead)*.
- `[High · verified]` Tags must be listed explicitly: `git tag`, `git tag --merged <target>`, `--sort=-version:refname`; `git describe` shows only annotated tags by default, `--tags` includes lightweight tags, `--abbrev=0` shows only the closest tag. “Annotated tags are meant for release while lightweight tags are meant for private or temporary object labels.” `git merge-base --is-ancestor <a> <b>` exits 0 if true, 1 if not. — Sources: https://git-scm.com/docs/git-tag, https://git-scm.com/docs/git-describe, https://git-scm.com/docs/git-merge-base *(lead)*.
- `[High · verified]` Tag names are not SemVer: `v1.2.3` is a common tag name, the version is `1.2.3`; do not assume a `v` prefix. — semver.org FAQ *(lead)*.
- `[High · verified]` `gh release create`'s manual recommends `git fetch --tags origin` to bring a remotely created tag local; `git fetch --tags` can also bring unrelated tags, so filter with `--merged`.
- `[High · inference — composite recipe]` A canonical read-only collection recipe built only from documented primitives:
  ```bash
  git describe --tags --abbrev=0 <target>                       # closest reachable tag; add --match 'v*' only if tags use that prefix
  git tag --merged <target> --sort=-version:refname 'v*'         # candidate previous tags
  git merge-base --is-ancestor <prev-tag> <target>               # exit 0 = valid range start
  git log --first-parent --format='%H%x00%aI%x00%an%x00%s%x00%b%x00' <prev-tag>..<target>
  git log --no-merges    --format='%H%x00%aI%x00%an%x00%s%x00%b%x00' <prev-tag>..<target>
  git log --first-parent --reverse <target>                      # first release (no previous tag)
  ```
- `[High · verified]` **Edge cases documented:** first release has no range (`git log --reverse`); existing `gh release create` behavior on no new commits; detached HEAD / missing `gh` / missing tags appear as recurring edge cases in candidate skills (prior art); `git tag` re-tagging guidance says once published, use a new version name rather than force-moving the tag. — Sources: git-tag “On Re-tagging” *(lead)*; gh_release_create manual *(lead)*; `changelog-studio` *(lead)* and `github-release` **(subagent)**.

### Q4. What can `gh` add, and what are its traps?

**Answer.** `gh` adds PR titles, labels, bodies, linked issues and contributor data; it is optional and must be invoked with explicit non-interactive flags.

- `[High · verified]` `gh pr list` lists **open** PRs by default (`--state {open|closed|merged|all}` is required for merged PRs). `--search <query>` takes GitHub search syntax; the manual's own example finds a PR that introduced a commit: `gh pr list --search "<SHA>" --state merged`. `--json` supports `number`, `title`, `body`, `labels`, `author`, `mergedAt`, `mergeCommit`, `closingIssuesReferences`, `url`, and more; `--limit` defaults to 30. — Source: https://cli.github.com/manual/gh_pr_list *(lead)*.
- `[High · verified]` `gh release create` creates a missing tag automatically from the latest default branch unless `--verify-tag` is passed (or `--target` changes the source); it creates the release even if there are no new commits unless `--fail-on-no-commits` is passed — and that flag has no effect on a first release. Useful flags: `--generate-notes` (GitHub Release Notes API), `--notes-start-tag`, `--notes-file`, `--notes-from-tag`, `--draft`, `--prerelease`, `--title`, `--latest`. — Source: https://cli.github.com/manual/gh_release_create *(lead)*.
- `[High · verified]` `gh release view/edit/list/delete` exist for inspection and correction (`gh release edit <tag> --notes-file <file>`). *(subagent; create manual lead-opened)*
- `[High · verified]` Auth/precedence: `GH_TOKEN` / `GITHUB_TOKEN` avoid an auth prompt and take precedence over stored credentials; `GH_PROMPT_DISABLED` set to any value disables interactive prompting; `GH_PAGER` / `PAGER` control paging. In workflows set `GH_TOKEN`. — Sources: https://cli.github.com/manual/gh_help_environment *(lead)*; GitHub CLI auth docs *(subagent)*.
- `[High · verified — subagent]` Search/query limits from GitHub docs: REST search returns up to 1,000 results and is limited (authenticated 30 requests/minute); `gh pr list --search` is documented to use GitHub search syntax, but whether it calls REST or GraphQL search internally is not documented (so limits are a related platform limit, not proven for the CLI). Release creation requires push access / Contents write.
- `[Medium · inference]` Because `gh` shares the `git` remote, PR-to-commit matching is most reliable through `mergeCommit`, the trailing `(#N)` squash suffix, or `gh pr list --search "<SHA>" --state merged`. No single method is documented for all merge strategies.

### Q5. What do release-note automation tools do, and where do they stop?

**Answer.** All three commit-driven tools assume a commit convention and recommend squash merges; GitHub's built-in generator is PR/label-driven. None derives migration steps automatically.

| Tool | Input / convention | Bump signal | Documented limits |
| --- | --- | --- | --- |
| GitHub auto-generated notes | Merged PRs + labels in `.github/release.yml`; no commit parsing documented | No built-in SemVer detection; example maps labels `Semver-Major` / `breaking-change` to a Breaking Changes category | Default category names/labels undocumented; direct commits, first release, caps undocumented *(lead + subagent)* |
| release-please | Conventional Commits parsed from git history via GitHub API; release PR workflow | `fix:` patch, `feat:` minor, `!` major; pre-1.0 overrides | Squash “highly” recommended; `BEGIN_COMMIT_OVERRIDE` fails with plain merges; non-conventional commits are not releasable; no documented revert handling (open issue #296) *(lead + subagent)* |
| semantic-release | Commit messages, Angular convention by default; uses Git tags | `fix` patch, `feat` minor, `perf` patch, `BREAKING CHANGE:` footer major | Commits not matching the convention are ignored (including default squash messages); monorepos not officially supported; `0.0.1` initial version unsupported; force-push rewrites lose tags/notes; `!` recognition undocumented *(lead + subagent)* |
| git-cliff | Conventional Commits + regex parsers; optional remote PR metadata | `fix:` PATCH, `feat:` MINOR, `scope!` MAJOR; zero-based config | Default config filters unconventional commits; default output includes maintenance groups (Refactor, Styling, Testing, Misc) unless configured; remote metadata rate-limited (60 req/h unauthenticated per subagent) *(lead + subagent)* |

Sources: GitHub auto-notes docs *(lead)*; https://raw.githubusercontent.com/googleapis/release-please/main/README.md *(lead)*; https://semantic-release.org/intro/ and https://semantic-release.org/support/troubleshooting/ *(lead)*; https://raw.githubusercontent.com/orhun/git-cliff/main/config/cliff.toml and https://git-cliff.org/docs/usage/bump-version/ *(lead)*; remaining docs (release-please manifest/customizing/troubleshooting, semantic-release how-it-works/FAQ/monorepo, git-cliff GitHub integration) *(subagent)*.

### Q6. What does good writing look like, and what are the documented failure modes?

**Answer.** Failure modes are well documented; style rules are guidelines from conventions and organizations, not one standard.

- `[High · verified]` **Do not dump commits or PRs.** Keep a Changelog 2.0.0: “Do not use a list of commits as a changelog. It is full of noise: merge commits, unclear messages, internal changes.” Common Changelog's verbatim-copy antipattern: “Having no changelog would even be better.” GitHub's own step 9 tells the user to check generated notes contain “all (and only)” the intended information.
- `[High · verified]` **Curate in and out.** Keep a Changelog 2.0.0: `Internal`/`Housekeeping` changes “are rarely notable enough to list at all”; dependencies are not a type. Common Changelog: exclude dotfiles, dev-only dependencies, minor style, docs formatting; do not exclude refactors, supported-runtime changes, new language features, previously undocumented docs. GitLab: mandatory for DB migrations, security fixes, user-facing changes, client-facing API changes; excluded for same-release regression fixes, developer-facing refactors/tests, experiments, docs-only MRs. Kubernetes: required for user/operator-visible changes; not for tests, build infrastructure, fixes to unreleased bugs. — Sources as in Q1 *(lead)*.
- `[High · verified]` **Always record breaking changes, deprecations and removals; say what breaks and what to do.** Keep a Changelog 2.0.0: “If you do nothing else, always record deprecations, removals, and breaking changes”; announce deprecations before removal, name the removal version. Elastic requires `impact` + `action`, prescriptive steps, and flags implementation-focused entries, internal references, vague titles (“Bug fixes and performance improvements”), PR-style titles, and mixed verb forms as anti-patterns. GDS warns against deferring essential upgrade guidance to a link. Kubernetes requires an “Action required” indication.
- `[High · verified]` **Write for readers with no context.** GitLab's before/after pairs: “Strip out `nil`s in the Array of Commit Objects returned from `find_commits_by_message_with_elastic`” → “Fix 500 errors caused by Elasticsearch results referencing garbage-collected commits.” GitLab: “explain the change to a reader who has zero context.” Kubernetes: “Most often, users aren't familiar with the technical details of your PR.” GDS: address users directly; avoid “We've fixed…”, passive voice, team perspective.
- `[High · verified]` **Dates and links.** `YYYY-MM-DD` (Keep a Changelog 2.0.0, Common Changelog). References to commits/PRs/issues are expected by Common Changelog; Keep a Changelog 2.0.0 says link when helpful, prefer prose over bare `(#1234)` lists, note that PR numbers and `@handles` belong to one host; GitHub's compare/full-changelog link is standard. GDS: include the essential upgrade guidance itself, not only a link.
- `[High · verified]` **No invented facts.** Elastic, GDS, Kubernetes and Common Changelog all require specifics traceable to the change; prior-art skills explicitly guard against invented performance numbers (`changelog-writing`: “Delete the number rather than estimate it”; `changelog-studio`: lint rejects numbers not in cited commits).
- `[High · verified]` **Documented conflicts (see §5):** tense/person, category sets, separate breaking section vs inline marker, whether refactors are excluded, whether full automation is acceptable.
- `[High · verified]` **AI drafting rules from Keep a Changelog 2.0.0:** “machines can draft, but humans curate”; the brief it recommends giving a tool is: summarize notable user-facing changes, don't paste a git log, sort into the six types, explain the reason, mark breaking changes, delete what isn't worth reading, then have a person read it.

### Q7. What are the skill-authoring and evaluation conventions?

**Answer.** Portable skills follow the open Agent Skills layout; description drives triggering, the body stays under ~500 lines, and evaluation has two separate tracks (trigger accuracy and output quality).

- `[High · verified]` **Format (agentskills.io spec, dateModified 2026-08-04):** directory with required `SKILL.md`; optional `scripts/`, `references/`, `assets/`. Frontmatter: required `name` (1–64 chars, lowercase `a-z 0-9 -`, no leading/trailing hyphen, no `--`, must match parent directory) and `description` (1–1024 chars, what + when); optional `license`, `compatibility` (≤500 chars), `metadata`, `allowed-tools` (experimental). Body free-form, recommended sections step-by-step instructions, examples, edge cases. Progressive disclosure: metadata ~100 tokens; body <5,000 tokens recommended; `SKILL.md` under 500 lines; references one level deep. — https://agentskills.io/specification *(lead)*.
- `[High · verified]` **Best practices (dateModified 2026-04-22):** “Add what the agent lacks, omit what it knows”; moderate detail; tell the agent when to load each reference file; gotchas sections are “the highest-value content in many skills”; templates for output format; checklists, validation loops, plan-validate-execute; defaults with an escape hatch, not menus. — https://agentskills.io/skill-creation/best-practices *(lead)*.
- `[High · verified]` **Triggering (dateModified 2026-04-22):** description is the primary trigger mechanism (what + when, specific keywords; imperative phrasing and slightly pushy is recommended); build ~20 queries (8–10 should-trigger, 8–10 should-not-trigger, near-miss negatives), run each 3×, threshold 0.5, train/validation split ~60/40, about 5 iterations, then verify on 5–10 fresh queries. — https://agentskills.io/skill-creation/optimizing-descriptions *(lead)*.
- `[High · verified]` **Scripts and commands (dateModified 2026-02-27):** agents run in non-interactive shells — a script that blocks on input hangs; accept input via flags/env/stdin, provide `--help`, helpful errors, structured stdout, diagnostics on stderr, idempotency, dry-run for stateful operations, meaningful exit codes, bounded output (harnesses truncate around 10–30K characters). Use one-off commands for simple tool invocation; move complex logic into tested scripts. — https://agentskills.io/skill-creation/using-scripts *(lead)*.
- `[High · verified]` **Evaluation method (subagent-opened):** separate trigger accuracy from output quality; run with-skill vs without-skill (or previous snapshot) in a clean context; write 2–3 output cases then assertions with evidence; mechanical checks by script; iterate. Claude Code docs (2026-12-21) describe a no-plugin baseline and fresh sessions; Anthropic's best-practices page says “not currently a built-in way to run these evaluations,” which is stale relative to newer skill-creator/plugin-eval tooling. OpenAI's docs describe 10–20 prompts across explicit/implicit/negative categories. — Sources: https://agentskills.io/skill-creation/evaluating-skills, https://code.claude.com/docs/en/skills, https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices, https://developers.openai.com/plugins/build/skills *(subagent)*.
- `[High · verified]` **Host differences (subagent-opened):** the open spec's six frontmatter fields are the portable set; Claude Code adds fields (`when_to_use`, `context`, `agent`, `hooks`, etc.) and combines `description` + `when_to_use` in a listing truncated at 1,536 characters; Codex CLI ≥ 0.176.0 omits skill descriptions from the initial model list by default (name matters — prefer task-named skills); OpenCode treats `name` as a display label and uses the path as ID. Claude API skills have no network access and no runtime package installation. — Sources: https://code.claude.com/docs/en/skills, https://learn.chatgpt.com/docs/build-skills, https://opencode.ai/docs/skills/, https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview *(subagent)*.
- `[High · verified]` **CLI wrapper pitfalls:** `gh` commands are interactive unless given flags; `GH_PROMPT_DISABLED` disables prompts; Git has `-P`/`--no-pager`, `GIT_PAGER=cat`, `GIT_TERMINAL_PROMPT=false`; avoid commands that open an editor in automated runs; a configured pager can hang a non-TTY shell (`[Medium · inference]` for the hang itself). — Sources: gh manual pages *(lead)*; https://git-scm.com/docs/git *(subagent)*; agentskills using-scripts *(lead)*.

---

## 4. Similar skills (prior art)

All rows were opened by the lead (`SKILL.md` read) unless marked **(subagent)**. License, stars and last push from GitHub API on 2026-12-22. Star counts are context, not quality proof.

| Name | URL (source) | Author | License | Last activity | What it does | What to borrow | Gap vs our idea | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **changelog-from-git** | https://github.com/milad-ahmd/agent-skills/blob/main/skills/changelog-from-git/SKILL.md | Milad Ahmadi | MIT | pushed 2026-12-18; 8★ | Stdlib Python `release_notes.py` (tag range resolution, Conventional Commits parsing, PR numbers, revert cancellation, dependabot collapse, contributor count, suggested bump, `--md`/`--json`) + editorial rules | Deterministic facts script + agent rewrites; suggested bump is explicitly “a suggestion, check it against what shipped”; warns when history is mostly non-conventional and says read commits/diffs; explicit list of unmarked-break signals | No diff reading or `gh` enrichment inside the script; no audience variants; no lint; small adoption | **Borrow heavily** (closest script core) |
| **changelog-writing** | https://github.com/samber/developer-relations-skills/blob/main/skills/changelog-writing/SKILL.md | Samuel Berthe | MIT | pushed 2026-12-02; 28★ | Editorial workflow: collect script → reduce to net diff → select consumer-observable changes → categorize → write per surface → verification gate; traceability table, exclusion list, open items | Traceability table + exclusion list + open items; breaking entry = what breaks / who it hits / what to do; “never decide from a filename”; “delete the number rather than estimate it”; verification gate | Version bump/tag/publish out of scope; 9–12 question interview; collector is raw bash dumps with no structured parse or semver suggestion; GitHub enrichment not scripted | **Borrow heavily** (editorial core) |
| **changelog-studio** | https://github.com/VinVirtual/changelog-studio/blob/main/SKILL.md | VinVirtual | MIT | pushed 2026-11-22; 0★ | Node 18+ CLI + skill: `collect` → `facts.json`; agent writes `notes.json` with per-bullet commit citations; `lint` rejects uncited bullets and numbers/PRs/people not in cited commits; `write` emits notes and CHANGELOG; media extras | Facts/notes split; machine-checkable citation + number lint; `omitted` list for uncovered commits; “a strong guard, not proof” | Media/reel/card scope creep; no version bump; no diff verification; 0★; word-overlap check is shallow | **Borrow the facts/notes split + lint idea** |
| **prepare-release** (Cherry Studio) | https://github.com/CherryHQ/cherry-studio/blob/main/.agents/skills/prepare-release/SKILL.md | Cherry Studio | AGPL-3.0 (repo) | pushed 2026-12-22; 54.7K★ | Repo-internal release prep: candidates from commits + `release-note` blocks, reconcile net changes against endpoint diff, bilingual notes, update files, branch, CI | Net-diff reconciliation (compare endpoint trees, group by user-visible outcome, drop changes introduced and undone in-cycle, verify each claim against final code or omit and report uncertainty); `release-note: NONE` opt-out | AGPL and repo-specific; assembled around their CI, manifests, validators; forbids PR links | **Borrow concepts only; do not copy text** |
| **release-notes-for-humans** | https://github.com/porada/domfiles/blob/master/skills/release-notes-for-humans/SKILL.md | porada | MIT | pushed 2026-12-21; 7★ | Evidence-inventory vs reader-facing notes split; detailed editorial rules; explicit-invocation only | Evidence-vs-reader split; epistemic precision (reserve “vulnerability” for validated findings; state evidence boundary); dependency policy (from its references, subagent) | No git workflow, scripts or version logic; heavy typographic style apparatus; references not fully re-opened by lead | **Borrow epistemic rules** |
| **release** (Plannotator) | https://github.com/backnotprop/plannotator/blob/main/.agents/skills/release/SKILL.md | backnotprop | Apache-2.0 | pushed 2026-12-22; 17.7K★ | Full repo release runbook; Phase 1 drafts notes with TL;DR, narrative feature sections, contributor credit, prior releases as style references, then build/sign/publish | TL;DR of 3–5 labelled lines; credit issue reporters/commenters, not just PR authors; read previous releases as style references; draft kept untracked for review | Hard-wired to their repo, builds, signing, SBOM, CI; GitHub-only; no reusable version logic | **Borrow patterns** |
| **bumpv** | https://github.com/timerise-ai/bumpv/blob/main/SKILL.md | Timerise | MIT | pushed 2026-10-25; 0★ | Version-bump skill: version-source table, bump-level rules, clean-tree precondition, dry-run plan, annotated-tag verification, never pushes | Version-source table and “ask when manifest and tag disagree”; clean-tree rule; dry-run plan block; annotate + verify tag | Changelog secondary; no user-facing rewrite, links, or diff verification; breaking always MAJOR even pre-1.0; 0★ | **Borrow version-source + dry-run** |
| **changelog-automation** | https://github.com/wshobson/agents/blob/main/plugins/documentation-generation/skills/changelog-automation/SKILL.md | wshobson | MIT | pushed 2026-12-21; 44K★ | Reference-style guide: Keep a Changelog, Conventional Commits, release-notes template (Summary, Highlights, Breaking Changes, Upgrade Guide, Known Issues, Dependencies), config snippets for standard-version/semantic-release/git-cliff | Release-notes section ideas (Upgrade Guide, Known Issues); tooling awareness | Knowledge doc, no generation workflow; says not to edit generated changelogs | **Borrow template ideas only** |
| **changelog** (Shipwright) | https://github.com/svenroth-ai/shipwright/blob/main/plugins/shipwright-changelog/skills/changelog/SKILL.md **(subagent)** | svenroth-ai | MIT | pushed 2026-12-20; 13★ | Orchestrated `release.py prepare` JSON facts, gates (auto/ask), preview, rerun-safe write, release PR | Machine facts vs LLM prose split; gates/preview; take the tool's version suggestion and reason | Coupled to plugin root, uv, ADRs, hooks | **Borrow preview/gates idea** |
| **changelog-generator** | https://github.com/alirezarezvani/claude-skills/blob/main/engineering/skills/changelog-generator/SKILL.md **(subagent)** | alirezarezvani | MIT | pushed 2026-12-05; 31.5K★ | Three Python scripts: changelog generator, version bumper, commit linter; accepts pasted commit list via stdin; `--json` | JSON interface; stdin mode for “I only have a commit list”; omit empty sections | Mechanical conventional-commit rendering; little prose editing; scripts not opened | **Borrow JSON/stdin idea** |
| **release-skills** | https://github.com/jimliu/baoyu-skills/blob/main/.claude/skills/release-skills/SKILL.md **(subagent)** | Jim Liu | MIT | pushed 2026-11-20; 28.6K★ | Auto-detect version files/changelogs; type→section table per language; contributor attribution; `--verify-tag`; backfill GitHub releases | Multi-language changelog detection; never inline multiline notes into shell commands; `gh release edit` fallback | Developer-oriented sections (docs/refactor/test included); repo-specific flow | **Borrow detection ideas** |
| **writing-changelogs** | https://github.com/riekelt/technical-writer/blob/main/plugins/technical-writer/skills/writing-changelogs/SKILL.md **(subagent)** | riekelt | MIT | pushed 2026-12-01; 59★ | Editorial rules on a parent writing skill: honesty conventions, entry shapes, known issues/deferred items, deliberate omissions | Honesty conventions; never mark things verified unless verified | No git workflow, scripts or version bump | **Borrow honesty rules** |
| **changelog** (AlemTuzlak) | https://github.com/AlemTuzlak/skills/blob/main/skills/changelog/SKILL.md **(subagent)** | Alem Tuzlak | none stated | pushed 2026-12-15; 47★ | Prompt-only: PR/ref range input, reads repo context, detects existing changelog format, groups 50+ commits | Detect and match existing changelog format; PR-as-input mode | No scripts, no diff verification; “when uncertain, include it” contradicts noise filtering; no license | **Borrow format-detection idea only** |

**Adjacent / weaker candidates (not tabled in full):**

- **phuryn/pm-skills `release-notes`** (MIT, 28.9K★): PM-style notes from Jira/Linear/PRD/git logs using “what changed / who it affects / why it matters” — framing worth borrowing, no git workflow. **(subagent)**
- **product-on-purpose/pm-skills `utility-pm-changelog-curator` / `deliver-release-notes`** (Apache-2.0, 887★): benefit-led notes with Highlights/Known Issues; “nothing user-visible shipped → skip the cycle” — borrow skip-empty-release idea. **(subagent)**
- **nexu-io/open-design `release-notes-one-pager`** (Apache-2.0, 113K★): missing-data placeholders (“None reported”) — borrow honesty placeholders; output is an HTML page. **(subagent)**
- **koruworks/skills `write-release-notes`** (MIT, 0★): find the project's own release-writing rules first, else ask; never publish/tag/push — borrow “project rules first”. **(subagent)**
- **donnfelker `generate-release-notes`** (MIT, 5★): bash parser with per-commit TYPE/SCOPE/BREAKING/FOOTERS output — borrow parser output shape; includes noisy categories. **(subagent)**
- **AlemTuzlak** already tabled; **composiohq/awesome-claude-skills `changelog-generator`** (no license stated, 82K★) and near-verbatim copies: skip. **(subagent)**
- **Official collections:** `anthropics/skills`, `openai/skills` and `openai/plugins` had no release-notes/changelog generator in their trees (subagent tree searches, 2026-12-22). Local repo and installed skills had none either.
- **Not examined as candidates:** deterministic tools git-cliff, semantic-release, release-please, standard-version (covered as prior art for behavior, not as agent skills).

**What to borrow:** deterministic fact collection (changelog-from-git), facts/notes split with a citation+numbers check (changelog-studio), editorial selection/traceability/exclusion/open-items discipline (changelog-writing), net-diff reconciliation and verification against final code (prepare-release), TL;DR + prior-release style references + contributor credit (Plannotator), evidence-vs-reader split (release-notes-for-humans), version-source/dry-run/never-publish discipline (bumpv).

**What to avoid:** media/reel/card scope creep, plugin-root coupling, AGPL text copying, interview marathons, old Knowledge-doc-only skills, and “generated changelogs need no edit.”

**What none of the ~20 candidates covers** (the opening for our skill):

1. One portable skill combining deterministic git facts, diff-level verification, and a machine-checkable citation/number guard.
2. Per-entry evidence labels (verified from diff / inferred from commit subject / needs human confirmation) with an explicit “commit-only mode” stating its limits.
3. Audience selection that derives end-user vs developer notes from the same fact base.
4. Suggested version bump that includes first release, 0.x policy, existing tag/manifest disagreement, and “show the commits that drove it” alongside note drafting.
5. Graceful tiered degradation for non-conventional histories (conventional parse → PR/`gh` enrichment → diff reading → ask the user).

---

## 5. Conflicts and uncertainties

1. **Keep a Changelog version.** S1 used 1.1.0 as current; S3 found 2.0.0 (published 2026-06-07), which is the live version. Resolution: 2.0.0 is current; 1.1.0 is a stale version still online. The draft uses 2.0.0.
2. **Breaking-change placement.** Keep a Changelog 2.0.0 says mark `**Breaking:**` *inside* `Changed`/`Removed` and explicitly not in a separate section. GDS, Kubernetes, Stripe and many tools use a separate `Breaking Changes` heading. Resolution: follow the repo's existing convention; default to Keep a Changelog 2.0.0 inline marking.
3. **Category set.** Keep a Changelog 2.0.0: six types. Common Changelog: four (no `Deprecated`/`Security`; deprecations under `Changed`). GitLab: trailer values including `performance` and `other`. Kubernetes: Added/Changed/Fixed/Removed/Deprecated + action marker. Resolution: follow repo convention; default six.
4. **Tense and person.** Common Changelog: imperative (“Add”). Kubernetes: past tense (“Added”). GDS: user-directed (“You can now…”, “You must change…”). Elastic: imperative titles + third-person present descriptions. Keep a Changelog 2.0.0: no tense rule, “write plainly.” Resolution: follow repo convention; fallback default is a judgment call, marked Low confidence in the draft.
5. **Excluding refactors.** Common Changelog: refactorings must *not* be excluded (unintended side effects). GitLab: developer-facing changes including refactoring should not have an entry. Resolution: whether a refactor has user-visible effects decides; read the diff.
6. **Breaking-change syntax across tools.** Conventional Commits allows `!` without a footer; semantic-release's Angular convention docs require `BREAKING CHANGE:` in the footer; release-please and git-cliff document `!`. Resolution: the draft tells the writer to produce migration text, not rely on syntax parity. Whether semantic-release accepts `!` is **unconfirmed** from its docs (`[Medium · unconfirmed]`).
7. **Pre-1.0 bumps.** SemVer allows anything; release-please defaults to major for breaking but offers pre-major overrides; semantic-release starts at 1.0.0; git-cliff has zero-based config. Resolution: policy is the team's; the skill asks or flags.
8. **Automation vs editing.** Keep a Changelog 2.0.0 and Common Changelog warn against full automation; changelog-automation says not to edit generated changelogs. Resolution: draft with the agent, require human review; state it.
9. **Unverified details:** GitHub's built-in default categories/labels when no `.github/release.yml` exists (docs don't enumerate); GitHub auto-generated notes behavior for first release, direct commits without PRs (inferred omitted), PR caps, monorepo scoping; semantic-release `!` detection; release-please revert handling (open issue #296); git-cliff empty-release guard; whether `gh pr list --search` uses REST or GraphQL search and therefore which rate limits apply (`[Medium · inference]`); pager hang in non-TTY shells (`[Medium · inference]`).

---

## 6. Gaps

- **Search counts** were not logged by S1–S3, so §2 cannot state searches run per subagent beyond the briefed range. The `skill-research` skill was updated after this trial to require subagents to report their search count.
- **No candidate skill was executed**; prior-art verdicts rest on reading `SKILL.md` and, for some, source config/API metadata. Some candidates' scripts/references were read only by the subagent (marked in the table).
- **No source quantifies how often** each release-note mistake occurs.
- **No official automatic migration-step extraction** exists in release-please, semantic-release, git-cliff or GitHub auto-notes docs; the draft treats migration text as human-reviewed.
- **GitHub auto-notes undocumented behaviors** listed in §5.9.
- **Examples** (Stripe, GitHub Changelog, VS Code) were opened by S1, not re-opened by the lead; they are illustrative only and not used as rules.
- **Searched, nothing reliable found:** OpenCode-specific skill evaluation guidance; official GitHub docs for default release-note categories; prevalence data; automatic migration extraction.
- **Dead ends:** direct fetch of conventionalcommits.org failed (used official spec source in its repo); some web searches hit HTTP 429 and were retried; `kubernetes.dev` guide fetch failed (used raw `kubernetes/community` markdown).

---

## 7. Draft skill

Based only on verified findings above. One instruction — the fallback tense default — rests on a contested choice and is marked `[Low confidence: …]`.

````markdown
---
name: release-notes
description: Drafts release notes or a changelog entry from a repository's git history (commits, tags, merged pull requests). Use when the user asks for release notes, a changelog entry, "what changed since vX", a GitHub release draft, or a "what's new" summary. Not for tagging or publishing a release on its own, or for writing commit messages.
---

# Release Notes

Turn a git range into notes a user can scan: what changed, why it matters, what breaks, and what to do about it. The tools collect the facts; you write the notes. Machines can draft, but a person curates (Keep a Changelog 2.0.0).

## Non-negotiables

- **Write for users, not contributors.** Describe the observable effect, not the implementation. A commit log is raw material, not release notes.
- **Every claim traces to the range.** No invented numbers, PR numbers, names, URLs, or outcomes. If it is not in the commits, PRs, or diff, leave it out or ask.
- **Draft only.** Never tag, push, publish, or run `gh release create` unless the user explicitly asks. Deliver text for the user to approve.
- **The diff decides.** Commit subjects and PR titles can overstate or miss changes. Read the diff before making a user-visible or breaking claim you cannot trace to code, and when working from commit messages only, say so and mark those entries for confirmation.
- **Follow the repo's convention first.** Check for an existing `CHANGELOG.md`, `.github/release.yml`, release template, or commit convention and match it. Use the defaults below only when the repo has none.

## Inputs

Default to the repository in the current directory. Establish:

1. **Range** — previous tag to target. Default: latest reachable tag to `HEAD` (`<prev-tag>..HEAD`). If there is no previous tag, treat it as the first release and use the full history.
2. **Output** — a `CHANGELOG.md` section, a GitHub release body, or both. They share one fact base: the changelog is the record; release notes are the announcement drawn from it.
3. **Audience** — end users (default) or developers/integrators.
4. **Version** — use the version the user names. Otherwise propose a version (Step 3) and label it a suggestion.

Ask at most one batch of questions, and only what changes the output (e.g. missing repo access, ambiguous audience, no tags and no clue of the starting version). Otherwise state your assumptions in the result.

## Step 1 — Collect the range from git

Run read-only commands with `git --no-pager` (or `-P`) so no pager can block.

1. Make sure tags are current: `git fetch --tags origin` (a remote release creates the tag remotely).
2. Find the previous tag reachable from the target:
   - `git tag --merged <target> --sort=-version:refname 'v*'` (drop `'v*'` if the repo does not prefix tags with `v`), or
   - `git describe --tags --abbrev=0 <target>` — `--tags` includes lightweight tags; add `--match 'v*'` only if that is the repo's convention.
3. Confirm the chosen previous tag is an ancestor of the target:
   `git merge-base --is-ancestor <prev-tag> <target>` (exit 0 = valid).
   If tags disagree or the closest tag is not an ancestor, do not guess; list the tags and ask or pick the newest ancestor and say so.
4. List commits in the range. `--first-parent` gives mainline history (one entry per merged branch); `--no-merges` lists every non-merge commit, including those from merged branches. Pick what fits the repo's merge style and say which you used.
   ```bash
   git log --first-parent --format='%H%x00%aI%x00%an%x00%s%x00%b%x00' <prev-tag>..<target>
   ```
   `A..B` means commits reachable from B but not from A. Use `--reverse` for chronological order (typical for a first release).
5. If the range has no commits, say so and stop. Do not invent a release.

## Step 2 — Read the changes

- Open every commit message. For anything user-visible, breaking, or unclear, open the diff: `git show --stat <sha>`, then `git show <sha>`.
- Collapse history into outcomes:
  - Several fixups for one change → one entry.
  - A change and its revert both inside the range → drop both.
  - A revert of something shipped earlier → describe the removal or restoration it produces.
  - Changes with no user-visible effect (tests, CI, build tooling, formatting, dev-only dependency bumps, docs typos) → drop. Keep supported runtime/platform changes, public API, CLI, config, schema, default-value changes, security fixes, and user-visible behavior or performance changes with evidence.
  - Do not decide by filename or folder; read what the change does. A refactor that changes behavior belongs in the notes.
- If commits follow Conventional Commits, treat the type as a hint (`feat`, `fix`, `feat!`, `BREAKING CHANGE:`); `chore`, `docs`, `refactor`, `perf`, `test` and others still need reading. If history is mostly non-conventional, ignore prefixes and read commits and diffs.
- **Optional GitHub enrichment** when `gh` is installed and authenticated (skip silently to git-only mode if unavailable and say so):
  ```bash
  gh pr list --state merged --search "<SHA>" --json number,title,body,labels,closingIssuesReferences,mergeCommit,url
  ```
  Use `gh pr list --state merged --search "is:merged merged:>=<date>" --json ...` to scan PRs by merge date, then match by `mergeCommit` or commit range. PR titles/labels/bodies provide context and links; they are not proof of what the code does. `gh pr list` lists open PRs by default — `--state merged` is required.

## Step 3 — Classify breaking changes and the version suggestion

**Breaking change signals** (a signal is a prompt to check, not proof):

1. Commit uses `!` before `:` or has a `BREAKING CHANGE:` / `BREAKING-CHANGE:` footer.
2. PR carries labels the repo maps to breaking changes (for example `breaking-change` or `Semver-Major` in `.github/release.yml`).
3. The diff removes or renames a public API, CLI flag, config key, file format, or changes a default or required runtime.

For every breaking change write three parts:
- **What breaks** (the observable behavior or interface, not the internal cause).
- **Who it affects**.
- **What to do** — a short migration step from the diff or PR body, or a link to the migration guide.

If the migration cannot be verified from the diff or PR, write “Migration: needs confirmation” and list it in your handback. Do not invent steps.

**Suggested version bump** (suggest only; never edit version files without being asked):
- Breaking → **MAJOR**
- Backward-compatible new functionality, or a deprecation of public functionality → **MINOR**
- Backward-compatible bug fix only → **PATCH**

Caveats to state when they apply:
- For `0.y.z` versions, SemVer allows anything to change; the team's policy decides. Flag this instead of silently suggesting MAJOR or MINOR.
- If the project is an application with no declared public API, versioning is a convention; say the suggestion assumes the usual SemVer mapping.
- Show which commits drove the suggestion (e.g. “major: one breaking commit `abc1234`”).
- If the repo's manifest version and latest tag disagree, report both and ask rather than picking one.

**Deprecations:** list under `Deprecated`, say what replaces it and which version will remove it when known. Do not also list it under `Removed` unless it is actually removed in this release.

## Step 4 — Write the notes

**Default format (Keep a Changelog 2.0.0):**

```markdown
## [1.4.0] - 2026-12-22

### Added
- Add CSV export to reports (#138)

### Changed
- **Breaking:** `config.timeout` is now in milliseconds; it was previously in seconds. Migration: multiply existing values by 1000 (#142)

### Fixed
- Fix crash when the profile picture is missing (#140)

**Full changelog:** https://github.com/OWNER/REPO/compare/v1.3.0...v1.4.0
```

- Six categories, in this order, omitting empty ones: `Added`, `Changed`, `Deprecated`, `Removed`, `Fixed`, `Security`. Anything else (`Performance`, `Improved`, `Internal`, `Dependencies`, `Known issues`) is not a Keep a Changelog type; fold it into the matching type's wording or leave it out.
- Put breaking entries inside their category (`Changed` or `Removed`) with the inline `**Breaking:**` marker, and list them first within that category.
- Version heading with `YYYY-MM-DD` date; newest version on top when prepending to `CHANGELOG.md`.
- If the repo already uses a separate "Breaking Changes" heading or past-tense bullets, follow the repo.

**Writing rules:**

- One bullet per user-visible outcome. Lead with what the user can do, no longer do, or no longer needs to do. Prefer concrete phrasing (“Fix 500 errors when search results reference deleted commits”) over implementation detail (“Strip nils from commit array”).
- Bullets: present-tense imperative (“Add”, “Fix”, “Deprecate”), consistently throughout the release. `[Low confidence: guides disagree on tense — Common Changelog and Elastic use imperative, Kubernetes uses past tense, GDS addresses users as "you"; follow the repo if it has a style, otherwise this fallback is a choice, not a standard]`
- No raw commit subjects with `feat:` / `fix:` prefixes, no bare PR lists, no vague “Various bug fixes”.
- Add references where available: PR or issue link per entry (`#138`), and a compare/full-changelog link when the repo URL is known. Keep prose readable; avoid stacks of bare numbers.
- Never write a number (“2x faster”, “40% fewer errors”) unless it appears in a commit, PR, or diff. Drop the number instead of estimating.
- Contributor credit is optional; if the repo credits contributors, keep it brief and use names, not just `@handles`.
- For a release announcement as well as a changelog, keep the same facts: you may add a 1–2 sentence summary at the top and shorten the selection, but do not contradict the changelog.
- Write in the language of the request; use plain wording, expand acronyms on first use, and keep code-like tokens in backticks.

## Step 5 — Self-check and hand back

Check every item:
- [ ] Every bullet is user-visible and traceable to a commit or PR in the range.
- [ ] Every breaking change states what breaks, who is affected, and what to do (or is marked “needs confirmation”).
- [ ] The version suggestion follows the SemVer mapping, states caveats (`0.y.z`, app without public API), and names the commits that drove it.
- [ ] Internal-only changes, revert pairs and fixup noise are gone.
- [ ] No invented numbers, links, names, or outcomes; anything inferred from commit messages only is marked as unverified.
- [ ] Existing repo conventions were followed, or the default used is stated.

Deliver:
1. The notes in a fenced Markdown block ready to paste.
2. The range and tags used (`v1.3.0..HEAD`), whether the diff was read, and whether `gh` enrichment was used.
3. The suggested version bump and why; anything unverified or needing confirmation (e.g. migration steps).
4. Notable exclusions only if the user would expect them (e.g. a large internal refactor intentionally omitted).
5. If the user asks how to publish, give the command as text, e.g. `gh release create v1.4.0 --notes-file release-notes.md --verify-tag`, and let the user run it. `--verify-tag` prevents `gh` from creating a missing tag from the default branch; `--fail-on-no-commits` refuses empty releases (it has no effect on a first release).

## Gotchas

- `gh release create` creates a missing tag from the default branch unless `--verify-tag` is passed, and creates a release even when there are no new commits unless `--fail-on-no-commits` is passed.
- `gh pr list` shows open PRs by default; use `--state merged`. `gh` commands can prompt interactively — pass all flags, or set `GH_PROMPT_DISABLED=1` and `GH_TOKEN`/`GITHUB_TOKEN`.
- `git describe` ignores lightweight tags unless `--tags` is passed. `v1.2.3` is a tag name, not a SemVer version.
- `--first-parent` and `--no-merges` are not interchangeable: the first follows only the mainline, the second drops merge commits but keeps merged-branch commits.
- Tags not reachable from the target belong to other branches or stale remotes; use `--merged` or confirm ancestry.
- A rewrite or force-push can lose tags/release notes (semantic-release docs); do not invent a missing tag from memory.
- GitHub's auto-generated notes are driven by PR labels in `.github/release.yml` and merged PRs, not by commit-message parsing; do not describe them as Conventional Commits-based.
- `chore`, `docs` or `refactor` commits can still contain user-visible changes; `feat`/`fix` commits can be invisible to users. Read the change.
- A generated changelog is raw material: changelog-writing says delete an unsourced number rather than estimate it.
````

---

## 8. Next steps

1. **Install `skills/skill-research` and run real trigger evals** from `skills/skill-research/evals/trigger-evals.json` in fresh sessions (the routing proxy in `evals/routing-proxy-2026-12-22.md` is only a proxy).
2. **Build a small fixture repo and run the draft `release-notes` skill against it**: tags `v1.0.0`/`v1.1.0`, mixed conventional and messy commits, a revert pair, an internal-only commit, an unmarked breaking change, a deprecation, and a feature with no PR. Score whether it follows the five steps and self-check.
3. **Verify `gh` behavior against a scratch GitHub repo** before trusting the draft's commands: `gh pr list --state merged --search` with a date query, and `gh release create --draft --verify-tag --notes-file` on an existing tag.
4. **Decide two open policy choices** before promoting the draft skill: the default breaking-change placement (inline `**Breaking:**` inside `Changed`/`Removed` per Keep a Changelog 2.0.0 vs a separate Breaking Changes section per GDS/Kubernetes) and the default tense when a repo has none.
5. **Re-run the research gap checks**: GitHub's undocumented default auto-note categories/first-release behavior and semantic-release `!` handling could change; re-check before wiring either into the draft skill.
