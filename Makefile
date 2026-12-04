.PHONY: clean docs lint test coverage check-versions check-install-docs sdist demo-build demo-up demo-shell demo-down demo-reset

# All tests/python/dependency commands run inside the dev container, not
# on the host - see the hard rule in CLAUDE.md.
RUN = docker compose run --rm web

help:
	@echo "clean - remove build and Python artifacts"
	@echo "docs - build the documentation"
	@echo "lint - run ruff"
	@echo "test - run tests"
	@echo "coverage - check code coverage"
	@echo "check-versions - check Python versions are consistent across the project"
	@echo "check-install-docs - check install docs pin the current release tag"
	@echo "sdist - package"
	@echo "demo-build - build the demo dev container image"
	@echo "demo-up - run the demo site at http://localhost:8001"
	@echo "demo-shell - shell into the demo dev container"
	@echo "demo-down - stop and remove the demo container"
	@echo "demo-reset - wipe the demo db and uploaded media for a clean re-seed"

clean:
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info/
	rm -rf *.egg/
	find . -name '*.pyc' -exec rm -f {} +
	find . -name '*.pyo' -exec rm -f {} +
	find . -name '*~' -exec rm -f {} +
	rm -f coverage.xml
	rm -rf .coverage
	rm -rf .pytest_cache
	rm -rf .ruff_cache

lint:
	$(RUN) ruff check tinycontent tests demo
	$(RUN) ruff format --check tinycontent tests demo

test:
	$(RUN) pytest

check-versions:
	$(RUN) python scripts/check_python_versions.py

check-install-docs:
	$(RUN) python scripts/check_install_docs.py

coverage:
	$(RUN) pytest --cov=tinycontent --cov-report=term-missing

# There is deliberately no "release" target: this package is never
# published to PyPI (the django-tinycontent name there belongs to the
# original, unmaintained project). Releases are GitHub releases only, and
# users install from a release tag - see docs/installation.rst.

sdist: clean
	$(RUN) python -m build
	ls -l dist

docs:
	$(RUN) sh -c "cd docs && sphinx-build -W -b html . _build/html"

# These operate on the compose lifecycle itself (not Python/tests/deps), so
# unlike the targets above they don't go through $(RUN).
demo-build:
	docker compose build

demo-up:
	docker compose up web

demo-shell:
	docker compose run --rm web sh

demo-down:
	docker compose down

demo-reset:
	rm -f demo/db.sqlite3
	git clean -fdx -- demo/media
