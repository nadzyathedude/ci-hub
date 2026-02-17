"""Per-domain circuit breakers for web scraping."""

from __future__ import annotations

from urllib.parse import urlparse

import pybreaker


class DomainCircuitBreaker:
    """Maintains one circuit breaker per target domain.

    Prevents hammering a domain that is consistently failing,
    while allowing other domains to continue being scraped.
    """

    def __init__(
        self,
        fail_max: int = 5,
        reset_timeout: int = 120,
    ) -> None:
        self._fail_max = fail_max
        self._reset_timeout = reset_timeout
        self._breakers: dict[str, pybreaker.CircuitBreaker] = {}

    def _get_domain(self, url: str) -> str:
        return urlparse(url).netloc

    def get_breaker(self, url: str) -> pybreaker.CircuitBreaker:
        domain = self._get_domain(url)
        if domain not in self._breakers:
            self._breakers[domain] = pybreaker.CircuitBreaker(
                fail_max=self._fail_max,
                reset_timeout=self._reset_timeout,
                name=f"domain_{domain}",
            )
        return self._breakers[domain]

    def is_open(self, url: str) -> bool:
        breaker = self.get_breaker(url)
        return breaker.current_state == "open"

    def state(self, url: str) -> str:
        return self.get_breaker(url).current_state
