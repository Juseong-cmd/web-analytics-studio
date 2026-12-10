from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import replace
from threading import Event

import pytest

from backend.app.demo import DEMO_PRINCIPAL, demo_grant
from backend.app.query import service
from backend.app.query.models import Principal, QueryResult, QuerySpec

QUERY = QuerySpec(dataset_id="energy_readings", aggregation="count_rows")


class Engine:
    def __init__(self):
        self.calls = 0
        self.available = True

    def execute(self, query, grant):
        self.calls += 1
        if not self.available:
            raise RuntimeError("Synthetic source fault")
        return QueryResult(rows=[], truncated=False)


def test_cache_requires_fresh_data_subject_and_policy():
    engine = Engine()
    clock = [1]
    cache = service.QueryService({"duckdb": engine}, ttl=30, clock=lambda: clock[0])
    grant = demo_grant()
    assert cache.execute(DEMO_PRINCIPAL, grant, QUERY).cache == "miss"
    assert cache.execute(DEMO_PRINCIPAL, grant, QUERY).cache == "hit"
    assert cache.execute(Principal("local-synthetic", "other"), grant, QUERY).cache == "miss"
    assert cache.execute(Principal("other-issuer", DEMO_PRINCIPAL.subject), grant, QUERY).cache == "miss"
    assert cache.execute(DEMO_PRINCIPAL, replace(grant, data_revision="next"), QUERY).cache == "miss"
    assert cache.execute(DEMO_PRINCIPAL, replace(grant, policy_revision="next"), QUERY).cache == "miss"
    clock[0] += 30
    assert cache.execute(DEMO_PRINCIPAL, grant, QUERY).cache == "miss"
    for _ in range(2):
        assert cache.execute(DEMO_PRINCIPAL, replace(grant, data_revision=None), QUERY).cache == "bypass"
    assert engine.calls == 8


def test_query_failure_does_not_poison_cache():
    engine = Engine()
    cache = service.QueryService({"duckdb": engine})
    engine.available = False
    with pytest.raises(service.QueryUnavailable):
        cache.execute(DEMO_PRINCIPAL, demo_grant(), QUERY)
    engine.available = True
    assert cache.execute(DEMO_PRINCIPAL, demo_grant(), QUERY).cache == "miss"
    assert cache.execute(DEMO_PRINCIPAL, demo_grant(), QUERY).cache == "hit"


def test_concurrency_limit_and_deduplication(monkeypatch):
    entered, release, joined = Event(), Event(), Event()

    class ObservedFuture(Future):
        def result(self, timeout=None):
            joined.set()
            return super().result(timeout)

    class SlowEngine(Engine):
        def execute(self, query, grant):
            entered.set()
            assert release.wait(3)
            return super().execute(query, grant)

    monkeypatch.setattr(service, "Future", ObservedFuture)
    engine = SlowEngine()
    cache = service.QueryService({"duckdb": engine}, concurrency=1)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(cache.execute, DEMO_PRINCIPAL, demo_grant(), QUERY)
        try:
            assert entered.wait(3)
            second = pool.submit(cache.execute, DEMO_PRINCIPAL, demo_grant(), QUERY)
            assert joined.wait(3)
            with pytest.raises(service.QueryUnavailable):
                cache.execute(Principal("local-synthetic", "other"), demo_grant(), QUERY)
        finally:
            release.set()
        assert first.result(timeout=3).cache == "miss"
        assert second.result(timeout=3).cache == "joined"
    assert engine.calls == 1
