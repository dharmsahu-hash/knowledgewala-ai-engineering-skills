# Changelog

All notable changes. Versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- `third-party/`: pinned, hash-checked installer for the reviewed UI/UX, accessibility (AccessLint) and ImageKit skills (17 skills from 5 upstream repositories; none of their code is stored here). See docs/THIRD_PARTY_SKILLS.md.
- Tests for the manifest rules and a hermetic install (local git repository), including the abort-on-hash-mismatch path.
- Verified: a clean install from GitHub at the pinned commits reproduced all 17 recorded hashes (2026-12-15).

## [1.0.0-rc.3]

### Added
- OpenAI Codex adapter: `kw-skills package --platform codex` writes `.agents/skills/<name>/` plus an AGENTS.md snippet (layout from OpenAI Codex docs, 2026-11-14).
- Compatibility check with a Codex discovery **simulation** (nested CWD walk, name/description, duplicates) and a skills-list size note; end-to-end test that installs the package and runs the orchestrator gate script from the installed path.
- Known gap: not live-tested (Codex not installed); extra frontmatter fields unconfirmed as tolerated.

## [1.0.0-rc.2]

### Added
- 10 more skills, completing the 20-skill catalogue: `api-design-integration`, `angular-engineering`, `frontend-architecture`, `agentic-ai-architect`, `rag-engineering`, `ai-testing-evaluation`, `application-security`, `performance-engineering`, `aws-cloud-architecture`, `cicd-release-engineering`.
- Orchestrator delegation map updated to use the new specialists; sample briefs no longer say specialists are missing.

### Changed
- CI workflow moved to `docs/ci-workflow.example.yml` (no active workflow; token lacked `workflow` scope and per-push minutes are avoided by design).
- All skills and tooling versioned 1.0.0-rc.2.

### Known gaps (unchanged)
- No live platform tests; no scored real-world evaluations; new skills have no output-checker scripts yet.

## [1.0.0-rc.1]

First release candidate. Not published; human approval required before public release.

### Added
- 10 skills: `requirement-analysis`, `solution-architecture`, `hld-generator`, `lld-generator`, `java-engineering`, `spring-boot-engineering`, `database-engineering`, `code-review`, `test-engineering`, and the flagship `ai-sdlc-orchestrator`.
- `kw-skills` CLI: `list`, `validate`, `package`, `compatibility`, `docs`, `release`, `marketplace prepare|report`, `eval score`, with `--json`, `--verbose`, `--version`.
- Validator (Agent Skills spec + KnowledgeWala policy + secret/unsafe-script checks), packager adapters (generic, Claude Code, Cursor, GitHub Copilot, Agensi), compatibility checks, release management with checksums, history and rollback.
- Script-enforced lifecycle gates (`sdlc_state.py`): stage order, evidence, human approvals, blocking flags.
- Evaluation rubric and scorer; six sample project briefs.
- Documentation set, Agensi submission package (manual), security policy.

### Known gaps
- No live test on Claude Code, Cursor, Copilot or Agensi; Cursor native skills directory unverified.
- Real-world quality evaluation of skills not yet performed.
- (resolved in rc.2) Remaining catalogue skills.
