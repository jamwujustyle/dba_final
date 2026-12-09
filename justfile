host_python := if os() == "windows" { "python" } else { "python3" }
venv_python := if os() == "windows" { ".venv/Scripts/python.exe" } else { ".venv/bin/python" }
python := env("CAMPUS_PYTHON", host_python)

default:
    @just --list

# Run the primary desk in the foreground. Ctrl+C stops it.
run:
    {{python}} app.py

# Verify lending rules against the selected primary database.
check:
    {{python}} verify.py

# Compare the original sample with the expected report rows.
check-sample:
    {{python}} verify.py --sample

# Install the optional PostgreSQL driver in a local virtual environment.
setup-postgres:
    {{host_python}} -m venv .venv
    {{venv_python}} -m pip install -r requirements-postgres.txt
