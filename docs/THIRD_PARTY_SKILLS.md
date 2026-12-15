# Third-party skills (UI/UX, accessibility, ImageKit)

A reviewed set of other people's skills that the owner uses next to the 20 KnowledgeWala skills. **None of their code is stored in this repository.** `third-party/manifest.json` records where each one comes from, the exact commit that was read, and a content hash. `third-party/install.py` fetches them from their own repositories and refuses to install anything that does not match the reviewed hash.

Reviewed: 2026-12-15. Source of the shortlist: Snyk, "Top 8 Claude Skills for UI/UX Engineers" (2026-03-02), plus ImageKit's official skills.

## Use it

```
python third-party/install.py list                    # what is in the manifest
python third-party/install.py install                 # into ~/.claude/skills (or --dest DIR, or env CLAUDE_SKILLS_DIR)
python third-party/install.py install --only frontend-design ui-ux-pro-max
python third-party/install.py verify                  # offline: are the installed copies unchanged?
```

Needs Python 3.10+ and `git` (on PATH, or set `KW_GIT`). Existing skills are not overwritten unless you pass `--force`. If any hash differs, nothing is written.

## What is in the set

| Skill(s) | Source (pinned commit) | Licence | What it does |
|---|---|---|---|
| `frontend-design` | anthropics/skills `c82f95b` | Apache-2.0 | Pushes UI away from generic template looks |
| `web-design-guidelines` | vercel-labs/agent-skills `18e8440` | MIT | Reviews UI code against Web Interface Guidelines; rules are bundled, no network at run time |
| `ui-ux-pro-max` | nextlevelbuilder/ui-ux-pro-max-skill `8b1c526` | MIT | Searchable styles, palettes, fonts and UX rules; read-only local Python search (its unit tests are not installed) |
| `accessibility-scan`, `-inspect`, `-audit`, `-diff`, `-fix`, `shared` | accesslint/claude-marketplace `4d9c575` | MIT | WCAG 2.2 scanning and fixing |
| `ai-tasks`, `asset-access-control`, `imagekit-integrations`, `mcp-preflight`, `search-assets`, `search-docs`, `transformation-builder`, `upload-files` | imagekit-developer/skills `82af459` | MIT | Guidance for ImageKit's image/video CDN and its hosted MCP servers |

## Edits made on install

Only one, and it is in the manifest where anyone can read it: the AccessLint skills call `npx @accesslint/...@latest`, which would run whatever is newest each time. The installer rewrites those to `@accesslint/chrome@0.2.0` and `@accesslint/cli@0.13.0` (checked at review time: MIT, no install scripts). Their own sub-dependencies still float. Bump these pins only after checking the new versions.

## Deliberately not included

- AccessLint's MCP server (`@accesslint/mcp@latest`): runs unpinned code automatically.
- Vercel React and React Native skills: not the owner's stacks.
- Bencium UX designer: no licence stated.
- ImageKit's hosted MCP servers: not connected by the installer. `imagekit_devtools` is public (no sign-in) and was added by hand on the owner's PC. The DAM and Admin servers need an ImageKit sign-in and can delete or purge assets; connect them only on purpose.

## What this does not prove

- Review means the files were read for network calls, shell execution, secrets and prompt-injection text, not that they are free of bugs. Scanners and reviews can miss things; limit what unfamiliar skills can reach.
- The hash proves you got the reviewed bytes, not that the upstream project is trustworthy later. Update by re-reading the changes at the new commit, then update the commit and hash together.
- AccessLint needs Node and launches a debuggable Chrome. ImageKit needs an account for anything beyond its public docs server.
- Not live-tested on assistants other than Claude Code. Cursor, Copilot and Codex have their own skill locations; copy the installed folders there if they support the same format.

## Updating a skill

1. Read the upstream diff between the pinned commit and the new one (`SKILL.md` and every script).
2. Install it to a scratch folder, test it, then run `python third-party/install.py hash <folder>` and put the new commit and hash in `manifest.json`.
3. Run the tests (`tests/test_third_party.py`) and the local gate.

## Licences and attribution

Each skill keeps its own licence. Apache-2.0 (`frontend-design`) includes its `LICENSE.txt` inside the skill folder, which the installer copies unchanged. This repository's MIT licence does not cover these projects.
