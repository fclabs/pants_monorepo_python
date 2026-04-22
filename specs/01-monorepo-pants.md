# Monorepo specification: Pants, Python services, Terraform, Docker, GitHub Actions

This document defines how to structure and configure a monorepo that uses [Pants](https://www.pantsbuild.org/) for build, test, and deploy orchestration; Docker for reproducible Pants (and optional runtime) environments; independent Python **services**; shared **modules**; a place for **Terraform** code under `infra`; and **GitHub Actions** for CI/CD.

### Scope and non-goals

- **In scope:** Repository layout; Pants configuration for Python and Docker; **services** and **modules** (including uv / `pyproject.toml`, pytest, and service images); **linting and formatting with [Ruff](https://docs.astral.sh/ruff/)** via Pants (see §3.1.1); **local development** running apps with **`uv run`** (see §3.7); high-level CI/CD expectations (e.g. `pants` in GitHub Actions); the fact that **`infra/`** holds Terraform (or similar) and may depend on **image tags** produced by builds; **maintaining contributor documentation** for adding new services, modules, and infra (see §11).
- **Out of scope:** **Terraform implementation** — including **state backend** (e.g. S3, GCS, Terraform Cloud), workspace vs directory layout for environments, remote vs local state, secrets and IAM for `terraform apply`, drift policy, and whether Terraform is invoked from Pants, raw CLI, or another wrapper. **Decide and document those in a separate infra / platform document** (or team runbooks); this spec only reserves `infra/` and describes illustrative relationships between stacks.

---

## 1. Goals

| Goal | Approach |
|------|----------|
| Single repo, clear boundaries | `services/`, `modules/`, `infra/` with explicit dependency rules |
| Build, test, deploy via Pants | `pants` targets for Python (`python_sources`, **`python_tests`** with **pytest** in `services/` and `modules/`); **lint / format with Ruff** (`pants lint`, `pants fmt` — see §3.1.1); **each service’s build produces a runnable `docker_image`** (see §3.5); optional deploy wrappers. **Terraform wiring is out of scope** (see Scope). |
| Reproducible dev/CI | **Local:** run services from `services/<name>/` with **`uv run`** (see §3.7). **CI:** Dockerfile that installs Pants + toolchain; workflows use the same image where applicable |
| Service independence | Each service is its own package; **third-party requirements are declared per service in `pyproject.toml` and managed with [uv](https://docs.astral.sh/uv/)** (see §3.2.2); no service-to-service Python imports unless explicitly allowed |
| Shared code | Only in `modules/`; services depend on modules, not the reverse |
| Infra flexibility | Some stacks standalone; service-coupled stacks take **container image URI + tag** from CI (output of `pants package` on service `docker_image` targets); stacks may compose one another (e.g. shared outputs). **Where and how Terraform state lives and applies is out of scope** (see Scope above). |

---

## 2. Repository layout

```
.
├── pants.toml                    # Root Pants config
├── pants.ci.toml                 # Optional CI overrides (merge or symlink)
├── BUILD                         # Root meta-targets, aliases, deploy bundles
├── 3rdparty/
│   └── python/
│       └── default.lock          # Pants/Pex lock for the resolve(s) fed by requirement targets
├── docker/
│   ├── pants-env/
│   │   └── Dockerfile            # Image: Pants + Python + optional TF
│   └── README.md                 # How to build/run the dev container
├── services/
│   ├── api-gateway/
│   │   ├── BUILD                 # python_requirements/uv_requirements + python_sources + tests + docker_image
│   │   ├── Dockerfile            # Runtime image: venv + app (see §3.5)
│   │   ├── pyproject.toml        # PEP 621 + uv: service deps (source of truth for requirements)
│   │   ├── uv.lock               # uv lockfile (`uv lock` in this directory)
│   │   ├── src/
│   │   │   └── api_gateway/      # Import path: api_gateway.*
│   │   └── tests/                # Pytest: test_*.py or *_test.py
│   ├── worker/
│   │   ├── BUILD
│   │   ├── Dockerfile
│   │   ├── pyproject.toml
│   │   ├── uv.lock
│   │   ├── src/
│   │   │   └── worker/
│   │   └── tests/
│   └── README.md                 # Conventions + `uv run` commands for local dev (§3.7)
├── modules/
│   ├── shared-http/
│   │   ├── BUILD                 # python_sources + python_tests + optional python_distribution
│   │   ├── pyproject.toml        # PEP 621: module metadata + third-party deps (see §3.2.3)
│   │   ├── uv.lock              # uv lockfile (if module has third-party deps)
│   │   ├── src/
│   │   │   └── shared_http/
│   │   └── tests/
│   ├── shared-db/
│   │   ├── BUILD
│   │   ├── pyproject.toml
│   │   ├── uv.lock
│   │   ├── src/
│   │   │   └── shared_db/
│   │   └── tests/
│   └── README.md                 # Conventions for modules
├── infra/
│   ├── _bootstrap/               # Optional: org-level, no app coupling
│   │   ├── BUILD                 # Terraform root or shell targets
│   │   └── main.tf
│   ├── network/                  # Independent infra (VPC, etc.)
│   │   ├── BUILD
│   │   └── ...
│   ├── apps/
│   │   ├── api-gateway/          # Depends on service artifact / ECR image
│   │   │   ├── BUILD
│   │   │   └── ...
│   │   └── worker/
│   │       └── ...
│   ├── composite/                # Composes other infra (remote state / modules)
│   │   ├── BUILD
│   │   └── main.tf               # Uses terraform_remote_state or source = "../network"
│   └── README.md
├── scripts/                      # Optional: helpers not owned by a single service
├── .github/
│   └── workflows/
│       ├── ci.yml
│       └── deploy.yml
├── docs/                         # Optional: how-to guides (see §11); may use READMEs under services/ modules/ infra/ instead
│   └── ...
├── specs/
│   └── 01-monorepo-pants.md      # This document
└── .gitignore                    # See §2.1 — Pants caches, dist, venvs, etc.
```

### 2.1 `.gitignore` and generated artifacts

Pants and local tooling write directories that **must not** be committed. Add a **`.gitignore`** at the repo root. **Commit lockfiles** (`3rdparty/python/*.lock`, `services/*/uv.lock`) and **do not commit** caches such as **`.pants.d/`** or **`dist/`**. Tune **`[GLOBAL].pants_ignore`** in `pants.toml` if Pants should skip extra paths beyond Git ignores.

**Minimum (Pants):**

```gitignore
# Pants — workspace metadata, LMDB store, process cache
.pants.d/

# Pants — packaged outputs (PEX, wheels, etc. when written under dist/)
dist/
```

**Python / tests (typical):**

```gitignore
__pycache__/
.pytest_cache/
.mypy_cache/
.ruff_cache/
*.py[cod]
*$py.class
```

**Local environments (uv / editors):**

```gitignore
.venv/
venv/
.env
.env.*
!.env.example
```

Adjust if you intentionally commit a shared `.venv` (unusual). Per-service **`uv run`** / **`uv sync`** often create `.venv` under `services/<name>/`; ignoring `.venv/` globally covers those.

**Do commit:** **`3rdparty/python/*.lock`** (Pants/Pex lockfiles), each service’s and module’s **`uv.lock`**, and **`pants.toml`**. Those are source-of-truth inputs, not ephemeral cache.

**Optional (if Terraform code lives under `infra/`):** ignore **`.terraform/`**, local **`*.tfstate`** / **`*.tfstate.*`** when not using remote state — align with your infra policy.

### 2.2 Dependency rules (enforced by convention + optional Pants visibility)

| From | May depend on |
|------|----------------|
| `services/*` | `modules/*`, third-party resolves |
| `modules/*` | other `modules/*` (acyclic), third-party |
| `services/*` | **not** other `services/*` (default); exceptions require an ADR and explicit `__dependencies_rules__` |
| `infra/*` | Other infra via Terraform modules / remote state; **not** Python source trees (use CI to pass image tags, zip paths, or variables) |

Terraform **composition** (infra depending on infra) uses standard patterns: `module` blocks with `source = "../network"`, or `terraform_remote_state` to read another stack’s outputs.

---

## 3. Pants configuration (`pants.toml`)

### 3.1 Minimum backends

**Minimum Pants version:** This spec targets **Pants 2.24+**. Backend package names and feature availability vary across releases; verify against the docs for your pinned **`pants_version`**.

Enable at least:

- `pants.backend.python` — provides `python_tests`, which run **pytest** by default for test sources under `services/` and `modules/`
- **`pants.backend.python.lint.ruff.check`** — **[Ruff](https://docs.astral.sh/ruff/)** for **linting** and **`pants fix`**-style fixes (`ruff check`; `pants lint`, `pants fix` where Ruff applies). (On Pants < 2.21, use the `experimental` prefix: `pants.backend.experimental.python.lint.ruff.check`.)
- **`pants.backend.python.lint.ruff.format`** — Ruff **formatting** (`ruff format`; **`pants fmt`**). Register **both** `ruff.check` and `ruff.format` for the usual split: lint/fix via `pants lint` / `pants fix` and format via `pants fmt`. (On Pants < 2.21, use `pants.backend.experimental.python.lint.ruff.format`.) See the [Ruff subsystem](https://www.pantsbuild.org/stable/reference/subsystems/ruff) and [Python linters/formatters](https://www.pantsbuild.org/stable/docs/python/overview/linters-and-formatters) docs for your release.
- Do **not** enable **Black**, **isort**, or **Flake8** backends for the same code unless you deliberately run overlapping tools (Ruff replaces them for style + import sorting + many lint rules). See §3.1.1.
- `pants.backend.python.typecheck.mypy` (optional but recommended) — static typing via **`pants check`** / mypy; separate from Ruff. Configuration: §3.1.2.
- **`pants.backend.docker`** — **required**: every service exposes a `docker_image` target; `pants package` on that target builds the service’s container image

Register backends under **`[GLOBAL].backend_packages`** in `pants.toml` (order matters for `fmt` / `fix` if you add more formatters later).

For **services**, declare runtime and dev dependencies (including **`pytest`** and plugins) in each service’s **`pyproject.toml`** and wire them into Pants with **`python_requirements`** / **`uv_requirements`** (see §3.2.2). **Modules** each own a **`pyproject.toml`** (needed for wheel builds — see §3.2.3) and follow the same `python_requirements` / `uv_requirements` pattern as services for third-party deps.

If you integrate Terraform with Pants, options include an **`experimental-terraform`** backend, **`shell`** / **`adhoc`** targets, or keeping Terraform **outside** the Pants graph. **Choosing and documenting that integration is out of scope** for this spec (see Scope); do it in your infra / platform docs.

### 3.1.1 Lint and format (Ruff)

- **Tool:** Use **[Ruff](https://docs.astral.sh/ruff/)** for both **formatting** (`ruff format`) and **linting** (`ruff check`). Pants wires **lint/fix** through **`pants.backend.python.lint.ruff.check`** and **format** through **`pants.backend.python.lint.ruff.format`**; both use the **`[ruff]`** subsystem for version and config ([reference](https://www.pantsbuild.org/stable/reference/subsystems/ruff)). With both backends enabled you can narrow goals, e.g. **`pants fmt --only=ruff-format ::`** when you only want the formatter.
- **Commands:** **`pants fmt ::`** (apply formatting), **`pants lint ::`** (report lint violations), **`pants fix ::`** where applicable (Ruff autofixes). Use **`--changed-since`** in CI for speed.
- **Configuration:** Prefer **`[tool.ruff]`** (and **`[tool.ruff.lint]`**, **`[tool.ruff.format]`**) in **`pyproject.toml`** — repo root and/or per-service files. Enable **`[ruff].config_discovery = true`** (default) in `pants.toml` so Pants picks up `pyproject.toml` / `ruff.toml`. Set **`[ruff].version`** to pin the Ruff release Pants downloads.
- **Optional CLI parity:** Add **`ruff`** as a **dev dependency** in **`pyproject.toml`** if you want **`uv run ruff check`** / **`uv run ruff format`** to match local workflows without invoking Pants.

### 3.1.2 Type checking (mypy)

- **Backend:** `pants.backend.python.typecheck.mypy` — run with **`pants check ::`** (not `pants lint`). See [mypy subsystem](https://www.pantsbuild.org/stable/reference/subsystems/mypy).
- **Configuration:** Put project rules in **`[tool.mypy]`** in **`pyproject.toml`** (repo root and/or per **service** / **module** as you adopt typing). Use **`[[tool.mypy.overrides]]`** for path-specific strictness. Point Pants at config via **`[mypy].config`** if the file is non-standard, or rely on **`config_discovery`**.
- **Dependencies:** Add **`mypy`** and **type stubs** (e.g. **`types-requests`**) to the same **resolve** as the code being checked (e.g. service **`pyproject.toml`** dev deps + **`python_requirements`**), or a dedicated tool resolve with **`[mypy].install_from_resolve`** per [lockfiles for tools](https://www.pantsbuild.org/stable/docs/python/overview/lockfiles#lockfiles-for-tools).
- **CI:** Run **`pants check ::`** (or **`--changed-since`**) alongside **`pants fmt`**, **`pants lint`**, and **`pants test`**.

### 3.2 Python layout

Use **src layout** under each service and module:

```toml
[python]
enable_resolves = true
# Interpreter version range for lockfile generation and runs (default for all resolves):
interpreter_constraints = [">=3.11,<3.13"]
# Source roots: strip these path prefixes so imports match your packages (see prose below).
source_root_patterns = [
  "/services/*/src",
  "/modules/*/src",
  "/services/*/tests",
  "/modules/*/tests",
]

[python-infer]
# Error when inference finds an import with no owning Pants target (catches missing deps/typos).
# Inference is still active — this does NOT require all deps to be listed explicitly in BUILD files.
unowned_dependency_behavior = "error"
```

**Why `.../src` and `.../tests`, not `.../services/*`:** Library code lives under **`services/<name>/src/<package>/`**. If the source root were **`services/<name>/`**, Pants would map `src/api_gateway/foo.py` to imports like **`src.api_gateway.foo`**. Pointing the root at **`services/<name>/src`** yields **`api_gateway.foo`**, which matches normal src layout and **`pyproject`/`uv`** package names. **`tests/`** is a **sibling** of **`src/`**; **`python_tests(sources=["tests/**"])`** files must also sit under a declared source root, so add **`/services/*/tests`** and **`/modules/*/tests`**. (Alternatively, colocate tests under `src/` and rely only on the `.../src` roots—then adjust globs and team conventions accordingly.)

Each `services/<name>/` and `modules/<name>/` should have a `BUILD` file at the component root declaring `python_sources()` for `src/**` and, for tests, **`python_tests`** over `tests/**` (see below).

**Packages and `__init__.py`:** Prefer **regular packages** with an **`__init__.py`** in each directory under **`src/`** that is part of an import path (e.g. `src/api_gateway/__init__.py`). That keeps package boundaries clear for **importlib**, **mypy**, and Pants **dependency inference** (each module file maps to a package). **PEP 420** implicit **namespace packages** (omitting **`__init__.py`**) are valid Python but can make layout and inference less obvious; use them only when you intentionally split a namespace across trees. Avoid mixing styles inside the same package tree.

**`__defaults__` for reducing BUILD boilerplate:** When many services and modules share the same field values (e.g. `resolve="python-default"`), use Pants **`__defaults__`** in a parent `BUILD` file to set defaults for target types rather than repeating them in every component:

```python
# services/BUILD (or root BUILD)
__defaults__({
    python_sources: dict(resolve="python-default"),
    python_tests: dict(resolve="python-default"),
})
```

Component `BUILD` files then omit `resolve=` unless they override. See [__defaults__](https://www.pantsbuild.org/stable/docs/using-pants/key-concepts/targets-and-build-files#field-default-values).

### 3.2.1 Tests (pytest) in `services/` and `modules/`

- **Runner:** Use **`python_tests`** targets; Pants invokes **pytest** for these by default (`pants test` → pytest).
- **Layout:** Colocate **`tests/`** beside **`src/`** in each service or module (e.g. `services/api-gateway/tests/test_health.py`, `modules/shared-http/tests/test_client.py`). Follow pytest discovery: `test_*.py` or `*_test.py`. Ensure **`source_root_patterns`** include **`/services/*/tests`** and **`/modules/*/tests`** (see §3.2) so those files are under a root; otherwise **`python_tests`** globs and first-party mapping break.
- **`conftest.py`:** Put shared **fixtures** and pytest hooks for a component in **`tests/conftest.py`** (or under a subdirectory of **`tests/`**, e.g. **`tests/integration/conftest.py`** for scope-limited fixtures). Pytest discovers **`conftest.py`** automatically; Pants does not need a separate target. Include those paths in **`python_tests`** **`sources=`** (e.g. **`tests/**`** picks up **`tests/conftest.py`**); if you use a stricter glob, add **`tests/conftest.py`** (and any nested **`conftest.py`**) explicitly. Cross-component fixture reuse usually means importing from **`modules/`** or a small shared test utility package—not sharing a single **`conftest.py`** across unrelated **`services/`** trees.
- **Third-party:** For **services**, add `pytest` (and plugins) in the service **`pyproject.toml`** (e.g. optional dev group) and expose them to Pants via the same **`python_requirements`** / **`uv_requirements`** targets as runtime deps (see §3.2.2). For **modules**, follow the repo convention (per-component `pyproject.toml` or shared `3rdparty/python`).
- **BUILD sketch:**

```python
python_tests(
    name="tests",
    sources=["tests/**"],
    resolve="python-default",
)
```

- **Optional** repo-wide defaults in `pants.toml`, e.g. `[pytest] args = ["-vv"]`, `timeout`, or `install_from_resolve` if you isolate tool versions — see [pytest subsystem](https://www.pantsbuild.org/stable/reference/subsystems/pytest).

### 3.2.2 Service dependencies: uv + `pyproject.toml`

**Source of truth:** Each service owns a **`pyproject.toml`** at `services/<name>/pyproject.toml`. Declare dependencies with **[PEP 621](https://peps.python.org/pep-0621/)** (`[project]`, `[project.dependencies]`, optional `[project.optional-dependencies]` for dev/test extras). Use **[uv](https://docs.astral.sh/uv/)** to add and resolve dependencies locally (`uv add`, `uv sync`, etc.).

**Lockfile (uv):** Commit **`uv.lock`** beside that `pyproject.toml` (`uv lock` in the service directory) so **`uv sync`** / **`uv run`** use a deterministic resolution. Update it whenever **`pyproject.toml`** changes.

**Pants integration** (same directory as the service `BUILD` file): teach Pants the **same** third-party universe uv uses by generating **`python_requirement`** targets from **`pyproject.toml`**, not from a second hand-written list.

- **`python_requirements(..., source="pyproject.toml")`** — Reads **PEP 621** dependencies and optional extras ([`python_requirements`](https://www.pantsbuild.org/stable/reference/targets/python_requirements)). Point **`resolve=`** at the resolve used by that service’s **`python_sources`** / **`python_tests`** / **`docker_image`** (and any **`pex_binary`** if you add one).
- **`uv_requirements(..., source="pyproject.toml")`** — Reads **`[tool.uv]`** (e.g. **`dev-dependencies`**) and emits matching **`python_requirement`** targets ([`uv_requirements`](https://www.pantsbuild.org/stable/reference/targets/uv_requirements)). **Default:** declare **both** generators so test-only deps (pytest, etc.) listed under **`[tool.uv]`** participate in the same Pants resolve as runtime deps from **`[project]`**.

**Note:** In current Pants, **`uv_requirements`** parses **`pyproject.toml`**, not **`uv.lock`**. The way to avoid “two competing truths” is to treat **`pyproject.toml`** as the **only** place direct requirements are edited; **`uv.lock`** (uv’s format) and **`3rdparty/python/*.lock`** (Pex lockfile for Pants) are both **regenerated artifacts** from that file.

**Example `BUILD` fragment:**

```python
python_requirements(
    name="pyproject-deps",
    source="pyproject.toml",
    resolve="python-default",
)
uv_requirements(
    name="uv-pyproject-deps",
    source="pyproject.toml",
    resolve="python-default",
)
```

**Pants lockfiles (Pex):** Run **`pants generate-lockfiles`** so the path in **`[python.resolves]`** (e.g. **`3rdparty/python/default.lock`**) contains the pinned graph Pants uses for **`pants test`** / **`pants package`**. After changing **`pyproject.toml`**, run **`uv lock`** **and** **`pants generate-lockfiles`** (or your repo’s wrapper that runs both) so **`uv.lock`** and the Pex lockfile stay aligned. If they ever disagree, treat that as **drift**, not a choice between “winners”—re-resolve from **`pyproject.toml`**.

**Which file “wins” for which tool:** **`uv run`** / **`uv sync`** consume **`uv.lock`**. **`pants`** goals consume the **Pex** lockfile named in **`[python.resolves]`**. They should describe the **same** declared requirements; validate with **`uv lock --check`** in CI and by regenerating Pex lockfiles when requirements change.

### 3.2.3 Module dependencies and wheel publishing

Each module owns a **`pyproject.toml`** at `modules/<name>/pyproject.toml` with **[PEP 621](https://peps.python.org/pep-0621/)** metadata. This serves two purposes:

1. **Third-party deps for the module** — declared in `[project.dependencies]` and wired into Pants via **`python_requirements`** (same pattern as services, §3.2.2).
2. **Wheel publishing (optional)** — `pants package modules/<name>:…` can build a **wheel** (`python_distribution` target) for upload to an internal artifact repository (e.g. a private PyPI). Consumers outside the monorepo install the wheel as a normal package.

**Within the monorepo**, services consume modules as **first-party source** — Pants dependency inference resolves `import shared_http` to the module's `python_sources` target. Modules are **not** installed as packages inside the repo; they are imported directly from their source roots (§3.2).

**Layout and BUILD** (example for `modules/shared-http`):

```python
# modules/shared-http/BUILD
python_requirements(name=”pyproject-deps”, source=”pyproject.toml”, resolve=”python-default”)

python_sources(name=”lib”, sources=[“src/**”], resolve=”python-default”)

python_tests(name=”tests”, sources=[“tests/**”], resolve=”python-default”, dependencies=[“:lib”])

# Optional: only needed if you publish this module as a wheel
python_distribution(
    name=”shared-http-dist”,
    dependencies=[“:lib”],
    provides=python_artifact(name=”shared-http”, version=”0.1.0”),
)
```

**Lockfile:** If the module has third-party deps, commit **`uv.lock`** beside `pyproject.toml` and run **`uv lock`** + **`pants generate-lockfiles`** when deps change (same as services).

### 3.3 Resolves (lockfiles)

Use named resolves so services can share or split dependencies. Map each resolve name to a lockfile path under **`[python.resolves]`** (not a free-form `[python-default]` section — that is invalid TOML for Pants):

```toml
[python.resolves]
python-default = "3rdparty/python/default.lock"
```

**Interpreter constraints** for lockfiles and runs are set on **`[python]`** via `interpreter_constraints` (see §3.2). If a specific resolve needs a different range, use **`[python.resolves_to_interpreter_constraints]`** (see [Python subsystem reference](https://www.pantsbuild.org/stable/reference/subsystems/python#resolves_to_interpreter_constraints)).

**One resolve vs many:**

| Situation | Resolve strategy |
|-----------|-----------------|
| All services + modules share compatible deps | Single **`python-default`** resolve (start here) |
| Two services need **different versions** of the same package | **Split**: one resolve per incompatible group (one shared lockfile cannot satisfy both) |
| Different major framework versions (e.g. Django 4 vs 5) | **Split**: separate resolve per framework version |
| Conflicting transitive constraints that cannot be unified | **Split**: isolate the conflicting trees |
| Deliberate isolation (e.g. legacy vs new stack) | **Split**: separate resolve, document which services use which |

For each additional resolve: add a name + lockfile path in **`[python.resolves]`**, set **`resolve=`** on all **`python_requirements`/`uv_requirements`** + **`python_sources`** + **`python_tests`** targets in that group, and run **`pants generate-lockfiles`**. Document which services use which resolve in a comment in `pants.toml` or the service `BUILD` file.

**Optional:** On Pants versions that expose **`[python].lockfile_resolver`**, setting it to **`uv`** makes **`pants generate-lockfiles`** use uv’s resolver for the resolve step before materializing the Pex lockfile—often closer to **`uv lock`** than the default Pex resolver. Confirm against your **`pants_version`** docs.

Per-service optional overrides can use `parametrize` or **separate resolves** as above when dependency isolation is required.

### 3.4 Build and test commands (developer and CI)

| Action | Example command |
|--------|-------------------|
| Format + lint (Ruff) | `pants fmt ::` then `pants lint ::` (or `pants fmt lint ::`) |
| Typecheck (mypy) | `pants check ::` — requires `pants.backend.python.typecheck.mypy` and config (§3.1.2) |
| Test all (pytest) | `pants test ::` |
| Test one service | `pants test services/api-gateway::` |
| Test one module | `pants test modules/shared-http::` |
| **Run service locally (inner loop)** | `cd services/<name> && uv sync && uv run …` — see §3.7 |
| **Build service image (primary artifact)** | `pants package services/api-gateway:api-gateway-image` (name of `docker_image` target) |
| Build all service images | `pants package services::` (if `docker_image` targets are the only packageable under `services/`, or filter by tag) |

Internal steps (optional): materialize wheels or a staged tree for the **`Dockerfile`** if you use Pants to build artifacts the image copies in; the **deliverable** for runtime is always the **Docker image**.

### 3.5 Service images (required convention)

- Each service directory under `services/<name>/` defines **one** primary `docker_image(...)` target (convention: name it `<name>-image` or `image`).
- **Default pattern (venv):** the runtime image installs third-party dependencies into a **Python virtual environment** and copies first-party source (the service **and** any **modules** it depends on) alongside it. The process runs with the venv’s interpreter. **`pants package`** on the **`docker_image`** target builds that image. *Alternatives* such as a **`pex_binary`** copied into **`CMD`** are out of scope for this spec’s default; adopt them only with a team ADR.
- **CI:** `pants package services/<name>:<image-target>` then `docker tag` / `docker push` to your registry with an immutable tag (e.g. git SHA).
- **Infra / deploy:** Consume **image URI + tag** from CI; they do not build the image. **How** that is wired (Terraform, Helm, etc.) is **out of scope** here.

#### 3.5.1 How modules get into service images

Modules are **first-party source**, not PyPI packages. They are not installed via `uv sync`; instead, Pants stages their source files into the Docker build context alongside the service’s own code.

**Mechanism:** The service’s `docker_image` target depends (transitively) on module `python_sources` targets via the service’s `:lib` target. Pants collects all transitive Python sources, strips their source roots (§3.2), and places them in the build context. The **`Dockerfile`** then **`COPY`**s those directories into the image.

**Context layout:** With the default `context_root` (the service’s `BUILD` directory), Pants stages the context as:

```
Dockerfile
pyproject.toml          ← from files() target
uv.lock                 ← from files() target
api_gateway/            ← source-root-stripped from services/api-gateway/src/
  __init__.py
  main.py
shared_http/            ← source-root-stripped from modules/shared-http/src/
  __init__.py
  client.py
shared_db/              ← source-root-stripped from modules/shared-db/src/
  __init__.py
  connection.py
```

#### 3.5.2 Reference Dockerfile (service with module deps)

```dockerfile
FROM python:3.12-slim

# Install uv (pin to digest in production)
COPY --from=ghcr.io/astral-sh/uv:0.6 /uv /usr/local/bin/uv

WORKDIR /app

# Layer 1: third-party deps only (cached unless pyproject.toml or uv.lock changes)
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Layer 2: first-party source — service + modules (staged by Pants, source-root-stripped)
COPY api_gateway/ ./api_gateway/
COPY shared_http/ ./shared_http/
COPY shared_db/   ./shared_db/

# Ensure first-party packages are importable alongside the venv’s site-packages
ENV PYTHONPATH="/app"

EXPOSE 8000
CMD [".venv/bin/python", "-m", "uvicorn", "api_gateway.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

**Key points:**

- **Two-layer COPY** separates third-party install (slow, cached) from source (fast, changes often).
- **`PYTHONPATH="/app"`** ensures `import shared_http` resolves to `/app/shared_http/` — first-party modules are plain source directories, not installed packages.
- **Match `COPY` paths** to source-root-stripped names. If you add a new module dependency, add a corresponding `COPY` line. Pants will error at build time if you forget (the directory will be in the context but missing from the image).
- **`context_root`:** The default (`BUILD` file directory) works for this layout. If you need repo-root-relative paths in `COPY` (e.g. because you reference files outside the service tree via `files()` targets), set **`[docker].default_context_root = ""`** in `pants.toml` and adjust `COPY` paths accordingly. See [`docker_image`](https://www.pantsbuild.org/stable/reference/targets/docker_image) and **`context_root`** docs.

### 3.6 Deploy

Model **deploy** as high-level targets or pipeline steps that depend on **already-built service images**:

- **`docker_image`** (per service) → build locally/CI → push to registry (tag = git SHA).
- **`experimental-deploy` or custom `shell`** targets that run `kubectl`, `aws`, or other deploy steps — **specifics are out of scope** for this spec.

Keep deploy steps **idempotent** and **environment-scoped** (`dev` / `staging` / `prod`) via GitHub environments or workflow inputs.

### 3.7 Local development (inner loop)

Developers run services **locally** with **[uv](https://docs.astral.sh/uv/)** — **`uv run`**, not `pants run` or Docker Compose as the default app entrypoint for day-to-day coding.

- **Working directory:** `cd services/<name>/` (where **`pyproject.toml`** and **`uv.lock`** live).
- **Sync:** `uv sync` (or `uv sync --dev`) when dependencies change.
- **Run:** use **`uv run`** to execute the app or tooling with the environment uv resolves from that project, for example:
  - **`uv run python -m api_gateway`** (if your package exposes a `__main__` or module entry), or
  - **`uv run uvicorn api_gateway.main:app --reload`** (FastAPI / Starlette), or
  - any command defined under **`[project.scripts]`** in **`pyproject.toml`**, e.g. **`uv run my-service`**.
- **Modules:** Usually **`pants test modules/<name>::`**; if a module has its own **`pyproject.toml`** + **`uv.lock`**, you can use **`uv run`** from **`modules/<name>/`** like services.
- **Tests while iterating:** prefer **`pants test services/<name>::`** (or `modules/...`) for parity with CI; you may also run **`uv run pytest`** in that directory for a faster tight loop if desired.
- **Pants vs uv:** **`pants test`**, **`pants package`** (images), **`pants fmt`**, and **`pants lint`** (Ruff) match automation; **`uv run`** is the standard way to **start the service process** on a laptop with the same **`pyproject.toml`** / **`uv.lock`** inputs. Optionally **`uv run ruff format`** / **`uv run ruff check`** for quick edits if **`ruff`** is listed as a dev dependency.

Document concrete **`uv run`** commands per service in **`services/<name>/README.md`** (or `[project.scripts]`) so onboarding is copy-paste.

---

## 4. Docker environment for Pants

### 4.1 Purpose

- Same **Pants version**, **Python**, and optional **Terraform** CLI across laptops and CI.
- Optional: run all `pants` commands inside the container for parity with GitHub Actions.

### 4.2 `docker/pants-env/Dockerfile` (sketch)

- Base: official Python slim or Debian.
- Install: `curl`, `git`, `unzip`, `terraform` (pin version), `docker-cli` (if building images inside CI with DinD), and **[uv](https://docs.astral.sh/uv/)** (pin version) so developers can maintain each service’s **`pyproject.toml`** / **`uv.lock`** beside Pants.
- Install Pants via official bootstrap script; pin version with `PANTS_VERSION` or copy `pants.toml` `pants_version`.
- Set `WORKDIR` to repo mount point (e.g. `/workspace`).
- Default command: `bash` or `pants --version`.

### 4.3 Usage

```bash
docker build -t myorg/pants-env -f docker/pants-env/Dockerfile .
docker run --rm -v "$PWD":/workspace -w /workspace myorg/pants-env pants test ::
```

CI should **build or pull** the same image tag and run workflows inside it (see §8). (This “Pants env” image is separate from **service runtime images** built under `services/*/`.)

---

## 5. Sample Python module (`modules/`)

### 5.1 `modules/shared-http`

- **Role:** Small HTTP client helpers used by multiple services.
- **Layout:** `modules/shared-http/src/shared_http/__init__.py`, `client.py`; **`tests/`** with pytest files (e.g. `tests/test_client.py`); **`pyproject.toml`** with PEP 621 metadata and any third-party deps the module needs.
- **BUILD:** `python_requirements` (from `pyproject.toml`); `python_sources()`; **`python_tests(name="tests", sources=["tests/**"], ...)`** — runs via **pytest** under `pants test`. Optional **`python_distribution`** for wheel publishing (see §3.2.3).
- **In service images:** Pants stages `shared_http/` (source-root-stripped) into the Docker build context; the service `Dockerfile` copies it into the image (see §3.5.1).

### 5.2 `modules/shared-db`

- **Role:** DB connection utilities and migrations **interface** (actual migration execution may live in a service).
- **Layout:** `modules/shared-db/src/shared_db/`; **`tests/`** with pytest for unit tests (use fixtures/mocks; optional integration tests behind markers); **`pyproject.toml`** for metadata and deps.

Modules must **not** import from `services/`. Within the monorepo, services consume modules as **first-party source** (direct imports via Pants dependency inference). Modules can **optionally** be packaged as **wheels** (`python_distribution` target) and published to an artifact repository for consumers outside the monorepo (see §3.2.3).

---

## 6. Sample Python services (`services/`)

Every service’s **build output** is a **Docker image** (`docker_image` target). Default pattern (§3.5): a **`Dockerfile`** that installs third-party deps into a **venv** with **`uv sync --frozen`** and copies first-party source (service + modules) alongside it. See §3.5.1 for how modules enter the build context and §3.5.2 for a reference Dockerfile.

### 6.1 `services/api-gateway`

- **Role:** HTTP API (e.g. FastAPI or Starlette).
- **Local run:** from `services/api-gateway/`, **`uv run`** (e.g. **`uv run uvicorn api_gateway.main:app --reload`**) — see §3.7.
- **Depends on:** `modules/shared-http`, `modules/shared-db` (example).
- **Tests:** **`tests/`** with **pytest** (API tests with `httpx`/`TestClient`, etc.); `python_tests` in `BUILD`.
- **Dependencies:** **`pyproject.toml`** + **`uv.lock`**; **`python_requirements`** and **`uv_requirements`** (both **`source="pyproject.toml"`**, same **`resolve=`**) in `BUILD` so Pants includes runtime and **`[tool.uv]`** deps in the service resolve (see §3.2.2).
- **BUILD sketch** (same directory as **`Dockerfile`**; addresses are illustrative—adjust **`//modules/...`** to your repo):

```python
python_requirements(name="pyproject-deps", source="pyproject.toml", resolve="python-default")
uv_requirements(name="uv-pyproject-deps", source="pyproject.toml", resolve="python-default")

python_sources(
    name="lib",
    sources=["src/**"],
    resolve="python-default",
    dependencies=[
        "//modules/shared-http:lib",
        "//modules/shared-db:lib",
    ],
)

python_tests(name="tests", sources=["tests/**"], resolve="python-default", dependencies=[":lib"])

# Expose pyproject.toml and uv.lock to the Docker build context so the
# Dockerfile can run `uv sync` for third-party deps. These are NOT used by
# python_requirements (which reads pyproject.toml via its own mechanism).
files(name="service-manifests", sources=["pyproject.toml", "uv.lock"])

docker_image(
    name="api-gateway-image",
    source="Dockerfile",
    dependencies=[
        ":lib",               # service source + transitive module sources (§3.5.1)
        ":service-manifests",  # pyproject.toml + uv.lock for `uv sync` in Dockerfile
    ],
    image_tags=["latest"],
)
```

**Wiring:** [`docker_image`](https://www.pantsbuild.org/stable/reference/targets/docker_image) uses **`source=`** for the **`Dockerfile`** (defaults to **`Dockerfile`** next to the `BUILD` file). **`dependencies=`** pulls targets into the **build context** (Pants stages their content for **`COPY`**):

- **`:lib`** — the service's `python_sources`, which transitively includes module sources (`//modules/shared-http:lib`, etc.). Pants strips source roots (§3.2), so `shared_http/`, `shared_db/`, and `api_gateway/` appear as top-level directories in the context.
- **`:service-manifests`** — the `files` target for **`pyproject.toml`** and **`uv.lock`**, needed by `uv sync` in the Dockerfile for third-party deps.

The Dockerfile `COPY` paths must match the source-root-stripped names Pants emits. See §3.5.1 for the full context layout and §3.5.2 for a reference Dockerfile. **`pants package services/api-gateway:api-gateway-image`** builds the image.

### 6.2 `services/worker`

- **Role:** Background consumer (e.g. queue worker).
- **Local run:** from `services/worker/`, **`uv run`** the worker entrypoint (see §3.7).
- **Depends on:** `modules/shared-db` only (illustrates different dependency sets); **third-party** list lives in this service’s **`pyproject.toml`** (uv).
- **Tests:** **`tests/`** with **pytest** for handler/worker logic.
- **Build output:** **`docker_image`** (e.g. `worker-image`) same as api-gateway.
- **Independent:** No Python imports from `api-gateway`.

---

## 7. Sample Terraform / infra (`infra/`)

**Illustrative only.** Section 7 does **not** prescribe state backends, cloud provider, or apply workflow; those are **out of scope** for this spec (see Scope). The examples below show how **folders** and **inputs** might relate in principle.

### 7.1 Independent: `infra/network`

- Example: VPC, subnets, NAT. No inputs from application builds.
- **How** you run Terraform (CLI, CI job, Pants) and **where state is stored** are out of scope here.

### 7.2 Service-coupled: `infra/apps/api-gateway`

- Example variables: `container_image` (registry URL + tag from CI after `pants package services/api-gateway:api-gateway-image` and `docker push`).
- Example resources: ECS service, ALB, IAM — illustrative. Infra does **not** import Python; it may receive **strings** (image tag, region) from CI.

### 7.3 Infra-on-infra: `infra/composite`

- Example: one stack reads another’s outputs via `terraform_remote_state`, or:

```hcl
module "network" {
  source = "../network"
  # ...
}
```

- Ordering (which stack applies first) and **backend choice** are **implementation decisions** documented outside this spec.

---

## 8. GitHub Actions CI/CD

### 8.1 Principles

- **Single workflow file** or split `ci.yml` (PR) vs `deploy.yml` (main/tags).
- Jobs run inside **`container: image: ...`** matching `docker/pants-env`, or use `actions/cache` for Pants LRU + tool install if you prefer native runners.
- **Secrets:** As required by your deployment and (if applicable) infra tooling — via GitHub Environments or similar. **Terraform credentials and state access** are out of scope for this spec.

### 8.2 Typical `ci.yml` stages

1. **Checkout** (fetch depth 0 if you use changed-files with Pants).
2. **Setup** Pants (or use prebuilt image with Pants).
3. **Changed files vs full tree:** Use **`pants --changed-since=<ref> ...`** in PRs to scope work; on **`main`** you may run full **`::`** for maximum confidence. See [changed](https://www.pantsbuild.org/stable/reference/subsystems/changed).
4. **`--changed-since` and Docker images:** **`--changed-since` alone** selects targets whose **sources** changed. If only a **`modules/`** tree changes, **service** **`docker_image`** targets may not appear “changed” even though they **depend** on that module. For **`pants package`**, add **`--changed-dependents`** so **dependents** of changed targets are included—otherwise CI might skip rebuilding images that embed or import updated shared code. **Start with `--changed-dependents=direct`**; escalate to **`transitive`** only if your dependency chains are deeper than one hop (e.g. module A → module B → service image). **`transitive`** on a large repo can select nearly everything, negating the benefit of `--changed-since`. Example: **`pants --changed-since=origin/main --changed-dependents=direct package ::`** (or combine with **`filter --filter-target-type=docker_image`** if you only need images). [Advanced target selection](https://www.pantsbuild.org/stable/docs/using-pants/advanced-target-selection) has the full story.
5. **Quality and tests:** **`pants fmt ::`**, **`pants lint ::`** (Ruff), **`pants check ::`** (mypy, if enabled), **`pants test ::`** — often with the same **`--changed-since`** / **`--changed-dependents`** strategy as above so work matches the diff.
6. **Infra (optional in CI):** If you maintain Terraform in this repo, you may run `fmt` / `validate` / `plan` on `infra/**` in PRs; **`apply` and state backends** are **out of scope** here — define them in your infra runbooks.

### 8.3 Deploy workflow

- **`pants package`** on each service’s `docker_image` target, then push those images; pass **immutable tag** (SHA) to your release or infra pipeline.
- **How** infra is applied (Terraform, Helm, etc.) and **in what order** is **out of scope** for this spec.

### 8.4 Caching

Pants and its subprocesses write caches in two main places; mirror both in CI for good hit rates.

| Location | Role |
|----------|------|
| **`.pants.d/`** (repo root) | Workspace store: **LMDB** process cache, local execution state. **Do not commit** (see §2.1). Often the largest win when cached in CI **from the same job working directory** across runs. |
| **`~/.cache/pants/`** (user home) | Tool cache: downloaded **PEX**, interpreters, and other bootstrapped binaries. On ephemeral runners, restoring this avoids re-downloading tools every job. |

**GitHub Actions `actions/cache` (illustrative):** cache paths **`~/.cache/pants`** and **`.pants.d`**, with a **key** that invalidates when tooling inputs change—e.g. hash of **`pants.toml`** (at least **`pants_version`**), **`pants.ci.toml`** if present, **`3rdparty/python/*.lock`**, and the runner OS label; use **`restore-keys`** for partial matches if you accept occasional stale-tool risk. Add **uv**/**pip** caches separately if workflows install packages outside Pants (e.g. **`~/.cache/uv`**). Revisit keys whenever **`pants_version`**, Python version, or lockfiles change (see §10).

**Important:** **`.pants.d/`** contains LMDB stores that are sensitive to Pants version changes. **Always include `pants_version` in your cache key** so a version bump invalidates the cache. Restoring a `.pants.d/` written by a different Pants version can cause hard-to-debug failures (corrupt cache entries, phantom target errors). If you see unexplained Pants errors after a version bump in CI, clearing this cache is the first thing to try.

---

## 9. Checklist for implementers

- [ ] Add **`.gitignore`** at the repo root covering **`.pants.d/`**, **`dist/`**, Python caches, **`.venv/`**, and other local artifacts (see §2.1).
- [ ] Add `pants.toml` with `pants_version`, **`backend_packages`** including **`pants.backend.python.lint.ruff.check`** and **`pants.backend.python.lint.ruff.format`** (Pants 2.21+; use `experimental` prefix on older versions), **`[ruff]`** options, source roots, and lockfile path; add **`[tool.ruff]`** (and related tables) to **`pyproject.toml`** at repo or service level.
- [ ] **mypy (recommended):** Enable **`pants.backend.python.typecheck.mypy`**, configure **`[mypy]`** in **`pants.toml`** and **`[tool.mypy]`** (plus **`[[tool.mypy.overrides]]`** as needed) in **`pyproject.toml`**, add **`mypy`** / **stub** packages to the relevant resolve, run **`pants generate-lockfiles`** if you use a tool resolve, and run **`pants check ::`** in dev/CI (see §3.1.2).
- [ ] Per **service**: add **`pyproject.toml`** + **`uv.lock`** (uv), **`python_requirements`** and **`uv_requirements`** (both from **`pyproject.toml`**, same **`resolve=`**) in `BUILD`, then **`uv lock`** and **`pants generate-lockfiles`** whenever dependencies change. Per **module**: add **`pyproject.toml`** with PEP 621 metadata and third-party deps, **`python_requirements`** in `BUILD`, optional **`python_distribution`** for wheel publishing (see §3.2.3). Ensure **pytest** (and plugins) are declared where tests live (often **`[tool.uv].dev-dependencies`**).
- [ ] Create at least two modules and two services with **explicit** BUILD dependencies; each service has a **`docker_image`** target and a **`Dockerfile`** (or inline instructions) so `pants package` yields the runtime image.
- [ ] Document **local run** for each service: **`uv run`** commands (and optional **`[project.scripts]`**) in **`services/<name>/README.md`**, per §3.7.
- [ ] Add `docker/pants-env/Dockerfile` and document `docker run` for local Pants.
- [ ] Add `infra/` layout samples if desired (optional; **Terraform implementation and state strategy** are **out of scope** — document separately).
- [ ] Add `.github/workflows/ci.yml` running **fmt** + **lint** (Ruff), **`pants check`** (mypy, if enabled), test, package; optional deploy workflow.
- [ ] Add **onboarding documentation** for new **services**, **modules**, and **infra** (per §11): either expand **`services/README.md`**, **`modules/README.md`**, **`infra/README.md`**, or add **`docs/`** pages linked from the root **`README.md`**.

---

## 10. Version pinning

- Pin **Pants** in `pants.toml` (`pants_version`).
- Pin **Ruff** via **`[ruff].version`** in `pants.toml` (Pants-downloaded binary for `fmt` / `lint`).
- Pin **mypy** via **`[mypy].version`** in `pants.toml` when using the mypy backend, and align **`[tool.mypy] python_version`** / **`warn_unused_ignores`** with your **`interpreter_constraints`**.
- Pin **Python** via `interpreter_constraints` and the Docker image.
- Pin **uv** with **`[tool.uv] required-version`** in `pyproject.toml` (see [uv settings](https://docs.astral.sh/uv/reference/settings/)) and/or install a fixed **uv** release in CI and the dev container.
- If the Pants dev image includes the Terraform **CLI** for local convenience, pin that binary’s version in `docker/pants-env/Dockerfile`. **Terraform language versioning, providers, and state** for real environments are **out of scope** for this spec.
- Pin **base images** in each service’s `Dockerfile` / `docker_image` targets with digest when possible (including the Pants dev image in `docker/pants-env/`).

**Example pins** (illustrative — use current stable versions at time of implementation):

```toml
# pants.toml
[GLOBAL]
pants_version = "2.24.0"

[ruff]
version = "0.9.x"

[mypy]
version = "1.14.x"
```

```toml
# pyproject.toml (root or per-service)
[tool.uv]
required-version = ">=0.6.0"
```

This keeps builds, tests, and deploys repeatable across developers and CI.

---

## 11. Documentation for new services, modules, and infra

Implementations of this spec **must** include **onboarding documentation** so engineers can add new components without reverse-engineering the repo. Use one convention repo-wide.

### 11.1 Where to put it

Either:

- **Per-area READMEs** — extend **`services/README.md`**, **`modules/README.md`**, and **`infra/README.md`** (already shown in §2) with “Creating a new …” sections, **or**
- **A `docs/` tree** — e.g. **`docs/new-service.md`**, **`docs/new-module.md`**, **`docs/new-infra.md`**, linked from the repository **root `README.md`**.

The content below is a **checklist of topics** those documents should cover; adapt depth to your team size and review process.

### 11.2 New service

Document at least:

- Directory layout under **`services/<name>/`** (`pyproject.toml`, **`uv.lock`**, **`src/`**, **`tests/`**, **`Dockerfile`**, **`BUILD`**).
- Declaring dependencies: **`python_requirements`** + **`uv_requirements`** (**`source="pyproject.toml"`**), **`resolve=`**, then **`uv lock`** and **`pants generate-lockfiles`** (§3.2.2, §3.3).
- First-party targets: **`python_sources`**, **`python_tests`**, **`files`** for **`pyproject.toml`/`uv.lock`**, **`docker_image`** and **`source="Dockerfile"`** (§3.5, §6.1).
- **BUILD** dependencies to **`modules/`** (explicit addresses); **no** imports from other **`services/`** unless an ADR allows it (§2.2).
- Smoke commands: **`pants test services/<name>::`**, **`pants package …:<image>`**; optional CI registration (§8).
- Link to **§3.7** for local **`uv run`** and per-service **`README.md`** expectations.

### 11.3 New module

Document at least:

- Layout under **`modules/<name>/`** (**`pyproject.toml`**, **`src/<package>/`**, **`tests/`**, **`BUILD`**), **`__init__.py`** convention (§3.2), **source roots** (§3.2).
- **`pyproject.toml`** with PEP 621 metadata and third-party deps; **`python_requirements`** in `BUILD` (§3.2.3).
- **`python_sources`** / **`python_tests`** and how **services** declare **`dependencies=[...]`** on the module target (§2.2).
- How modules appear in **service Docker images**: Pants stages source-root-stripped directories into the build context (§3.5.1).
- **Optional wheel publishing**: add **`python_distribution`** target if the module is consumed outside the monorepo (§3.2.3).
- **`pants test modules/<name>::`**; shared **pytest** fixtures (**`conftest.py`**, §3.2.1).
- Rules: modules **must not** import **`services/`**; acyclic dependencies between modules (§2.2).

### 11.4 New infra stack

Document at least:

- Choosing a path under **`infra/`** (e.g. **`infra/apps/<service>/`**, **`infra/network/`**) and naming **`BUILD`** / Terraform entrypoints (§7).
- **Inputs** the stack expects (e.g. **container image** URI + tag from CI, region, environment) and how they map to **variables**—without duplicating **state backend**, **IAM**, or **apply** procedures (those belong in a **platform / infra runbook** per Scope).
- Relationship to **service builds**: image tag produced by **`pants package`** on the matching **`docker_image`** target (§3.6, §7.2).
- Where to find **Terraform** specifics (remote state, workspaces, CI apply): **out of scope** for this spec—link to the team’s infra docs.

### 11.5 Cross-cutting

- Link to **`specs/01-monorepo-pants.md`** as the architectural baseline.
- When exceptions are needed (extra resolve, cross-service import), point to your **ADR** or review process.
