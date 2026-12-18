# AeroTwin
An offline laboratory for synthetic cockpit sensing. Experimental use only. See [implementation status](docs/implementation-status.md) and [blueprint](docs/blueprint.md).
Use CPython 3.12 in a new virtual environment at the repository root.

```sh
python -m pip install -r requirements.lock
python -m pip install --no-build-isolation --no-deps -e .
aerotwin doctor
ruff check .
pytest -q
```
