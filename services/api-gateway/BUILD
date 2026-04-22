python_sources(
    name="lib",
    sources=["src/**/*.py", "!src/**/test_*.py", "!src/**/*_test.py"],
    dependencies=[
        "//modules/shared-http:lib",
        "//modules/shared-db:lib",
    ],
)

python_tests(name="tests", sources=["src/**/test_*.py", "src/**/*_test.py"], dependencies=[":lib"])

files(name="service-manifests", sources=["pyproject.toml", "uv.lock"])

files(name="source-files", sources=["src/**/*.py", "!src/**/test_*.py", "!src/**/*_test.py"])
relocated_files(
    name="docker-source",
    files_targets=[":source-files"],
    src="services/api-gateway/src",
    dest="",
)

docker_image(
    name="api-gateway-image",
    source="Dockerfile",
    dependencies=[
        ":docker-source",
        "//modules/shared-http:docker-source",
        "//modules/shared-db:docker-source",
        ":service-manifests",
    ],
    image_tags=["latest"],
)
