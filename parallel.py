from concurrent.futures import ThreadPoolExecutor


def run_cv_and_job(cv_step, job_step):
    """
    Run the CV analysis and the job analysis at the same time and return
    (cv_result, job_result). They do not depend on each other and each one
    mostly waits on a network call, so running them together saves the
    shorter of the two. An error in either step is raised as is; the CV
    step is checked first so its error wins when both fail.
    """
    pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="job")
    try:
        job_future = pool.submit(job_step)
        cv_result = cv_step()
        job_result = job_future.result()
        return cv_result, job_result
    finally:
        pool.shutdown(wait=False)
