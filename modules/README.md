# Modules

Shared Python libraries under `modules/`. Services import modules as first-party source — Pants dependency inference resolves imports directly.

## Creating a new module

1. **Create the directory:**
   ```
   modules/<name>/
   ├── BUILD
   ├── pyproject.toml
   ├── uv.lock              # if module has third-party deps
   └── src/<package_name>/
       ├── __init__.py
       ├── ...
       └── test_*.py         # colocated tests
   ```

2. **`pyproject.toml`** — PEP 621 metadata + third-party deps. Needed for wheel publishing and `uv sync`.

3. **Third-party deps for Pants:** add new packages to `3rdparty/python/requirements.txt` and run `pants generate-lockfiles`.

4. **`BUILD`:**
   ```python
   python_sources(
       name="lib",
       sources=["src/**/*.py", "!src/**/test_*.py", "!src/**/*_test.py"],
   )

   python_tests(
       name="tests",
       sources=["src/**/test_*.py", "src/**/*_test.py"],
       dependencies=[":lib"],
   )

   # Optional: only if publishing as a wheel
   python_distribution(
       name="<name>-dist",
       dependencies=[":lib"],
       provides=python_artifact(name="<name>", version="0.1.0"),
   )
   ```

5. **Services declare the dependency** in their `BUILD`:
   ```python
   python_sources(name="lib", sources=["src/**/*.py", ...], dependencies=[
       "//modules/<name>:lib",
   ])
   ```

6. **In Docker images:** Pants stages `<package_name>/` (source-root-stripped) into the build context. Add a `COPY <package_name>/ ./<package_name>/` line in the service Dockerfile.

## Rules

- Modules must **not** import from `services/`.
- Module-to-module dependencies must be acyclic.
- Use `__init__.py` in every package directory (prefer regular packages).
