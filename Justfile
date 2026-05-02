# Veille Conseil Québec - recettes Just (https://github.com/casey/just)
# Prérequis : https://just.systems/ et Python 3.11+ dans le PATH (ou .venv activé).

default:
    @just --list

# Installation éditable avec dépendances de développement
install:
    python -m pip install -e ".[dev]"

# Tests (arguments optionnels : just test tests/test_parser.py -q)
test *args:
    python -m pytest {{args}}

# Analyse statique sans modifier les fichiers
lint:
    python -m ruff check .
    python -m ruff format --check .

# Formatage et corrections automatiques Ruff
fmt:
    python -m ruff format .
    python -m ruff check --fix .

# Vérification statique des types
typecheck:
    python -m mypy src tests

# Lint + types + tests
check: lint typecheck test

# Même séquence que .github/workflows/ci.yml (parité locale)
ci: check

# Hooks pre-commit sur tout le dépôt (lancer pre-commit install une fois)
pre-commit:
    pre-commit run --all-files
