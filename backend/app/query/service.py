import json
import logging
from collections import OrderedDict
from concurrent.futures import Future, TimeoutError
from threading import BoundedSemaphore, Lock
from time import monotonic, perf_counter

from .models import DatasetGrant, Principal, QueryResponse, QueryResult, QuerySpec
from .planner import InvalidQuery

logger = logging.getLogger("uvicorn.error.analytics_query")


class QueryUnavailable(Exception):
    pass


class QueryService:
    def __init__(self, engines, *, ttl=30, capacity=100, concurrency=4, waiter_timeout=20,
                 clock=monotonic):
        if ttl < 0 or capacity < 0 or concurrency < 1 or waiter_timeout <= 0:
            raise ValueError("Invalid query service limits")
        self._engines = engines
        self._ttl = ttl
        self._capacity = capacity
        self._clock = clock
        self._waiter_timeout = waiter_timeout
        self._cache = OrderedDict()
        self._pending = {}
        self._lock = Lock()
        self._slots = BoundedSemaphore(concurrency)

    def _run(self, query, grant):
        start = perf_counter()
        try:
            engine = self._engines[grant.engine]
            rows = engine.execute(query, grant)
            size = len(rows.model_dump_json().encode("utf-8"))
            if size > 2 * 1024 * 1024:
                raise InvalidQuery("Query result too large. Reduce the result limit.")
        except InvalidQuery:
            raise
        except Exception as error:
            logger.warning("analysis_query_engine_failure kind=%s", type(error).__name__)
            raise QueryUnavailable from None
        logger.info("analysis_query_engine_ms=%.2f rows=%d", (perf_counter() - start) * 1000,
                    len(rows.rows))
        return rows, size

    def _key(self, principal, grant, query):
        normalized = query.model_dump(mode="json")
        normalized["filters"].sort(key=lambda item: json.dumps(item, sort_keys=True))
        return (principal, grant.engine, grant.policy_revision, grant.data_revision,
                json.dumps(normalized, sort_keys=True, separators=(",", ":")))

    def execute(self, principal: Principal, grant: DatasetGrant, query: QuerySpec) -> QueryResponse:
        if not grant.data_revision or not grant.policy_revision or not self._ttl or not self._capacity:
            if not self._slots.acquire(blocking=False):
                raise QueryUnavailable
            try:
                result, _ = self._run(query, grant)
                return self._reply(result, "bypass")
            finally:
                self._slots.release()

        started = perf_counter()
        key = self._key(principal, grant, query)
        with self._lock:
            cached = self._cache.get(key)
            if cached is not None:
                expires, data = cached
                if expires > self._clock():
                    self._cache.move_to_end(key)
                    logger.info("analysis_query_cache_lookup_ms=%.2f", (perf_counter() - started) * 1000)
                    return self._reply(data, "hit")
                del self._cache[key]

            future = self._pending.get(key)
            leader = future is None
            if leader:
                if not self._slots.acquire(blocking=False):
                    raise QueryUnavailable
                future = self._pending[key] = Future()

        logger.info("analysis_query_cache_lookup_ms=%.2f", (perf_counter() - started) * 1000)
        if not leader:
            try:
                return self._reply(future.result(timeout=self._waiter_timeout), "joined")
            except TimeoutError:
                raise QueryUnavailable from None

        try:
            result, size = self._run(query, grant)
            # Large responses can be delivered but are excluded from the local cache.
            if size <= 256 * 1024:
                with self._lock:
                    self._cache[key] = (self._clock() + self._ttl, result)
                    if len(self._cache) > self._capacity:
                        self._cache.popitem(last=False)
            future.set_result(result)
            return self._reply(result, "miss")
        except Exception as error:
            future.set_exception(error)
            raise
        finally:
            with self._lock:
                del self._pending[key]
                self._slots.release()

    def rows(self, grant, query):
        if not self._slots.acquire(blocking=False):
            raise QueryUnavailable
        try:
            result = self._engines[grant.engine].rows(query, grant)
            if len(result.model_dump_json().encode("utf-8")) > 2 * 1024 * 1024:
                raise InvalidQuery("Source row response too large")
            return result
        except InvalidQuery:
            raise
        except Exception as error:
            logger.warning("analysis_rows_engine_failure kind=%s", type(error).__name__)
            raise QueryUnavailable from None
        finally:
            self._slots.release()

    @staticmethod
    def _reply(result: QueryResult, cache) -> QueryResponse:
        logger.info("analysis_query_cache=%s", cache)
        reply = QueryResponse(rows=result.rows, truncated=result.truncated, cache=cache)
        return reply.model_copy(update={"totals": result.totals}) if result.totals is not None else reply
