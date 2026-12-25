from pathlib import Path
import pytest

from contracts.pipeline_pilar2 import (
    STAGE_OUTPUT,
    STAGE_TARGETS,
    STAGE_WORKSPACE,
    ensure_pilar2_dirs,
    run_pilar2_pipeline,
)


def test_pilar2_rejects_repo_root():
    repo_root = Path(__file__).resolve().parents[1]
    with pytest.raises(ValueError, match="fuera del repositorio"):
        ensure_pilar2_dirs(repo_root / "tmp_pilar2")


def test_pilar2_runs_three_stages_with_hashes(tmp_path):
    res = run_pilar2_pipeline(
        target_id="demo_001",
        payload={"signal": "HOLD", "hurst": 0.42},
        root=tmp_path / "pilar2",
        processor=lambda doc: {"decision": doc["payload"]["signal"], "processed": True},
    )

    assert Path(res["paths"][STAGE_TARGETS]).is_file()
    assert Path(res["paths"][STAGE_WORKSPACE]).is_file()
    assert Path(res["paths"][STAGE_OUTPUT]).is_file()
    assert res["output"]["analysis_only"] is True
    assert res["output"]["orders_created"] is False
    assert res["output"]["orders_executed"] is False
    assert res["output"]["authorization"] == "NOT_GRANTED"
    assert res["output"]["target_sha256"] == res["hashes"][STAGE_TARGETS]
    assert res["output"]["workspace_sha256"] == res["hashes"][STAGE_WORKSPACE]
