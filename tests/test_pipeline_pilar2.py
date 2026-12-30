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


def test_pilar2_rerun_same_payload_is_idempotent(tmp_path):
    kwargs = dict(
        target_id="demo_001",
        payload={"signal": "HOLD", "hurst": 0.42},
        root=tmp_path / "pilar2",
        processor=lambda doc: {"decision": doc["payload"]["signal"], "processed": True},
    )
    first = run_pilar2_pipeline(**kwargs)
    second = run_pilar2_pipeline(**kwargs)
    assert second["hashes"] == first["hashes"]


def test_pilar2_rerun_revised_payload_rejected_write_once(tmp_path):
    root = tmp_path / "pilar2"
    first = run_pilar2_pipeline(
        target_id="demo_001",
        payload={"signal": "HOLD"},
        root=root,
    )
    before = {
        stage: Path(path).read_bytes() for stage, path in first["paths"].items()
    }
    with pytest.raises(FileExistsError, match="write-once"):
        run_pilar2_pipeline(
            target_id="demo_001",
            payload={"signal": "SELL"},
            root=root,
        )
    after = {
        stage: Path(path).read_bytes() for stage, path in first["paths"].items()
    }
    assert after == before


def test_pilar2_rejects_non_finite_payload_without_artifact(tmp_path):
    root = tmp_path / "pilar2"
    with pytest.raises(ValueError, match="not JSON compliant"):
        run_pilar2_pipeline(
            target_id="demo_nan",
            payload={"hurst": float("nan")},
            root=root,
        )
    assert not (root / STAGE_TARGETS / "demo_nan.json").exists()


def test_pilar2_rejects_non_finite_processor_result(tmp_path):
    root = tmp_path / "pilar2"
    with pytest.raises(ValueError, match="not JSON compliant"):
        run_pilar2_pipeline(
            target_id="demo_inf",
            payload={"signal": "HOLD"},
            root=root,
            processor=lambda doc: {"score": float("inf")},
        )
    assert (root / STAGE_TARGETS / "demo_inf.json").is_file()
    assert not (root / STAGE_WORKSPACE / "demo_inf.json").exists()
    assert not (root / STAGE_OUTPUT / "demo_inf.json").exists()
