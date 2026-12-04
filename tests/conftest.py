import pytest


@pytest.fixture(autouse=True)
def _fresh_rate_limiter():
    """Each test starts with an empty rate limiter so tests do not affect each other."""
    try:
        import api
    except Exception:
        yield
        return
    api._limiter = None
    yield
    api._limiter = None
