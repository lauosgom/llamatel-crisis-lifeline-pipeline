import subprocess
from pathlib import Path
from prefect import task, get_run_logger

DBT_BIN = Path.home() / "llamatel-crisis-lifeline-pipeline" / "transform" / ".venv" / "bin" / "dbt"
DBT_PROJECT_DIR = Path.home() / "llamatel-crisis-lifeline-pipeline" / "transform"

@task(name="run-dbt", retries=1, retry_delay_seconds=60)
def dbt_task() -> None:
    # dbt authenticates through its own profile (~/.dbt/profiles.yml)
    # run seeds first
    result_seed = subprocess.run(
        [str(DBT_BIN), "seed"],
        cwd=str(DBT_PROJECT_DIR),
        capture_output=True,
        text=True
    )
    print("SEED STDOUT:", result_seed.stdout)
    print("SEED STDERR:", result_seed.stderr)
    
    result = subprocess.run(
        [str(DBT_BIN), "run"],
        cwd=str(DBT_PROJECT_DIR),
        capture_output=True,
        text=True
    )
    print("STDOUT:", result.stdout)
    print("STDERR:", result.stderr)
    if result.returncode != 0:
        raise Exception(result.stdout + result.stderr)

    # data tests: warn-severity tests exit 0, so a warning does not fail the flow.
    # Surface it in the run logs (and as a Prefect warning) so it can be alerted on.
    result_test = subprocess.run(
        [str(DBT_BIN), "test"],
        cwd=str(DBT_PROJECT_DIR),
        capture_output=True,
        text=True
    )
    print("TEST STDOUT:", result_test.stdout)
    print("TEST STDERR:", result_test.stderr)
    logger = get_run_logger()
    if result_test.returncode != 0:
        logger.error("dbt test reported failures:\n" + result_test.stdout)
    elif " WARN " in result_test.stdout:
        logger.warning("dbt test reported warnings (e.g. naturaleza/inicio missing):\n" + result_test.stdout)
