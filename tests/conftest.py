import pytest

from bioharness.cli import main
from bioharness.config import load_config


@pytest.fixture(scope="session")
def demo_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp("demo")
    assert main(["demo", str(d), "--client", "none"]) == 0
    return d


@pytest.fixture(scope="session")
def cfg(demo_dir):
    return load_config(demo_dir / "harness.yaml")


@pytest.fixture(scope="session")
def engine(cfg):
    from bioharness.data.engine import DataEngine

    return DataEngine(cfg)


@pytest.fixture(scope="session")
def store(cfg):
    from bioharness.provenance.store import ProvenanceStore

    return ProvenanceStore(cfg.runs_dir)


IL6_SQL = (
    "SELECT s.sample_id, s.treatment, e.log2_cpm FROM expression e JOIN samples s USING (sample_id) "
    "WHERE e.gene = 'IL6' AND s.timepoint_h = 24"
)
