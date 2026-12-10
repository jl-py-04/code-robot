# Third-party notices

The original Code Robot project code is licensed under the [MIT License](LICENSE).
Third-party components retain their own licenses and copyright notices.

This overview lists the declared Python dependencies, selected supporting Python
packages and selected frontend packages. It is not a complete inventory of all
transitive dependencies, native libraries bundled in wheels, generated frontend
assets or operating-system packages. Preserve the applicable license files and
notices when redistributing those components; this overview does not replace them.

Versions and license identifiers were checked on **December 10, 2026** using
installed distribution metadata, available installed license texts, exact-version
PyPI metadata and installed frontend package metadata. Python versions below
refer to the local development environment. The frontend tables use the actual
resolved versions from the persisted manifest/lockfile and installed packages.

## Python packages

The first seven rows are declared in `requirements.txt` or
`requirements-dev.txt`; the remaining rows are selected supporting packages.

| Package | Version | License | Upstream project |
| --- | --- | --- | --- |
| fastapi | [0.165.2](https://pypi.org/project/fastapi/0.165.2/) | MIT | [Source](https://github.com/fastapi/fastapi) |
| reflex | [0.11.0](https://pypi.org/project/reflex/0.11.0/) | Apache-2.0 | [Source](https://github.com/reflex-dev/reflex) |
| uvicorn | [0.55.0](https://pypi.org/project/uvicorn/0.55.0/) | BSD-3-Clause | [Source](https://github.com/Kludex/uvicorn) |
| python-multipart | [0.0.34](https://pypi.org/project/python-multipart/0.0.34/) | Apache-2.0 | [Source](https://github.com/Kludex/python-multipart) |
| httpx | [0.29.0](https://pypi.org/project/httpx/0.29.0/) | BSD-3-Clause | [Source](https://github.com/encode/httpx) |
| pydantic | [2.14.4](https://pypi.org/project/pydantic/2.14.4/) | MIT | [Source](https://github.com/pydantic/pydantic) |
| pytest | [9.2.0](https://pypi.org/project/pytest/9.2.0/) | MIT | [Source](https://github.com/pytest-dev/pytest) |
| starlette | [1.10.0](https://pypi.org/project/starlette/1.10.0/) | BSD-3-Clause | [Source](https://github.com/Kludex/starlette) |
| pydantic-core | [2.50.5](https://pypi.org/project/pydantic-core/2.50.5/) | MIT | [Source](https://github.com/pydantic/pydantic/tree/main/pydantic-core) |
| reflex-base | [0.11.0](https://pypi.org/project/reflex-base/0.11.0/) | Apache-2.0 | [Source](https://github.com/reflex-dev/reflex) |
| granian | [2.8.10](https://pypi.org/project/granian/2.8.10/) | BSD-3-Clause | [Source](https://github.com/emmett-framework/granian) |

For `reflex-base`, the installed wheel's metadata and its exact-version PyPI page
identify Apache-2.0; that wheel does not list a separate license file.

Some Python wheels, including native-code packages, can bundle components with
additional notices. The package-level identifiers above do not replace the
license files shipped with a particular wheel.

The Python interpreter has its own
[PSF license and incorporated-software notices](https://docs.python.org/3.15/license.html).

## Frontend packages

Reflex generates a React frontend. The persisted package manifest and lockfile
are in [frontend/reflex.lock](frontend/reflex.lock). The tables below cover the
14 declared runtime dependencies, 10 development/build dependencies and two
additional packages selected by explicit overrides. They do not inventory every
transitive package or prove which packages are included in every output bundle.

### Runtime dependencies

| Package / upstream | Resolved version | License |
| --- | --- | --- |
| [@radix-ui/themes](https://github.com/radix-ui/themes) | 3.3.0 | MIT |
| [@react-router/node](https://github.com/remix-run/react-router) | 8.5.1 | MIT |
| [isbot](https://github.com/omrilotan/isbot) | 5.2.2 | Unlicense |
| [lucide-react](https://github.com/lucide-icons/lucide) | 1.26.0 | ISC; additional MIT notice |
| [mergician](https://github.com/jhildenbiddle/mergician) | 2.0.2 | MIT |
| [react](https://github.com/react/react) | 19.3.1 | MIT |
| [react-dom](https://github.com/react/react) | 19.3.1 | MIT |
| [react-dropzone](https://github.com/react-dropzone/react-dropzone) | 17.0.0 | MIT |
| [react-error-boundary](https://github.com/bvaughn/react-error-boundary) | 6.1.6 | MIT |
| [react-helmet](https://github.com/nfl/react-helmet) | 6.1.0 | MIT |
| [react-router](https://github.com/remix-run/react-router) | 8.5.1 | MIT |
| [socket.io-client](https://github.com/socketio/socket.io) | 4.8.4 | MIT |
| [sonner](https://github.com/emilkowalski/sonner) | 2.0.8 | MIT |
| [universal-cookie](https://github.com/ItsBenCodes/cookies) | 8.1.2 | MIT |

### Development and build dependencies

| Package / upstream | Resolved version | License |
| --- | --- | --- |
| [@emotion/react](https://github.com/emotion-js/emotion/tree/main/packages/react) | 11.14.0 | MIT |
| [@react-router/dev](https://github.com/remix-run/react-router) | 8.5.1 | MIT |
| [@react-router/fs-routes](https://github.com/remix-run/react-router) | 8.5.1 | MIT |
| [@tailwindcss/postcss](https://github.com/tailwindlabs/tailwindcss) | 4.3.0 | MIT |
| [@tailwindcss/typography](https://github.com/tailwindlabs/tailwindcss-typography) | 0.5.20 | MIT |
| [autoprefixer](https://github.com/postcss/autoprefixer) | 10.6.1 | MIT |
| [postcss](https://github.com/postcss/postcss) | 8.5.30 | MIT |
| [postcss-import](https://github.com/postcss/postcss-import) | 17.0.1 | MIT |
| [tailwindcss](https://github.com/tailwindlabs/tailwindcss) | 4.3.0 | MIT |
| [vite](https://github.com/vitejs/vite) | 8.3.4 | MIT |

### Additional override packages

| Package / upstream | Resolved version | License |
| --- | --- | --- |
| [ws](https://github.com/websockets/ws) | 8.23.0 | MIT |
| [postcss-selector-parser](https://github.com/postcss/postcss-selector-parser) | 6.1.5 | MIT |

The four React Router packages are declared as 8.4.0 by the Reflex manifest.
The persisted overrides resolve them to **8.5.1**; the tables show that resolved
version. The additional overrides retain `ws` at 8.23.0 and
`postcss-selector-parser` at 6.1.5.

### Icon and bot-detection notices

`lucide-react` identifies ISC in its package metadata. Its packaged license also
contains an MIT notice for the specified Feather-derived icons. Preserve the
applicable notices together; this is not an optional choice between ISC and MIT.
See the [Lucide license and Feather notice](https://lucide.dev/license).

`isbot` uses the Unlicense, confirmed by its packaged license text and
[upstream license](https://github.com/omrilotan/isbot/blob/main/LICENSE).

## Redistribution and updates

A distributed frontend build must retain the notices applicable to the components
it actually includes. The selected tables above are a documentation overview,
not a complete license-compliance assessment of every locked package.

When dependency versions or frontend overrides change, update these tables and
review the license files belonging to the actual packages and build. Separate
server tools and operating-system components retain their own licenses.
