"""Apply the Foundation database baseline with the PostgreSQL client."""

import subprocess
from pathlib import Path

BASELINE = Path(__file__).resolve().parents[2] / "migrations" / "001_enable_postgis.sql"


def main() -> None:
    # psql reads standard libpq environment variables and credentials.
    subprocess.run(
        ["psql", "-X", "--set=ON_ERROR_STOP=1", "--single-transaction", "--file", str(BASELINE)],
        check=True,
    )


if __name__ == "__main__":
    main()
