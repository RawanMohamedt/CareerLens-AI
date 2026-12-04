import time

import pytest

from parallel import AnalysisTimeout, run_cv_and_job


def test_slow_step_raises_a_timeout_instead_of_hanging():
    start = time.time()
    with pytest.raises(AnalysisTimeout):
        run_cv_and_job(lambda: time.sleep(2) or "cv", lambda: "job", timeout=0.2)
    assert time.time() - start < 1.0


def test_fast_steps_return_both_results_within_the_limit():
    assert run_cv_and_job(lambda: "cv", lambda: "job", timeout=5) == ("cv", "job")


def test_cv_error_wins_over_job_error():
    def bad_cv():
        raise ValueError("cv")

    def bad_job():
        raise RuntimeError("job")

    with pytest.raises(ValueError):
        run_cv_and_job(bad_cv, bad_job, timeout=5)
