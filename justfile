python := if os() == "windows" { "python" } else { "python3" }

check: lint test package

lint:
    ruff check .
    ruff format --check .
    typos
    actionlint
    zizmor --offline --min-severity high .

test:
    {{python}} -S -m unittest -v

package:
    {{python}} -I -S package_system.py
    {{python}} -I -S check_boundaries.py
