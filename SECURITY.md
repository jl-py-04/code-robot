# Security notes

Assessment date: **2026-12-09**.

The compatible frontend dependency update below is applied and verified. Installed
versions and the project's persisted and regenerated lockfiles match the tested
update. Post-update browser checks also passed.

## Application scope

Code Robot checks Python syntax without running the submitted program. Source is
compiled in a separate process with a configured five-second subprocess timeout
and at most two concurrent checks per FastAPI worker. Server-side limits bound
request bodies, uploaded files and decoded source. Uploaded files are closed
after processing; framework upload handling can use temporary storage.

Linux workers also lower CPU and address-space limits and disable core dumps.
Those platform-specific controls require verification on the deployment host.
Windows development does not apply the Linux memory limit.

| Application limit | Value |
| --- | --- |
| Files per check | 1 `.py` file |
| Uploaded file | 1,000,000 bytes |
| Decoded source | 100,000 characters |
| Multipart request body | 1,016,384 bytes |
| JSON request body | 1,216,384 bytes |
| Syntax worker subprocess timeout | 5 seconds |
| Concurrent syntax workers | 2 per FastAPI worker |
| Linux worker address space | 128 MiB |
| Linux worker CPU time | 2 seconds soft / 3 seconds hard |

The JSON allowance accommodates escaped Unicode while preserving the decoded
character limit. The Reflex upload entry point also enforces a request-body limit.

## Dependency assessment

The recorded OSV assessment queried exact package names and versions. Submitted
source and private configuration were not sent to the advisory service.

| Assessed set | Exact package versions | Matching advisories |
| --- | ---: | ---: |
| Installed Python environment | 58 | 0 |
| Original frontend lockfile | 301 | 6 |
| Current frontend lockfile after compatible updates | 301 | 2 |

The Python lookup was checked with a known vulnerable package/version as a
positive control. These results describe catalog matches at the assessment date;
they do not establish that the application or deployment is free of vulnerabilities.

The applied update uses six overrides in the persisted frontend manifest
and lockfile:

| Packages | Locked version |
| --- | --- |
| `react-router`, `@react-router/node`, `@react-router/dev`, `@react-router/fs-routes` | `8.5.1` |
| `ws` | `8.23.0` |
| `postcss-selector-parser` | `6.1.5` |

The lockfile retains `minimatch 10.2.6`. Forcing `minimatch 11.0.12` removes its
catalog matches but breaks the production build: the current filesystem-route
integration imports the removed named export `makeRe`. That incompatible override
is rejected and is not part of the applied six-override update.

## Retained development-tool advisories

Both remaining findings concern `minimatch 10.2.6`, reachable from frontend
development/build dependencies. They remain reported; no blanket ignore rule is
added.

| Advisory | Required condition | Reviewed Code Robot path |
| --- | --- | --- |
| [GHSA-g3hv-75wg-m249](https://github.com/advisories/GHSA-g3hv-75wg-m249) | An attacker supplies a glob pattern processed with `optimizationLevel >= 2`, potentially exhausting CPU or memory. | The filesystem-route caller uses `makeRe` without options, leaving the level at `1`. Its ignore pattern is a fixed generated route pattern. |
| [GHSA-c859-jr93-m5j4](https://github.com/advisories/GHSA-c859-jr93-m5j4) | A consumer relies on `minimatch.escape()` to make untrusted text match only literally. | The reviewed filesystem-route consumer calls `makeRe`, not `escape()`. Uploaded source and filenames are not passed into route-file glob patterns. |

No upload-to-affected-function path was identified in the reviewed configuration.
This is a scoped reachability assessment, not a dismissal of either package
advisory. Reassess these decisions when a compatible upstream fix is available or
when framework versions, route patterns, matcher options or use of `escape()`
change. No automatic monitoring or response-time commitment is implied.

## Public deployment requirements

- Export and serve a static SPA with `ssr: false`; do not expose Node, Bun or Vite
  development servers publicly.
- Put public HTTP and WebSocket traffic behind HTTPS/WSS and a trusted proxy.
  Keep the checking API and internal Reflex service on private interfaces.
- Enforce request-rate, connection and request-body limits at the public entry
  point. Use a dedicated service account and service-level resource limits.
- Verify Linux worker limits, actual deployed artifacts and process permissions.
  Keep submitted source out of logs and review dependency advisories when updating.

The package assessment does not cover unknown vulnerabilities, malicious package
contents, operating-system or interpreter security, or an unreviewed deployment
configuration.
