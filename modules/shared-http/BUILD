python_sources(name="lib", sources=["src/**/*.py", "!src/**/test_*.py", "!src/**/*_test.py"])

python_tests(name="tests", sources=["src/**/test_*.py", "src/**/*_test.py"], dependencies=[":lib"])

files(name="source-files", sources=["src/**/*.py", "!src/**/test_*.py", "!src/**/*_test.py"])
relocated_files(
    name="docker-source",
    files_targets=[":source-files"],
    src="modules/shared-http/src",
    dest="",
)

python_distribution(
    name="shared-http-dist",
    dependencies=[":lib"],
    provides=python_artifact(name="shared-http", version="0.1.0"),
)
