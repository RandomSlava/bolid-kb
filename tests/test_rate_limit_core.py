"""Быстрые модульные тесты для tools/rate_limit_core.py."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parents[1] / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from rate_limit_core import SlidingWindowRateLimiter, normalize_client_ip  # noqa: E402


class TestRateLimitCore(unittest.TestCase):
    def test_allows_up_to_limit_then_blocks_with_retry_after(self) -> None:
        limiter = SlidingWindowRateLimiter(limit=3, window_sec=10.0)
        self.assertEqual(limiter.allow("1.2.3.4", now=100.0), (True, 0))
        self.assertEqual(limiter.allow("1.2.3.4", now=101.0), (True, 0))
        self.assertEqual(limiter.allow("1.2.3.4", now=102.0), (True, 0))

        allowed, retry_after = limiter.allow("1.2.3.4", now=103.0)
        self.assertFalse(allowed)
        self.assertEqual(retry_after, 7)

        # Другой IP независим
        self.assertEqual(limiter.allow("5.6.7.8", now=103.0), (True, 0))

    def test_window_resets_after_expiry(self) -> None:
        limiter = SlidingWindowRateLimiter(limit=2, window_sec=5.0)
        self.assertTrue(limiter.allow("10.0.0.1", now=0.0)[0])
        self.assertTrue(limiter.allow("10.0.0.1", now=1.0)[0])
        self.assertFalse(limiter.allow("10.0.0.1", now=2.0)[0])
        # На t=5.0 первый запрос (t=0.0) истёк
        self.assertTrue(limiter.allow("10.0.0.1", now=5.0)[0])

    def test_evicts_old_ips_when_max_ips_reached(self) -> None:
        limiter = SlidingWindowRateLimiter(limit=2, window_sec=10.0, max_ips=3)
        limiter.allow("10.0.0.1", now=0.0)
        limiter.allow("10.0.0.2", now=1.0)
        limiter.allow("10.0.0.3", now=2.0)
        self.assertEqual(limiter.tracked_ips(), 3)

        # Добавляем четвёртый IP до истечения окна — LRU держит память <= max_ips
        limiter.allow("10.0.0.4", now=3.0)
        self.assertLessEqual(limiter.tracked_ips(), 3)

        # После истечения окна старые IP вычищаются при новом запросе
        limiter.allow("10.0.0.5", now=20.0)
        self.assertLessEqual(limiter.tracked_ips(), 3)

    def test_ipv6_grouped_by_64_and_invalid_normalized(self) -> None:
        self.assertEqual(
            normalize_client_ip("2001:db8:abcd:0012::1"),
            "2001:db8:abcd:12::/64",
        )
        self.assertEqual(
            normalize_client_ip("2001:db8:abcd:12:ffff::99"),
            "2001:db8:abcd:12::/64",
        )
        self.assertEqual(normalize_client_ip("::ffff:192.0.2.1"), "192.0.2.1")
        self.assertEqual(normalize_client_ip("not-an-ip"), "invalid")

        limiter = SlidingWindowRateLimiter(limit=2, window_sec=10.0)
        self.assertTrue(limiter.allow("2001:db8:abcd:12::1", now=1.0)[0])
        self.assertTrue(limiter.allow("2001:db8:abcd:12::2", now=2.0)[0])
        self.assertFalse(limiter.allow("2001:db8:abcd:12::3", now=3.0)[0])


if __name__ == "__main__":
    unittest.main()
