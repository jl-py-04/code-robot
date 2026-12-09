# Security notes

Assessment date: **2026-12-09**.

The compatible frontend dependency update below is applied and verified. Installed
versions and the project's persisted and regenerated lockfiles match the tested
update. Local browser checks after the dependency update also passed.

## Application scope

Code Robot checks Python syntax without running the submitted program. Source is
compiled in a separate process with a configured five-second subprocess timeout
and at most two concurrent checks per FastAPI worker. Server-side limits bound
request bodies, uploaded files and decoded source. Uploaded files are closed
after processing; framework upload handling can use temporary storage.

Linux workers also lower CPU and address-space limits and disable core dumps.
The 89-test suite passed on Debian 13, including normal worker behavior; live
CPU or memory exhaustion was not fault-injected. Windows development does not
apply the Linux memory limit.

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

The deployment uses Debian 13, a dedicated `code-robot` service account and Caddy
for verified HTTPS/WSS at [Code Robot](https://code-robot.hardware-jl-py.dev).
The checking API listens on `127.0.0.1:8020`; the Reflex ASGI service uses Granian
with **one worker** on `127.0.0.1:8021`. The deployment enables
`CODE_ROBOT_PRODUCTION_LIMITS=1` and `REFLEX_TRANSPORT=websocket`.

The production guard is provided by
`frontend/code_robot_ui/production_limits.py` and enabled through the upload API
factory. Its counters cover the Reflex ASGI service and are process-local: the
documented global budgets require the single-worker deployment. This deployment
proxies all traffic, including static assets, through the Reflex service. Review
the design before adding workers or serving assets outside the guard.

| Production guard | Global limit | Per client IP |
| --- | --- | --- |
| Concurrent HTTP requests | 128 | 64 |
| HTTP request rate | 50/s, burst 600 | 5/s, burst 120 |
| Concurrent uploads | 2 | No separate per-IP upload slot limit |
| Upload rate | 60/min, burst 6 | 10/min, burst 3 |
| Concurrent WebSockets | 16 | 4 |
| Incoming WebSocket message rate | 20/s, burst 100 | 2/s, burst 20 |

Uploads have an absolute 30-second deadline. Engine.IO is configured for
65,536-byte messages, and the application guard also checks WebSocket message
size after ASGI server assembly. This application check runs after assembly;
server and edge limits remain part of the resource boundary.

The client-IP registry holds at most 2,048 entries, with a 600-second idle expiry.
The guard trusts its dedicated client-IP header only from a loopback peer.
Caddy overwrites that header before proxying requests, including when a client
supplies a conflicting value.

Certificate-verified HTTPS and WebSocket upgrades passed deployment checks.
The site's WebSocket origin was accepted; a foreign origin was rejected with
HTTP 403. Controlled upload probes also exercised HTTP 429 throttling.

Maintain these deployment conditions:

- Export and serve a static SPA with `ssr: false`; do not expose Node, Bun or Vite
  development servers publicly.
- Put public HTTP and WebSocket traffic behind HTTPS/WSS and a trusted proxy.
  Keep the checking API and internal Reflex service on private interfaces.
- Enforce request-rate, connection and request-body limits at the public entry
  point. Use a dedicated service account and service-level resource limits.
- Recheck Linux worker limits, deployed artifacts and process permissions when
  changing the service configuration. Keep submitted source out of logs and review
  dependency advisories when updating.

The package assessment does not cover unknown vulnerabilities, malicious package
contents, operating-system or interpreter security, or an unreviewed deployment
configuration.
