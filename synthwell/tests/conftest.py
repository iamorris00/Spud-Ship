import os
from pathlib import Path

import pandas as pd
import pytest
import yaml

from synthwell.pipeline import generate

SEED = int(os.environ.get("SYNTHWELL_TEST_SEED", "42"))  # other seeds: same physics, other noise


@pytest.fixture(scope="session")
def out(tmp_path_factory) -> Path:
    d = tmp_path_factory.mktemp("sw42")
    generate(SEED, d)
    return d


@pytest.fixture(scope="session")
def planted(out) -> dict:
    return yaml.safe_load((out / "planted_defects.yaml").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def logs(out) -> pd.DataFrame:
    return pd.read_parquet(out / "SW-1_openhole.parquet")


@pytest.fixture(scope="session")
def truth(out) -> pd.DataFrame:
    return pd.read_parquet(out / "SW-1_openhole_truth.parquet")
