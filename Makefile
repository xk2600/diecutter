.PHONY: test coverage install develop docs docs-serve clean contrib-install

test:
	pytest tests/

coverage:
	pytest tests/ --cov=diecutter --cov-report=term-missing

install: contrib-install
	pip install .

develop: contrib-install
	pip install -e ".[test,docs]"

docs:
	mkdocs build

docs-serve:
	mkdocs serve

clean:
	rm -rf build/ dist/ *.egg-info/ .coverage htmlcov/ .pytest_cache/

# >>> marlo contrib (repoctl)
.PHONY: contrib-install
contrib-install:
	@if [ -d contrib ]; then \
	  for d in contrib/*; do \
	    [ -d "$$d" ] || continue; \
	    case "$$d" in contrib/.repoindex) continue ;; esac; \
	    if [ -f "$$d/pyproject.toml" ] || [ -f "$$d/setup.py" ]; then \
	      pip install -e "$$d"; \
	    fi; \
	  done; \
	fi
# <<< marlo contrib
