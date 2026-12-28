import os
import sys
from pathlib import Path
PROJECT_ROOT = Path.home() / "llamatel-crisis-lifeline-pipeline"
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from prefect.runner.storage import GitRepository
from orchestration.flows.main_flow import main_flow

if __name__ == "__main__":
    # Run a reviewed commit, not whatever is on the default branch at run time.
    commit = os.environ.get("DEPLOY_COMMIT")
    if not commit:
        sys.exit("Set DEPLOY_COMMIT to the full SHA of the commit to deploy.")

    main_flow.from_source(
        source=GitRepository(
            url="https://github.com/lauosgom/llamatel-crisis-lifeline-pipeline.git",
            commit_sha=commit,
        ),
        entrypoint="orchestration/flows/main_flow.py:main_flow"
    ).deploy(
        name="llamatel-monthly",
        work_pool_name="my-work-pool",
        cron="0 8 1 * *",
        tags=["llamatel", "monthly"]
    )
