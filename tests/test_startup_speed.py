import subprocess
import sys
import time

import pytest

from parallel import run_cv_and_job


def test_matching_engine_import_does_not_load_torch():
    code = (
        "import sys, matching_engine; "
        "print('sentence_transformers' in sys.modules or 'torch' in sys.modules)"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"


def test_model_failure_falls_back_instead_of_raising(monkeypatch):
    import matching_engine as engine

    monkeypatch.setattr(engine, "_model", None)
    monkeypatch.setattr(engine, "_model_failed", False)
    monkeypatch.setattr(engine, "SentenceTransformer", None)
    monkeypatch.setitem(sys.modules, "sentence_transformers", None)  # import raises ImportError
    assert engine.load_model() is None
    assert engine._model_failed is True


def test_cv_and_job_run_at_the_same_time():
    def slow(value):
        def run():
            time.sleep(0.4)
            return value
        return run

    start = time.time()
    assert run_cv_and_job(slow("cv"), slow("job")) == ("cv", "job")
    assert time.time() - start < 0.7  # sequential would be 0.8


def test_cv_error_wins_and_job_error_is_raised():
    def boom(message):
        def run():
            raise ValueError(message)
        return run

    with pytest.raises(ValueError, match="cv"):
        run_cv_and_job(boom("cv"), boom("job"))
    with pytest.raises(ValueError, match="job"):
        run_cv_and_job(lambda: "cv", boom("job"))
