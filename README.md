# NearCollab

Mobile-first marketplace for Indian local businesses to discover and book nearby creators.

## Run Foundation locally

Use Python 3.12 from the repository root.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 3000
```

Open http://127.0.0.1:3000/ for the landing page or run
`curl -fsS http://127.0.0.1:3000/health` for the liveness check.
The landing page and liveness check run independently of the database.
The locality picker previews the selection. The booking card is demo data, with a generated creator photo and a storefront crop from the V2 board.
Run `python -m unittest discover -s tests` to check the Lambda entrypoint locally.

## Initialize PostgreSQL/PostGIS

Use a PostgreSQL server with the matching PostGIS package installed and an
existing database. Run the baseline with a role permitted to create the PostGIS
extension in that database. The command uses the usual PostgreSQL client
settings, such as `PGHOST`, `PGPORT`, `PGUSER`, and `PGDATABASE`.

```sh
python -m app.db.migrate
psql -X -v ON_ERROR_STOP=1 -c 'SELECT PostGIS_Full_Version();'
```

The baseline runs in one transaction and can be reapplied. It enables PostGIS
for the target database. Business tables begin with their respective milestones.

## Build the Lambda package

With AWS SAM CLI, Make, and Python 3.12 available, run from the repository root.

```sh
sam validate --lint
sam build
```

The build places the FastAPI application, Jinja templates, and static assets in
the Foundation function artifact.

## Project docs

- [Repository instructions](AGENTS.md)
- [Development workflow](docs/AI-WORKFLOW.md)
- [Product requirements](docs/NearCollab-PRD.md)
- [System design](docs/NearCollab-SSD.md)
- [Process and data contract](docs/NearCollab-Process-and-Data-Contract.md)
- [Current mobile and desktop UI references](docs/ui-reference-v2/README.md)
