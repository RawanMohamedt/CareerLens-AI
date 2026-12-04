import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout


class AnalysisTimeout(TimeoutError):
    """The CV and job analysis did not finish within the allowed time."""


def run_cv_and_job(cv_step, job_step, timeout=None):
    """
    Run the CV analysis and the job analysis at the same time and return
    (cv_result, job_result). They do not depend on each other and each one
    mostly waits on a network call, so running them together saves the
    shorter of the two. An error in either step is raised as is; the CV
    step is checked first so its error wins when both fail.

    With a timeout (seconds) the whole call gives up after that long and raises
    AnalysisTimeout, so a slow or rate-limited provider cannot keep the caller
    waiting forever. The steps already running cannot be cancelled and finish in
    the background.
    """
    pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="analysis")
    deadline = None if timeout is None else time.monotonic() + float(timeout)

    def remaining():
        return None if deadline is None else max(0.0, deadline - time.monotonic())

    try:
        cv_future = pool.submit(cv_step)
        job_future = pool.submit(job_step)
        cv_result = cv_future.result(timeout=remaining())
        job_result = job_future.result(timeout=remaining())
        return cv_result, job_result
    except FutureTimeout:
        raise AnalysisTimeout(f"The analysis took longer than {float(timeout):.0f} seconds.") from None
    finally:
        pool.shutdown(wait=False)
