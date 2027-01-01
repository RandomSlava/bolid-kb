"""Чистый rate-limiter скользящего окна с LRU-памятью и IPv6 /64 (stdlib)."""

from __future__ import annotations

import ipaddress
import math
import time
from collections import OrderedDict, deque
from threading import Lock


def normalize_client_ip(raw_ip: str) -> str:
    """Канонизирует IPv4/IPv6; для IPv6 группирует по подсети /64."""
    candidate = (raw_ip or "").strip()
    if not candidate or len(candidate) > 64:
        return "invalid"
    try:
        addr = ipaddress.ip_address(candidate)
    except ValueError:
        return "invalid"
    if isinstance(addr, ipaddress.IPv6Address):
        if addr.ipv4_mapped is not None:
            return str(addr.ipv4_mapped)
        net = ipaddress.ip_network(f"{addr}/64", strict=False)
        return str(net)
    return str(addr)


class SlidingWindowRateLimiter:
    """Ограничивает число запросов с одного IP (или IPv6 /64) в скользящем окне.

    Использует OrderedDict как LRU для O(1) вытеснения при достижении ``max_ips``.
    """

    def __init__(
        self,
        limit: int = 80,
        window_sec: float = 10.0,
        max_ips: int = 10000,
    ) -> None:
        if limit < 1:
            raise ValueError("limit must be >= 1")
        if window_sec <= 0:
            raise ValueError("window_sec must be > 0")
        if max_ips < 1:
            raise ValueError("max_ips must be >= 1")

        self.limit = limit
        self.window_sec = float(window_sec)
        self.max_ips = max_ips
        self._buckets: OrderedDict[str, deque[float]] = OrderedDict()
        self._lock = Lock()

    def _prune_ip(self, bucket: deque[float], cutoff: float) -> None:
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

    def _evict_if_needed(self, cutoff: float) -> None:
        # Сначала пробуем убрать самый старый бакет, если он уже пуст/истёк
        while len(self._buckets) >= self.max_ips:
            oldest_ip, oldest_bucket = next(iter(self._buckets.items()))
            self._prune_ip(oldest_bucket, cutoff)
            if not oldest_bucket:
                del self._buckets[oldest_ip]
            else:
                self._buckets.popitem(last=False)

    def allow(self, ip: str, now: float | None = None) -> tuple[bool, int]:
        """Проверяет, разрешён ли запрос с IP. Возвращает ``(allowed, retry_after_sec)``."""
        ts = time.monotonic() if now is None else float(now)
        cutoff = ts - self.window_sec
        key = normalize_client_ip(ip)

        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                self._evict_if_needed(cutoff)
                bucket = deque()
                self._buckets[key] = bucket
            else:
                self._prune_ip(bucket, cutoff)
                self._buckets.move_to_end(key)

            if len(bucket) >= self.limit:
                retry_after = max(1, math.ceil((bucket[0] + self.window_sec) - ts))
                return False, retry_after

            bucket.append(ts)
            return True, 0

    def tracked_ips(self) -> int:
        """Возвращает число ключей, удерживаемых в памяти."""
        with self._lock:
            return len(self._buckets)
