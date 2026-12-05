from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
KGS = FIXTURES / "1032645681.las"
FORGE = FIXTURES / "A1008700.01_University_of_Utah_Forge_R08_L001Up_TB_TCOM.las"
ALL_LAS = sorted(FIXTURES.glob("*.las"))


@pytest.fixture
def fixtures_dir() -> Path:
    return FIXTURES
