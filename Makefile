PYTHON ?= python3
VENV ?= .venv
BIN = $(VENV)/bin

.PHONY: help venv test coverage install develop docs docs-serve clean contrib-install

help:
	@echo "Available targets:"
	@echo "  help            Show this help message"
	@echo "  venv            Create virtual environment at $(VENV)"
	@echo "  install         Install package into $(VENV)"
	@echo "  develop         Install package in editable mode with test and doc dependencies"
	@echo "  test            Run test suite"
	@echo "  coverage        Run test suite with coverage reporting"
	@echo "  docs            Build documentation"
	@echo "  docs-serve      Serve documentation locally"
	@echo "  clean           Remove build, test, and coverage artifacts"
	@echo "  contrib-install Install packages located in contrib/"

venv: $(BIN)/activate

$(BIN)/activate:
	$(PYTHON) -m venv $(VENV)

test: venv
	$(BIN)/pytest tests/

coverage: venv
	$(BIN)/pytest tests/ --cov=diecutter --cov-report=term-missing

install: venv contrib-install
	$(BIN)/pip install .

develop: venv contrib-install
	$(BIN)/pip install -e ".[test,docs]"

docs: venv
	$(BIN)/mkdocs build

docs-serve: venv
	$(BIN)/mkdocs serve

clean:
	rm -rf build/ dist/ *.egg-info/ .coverage htmlcov/ .pytest_cache/ site/

# >>> marlo contrib (repoctl)
.PHONY: contrib-install
contrib-install: venv
	@if [ -d contrib ]; then \
	  for d in contrib/*; do \
	    [ -d "$$d" ] || continue; \
	    case "$$d" in contrib/.repoindex) continue ;; esac; \
	    if [ -f "$$d/pyproject.toml" ] || [ -f "$$d/setup.py" ]; then \
	      $(BIN)/pip install -e "$$d"; \
	    fi; \
	  done; \
	fi
# <<< marlo contrib
