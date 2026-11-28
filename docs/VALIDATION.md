# Release verification

Release: `v1.5.18-oceanct.1`. Target: macOS Apple Silicon. Date: 2026-11-28.

## Provenance

- Official darwin_arm64 manifest reports native version `1.5.18`.
- Downloaded archive SHA512 matches that manifest.
- Extracted executable SHA256: `89d0b97a9ebcefcaebbdfe4ffeb2de877ef92ee4504de188e35a38489136be13`.
- This executable is byte-for-byte identical to the installed version used for prior validation.

## Current packaging checks

- Fresh installation into an isolated prefix succeeded, including a new dependency environment. Native `--version` returned `1.5.18`.
- The installer was exercised with Intel Python 3.14.5 under Rosetta on an Apple Silicon Mac. Hardware detection correctly permits this setup. Python 3.11+ is required by the pinned FastAPI dependency.
- An existing command remained intact without `--force`. With explicit `--force`, the old entry was backed up and the new installed command ran successfully.
- All 10 automated tests passed: the existing 9 compatibility/browser regressions plus an actual HTTP/subprocess test covering portable configuration, separate local/upstream credentials, helper routing and listener cleanup.
- The installed package connected to an existing Manager 5.0.4 and completed a real model request with the expected `AGY_RELEASE_OK` response.
- A live tool run read an isolated fixture, wrote its original marker with `VALUE` changed from 31 to 32, and completed `search_web` with a Python documentation source URL. The CLI reported `SUCCESS`; the output file was independently read back and checked.
- Tool execution used `--dangerously-skip-permissions` only for this isolated fixture run. The distributed launcher does not inject that option.
- The source and release are assembled from an explicit file allowlist. Account databases, credentials, private settings, browser profiles and conversation logs are excluded.

## Earlier local validation

The same native version and original compatibility fixes were exercised on 2026-11-26 with a configured Manager 5.0.4. Successful checks included file editing, command execution and background tasks, web search with sources, image/PDF/audio/video reading, image generation, browser interaction and recording, local MCP, custom subagents, workflows, one-shot scheduling and swarm workers.

These are historical local results, not a claim that this release reran every tool or supports every account/backend. Personal request logs, screenshots, account data and private paths are intentionally excluded. Current packaging checks above are the acceptance evidence for this release.

## Limits

Only macOS arm64 has been packaged and executed. Manager/API availability, quotas, model access, login eligibility, npm access and Chrome installation depend on the downloader's environment. This package supplies no account or API access. Browser launch adaptation is covered by regression tests; broad tool coverage is attributed to the dated local run above.
