"""
services/url_guard.py

SSRF protection for any outbound fetch of a URL that originated from
an external source (search results, in this app's case).

Blocks requests to:
- non-http(s) schemes
- loopback / private / link-local / reserved IP ranges
- the resolved IP of the hostname, not just the hostname string,
  which stops DNS-rebinding tricks that only check the hostname

This does not attempt to be exhaustive against every SSRF bypass
technique (e.g. malicious redirect chains, decimal/octal IP encoding
tricks) — combine with `safe_get()` below, which re-validates every
redirect hop, rather than calling `requests.get(..., allow_redirects=True)`
directly on untrusted URLs.
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

import requests

ALLOWED_SCHEMES = {"http", "https"}
MAX_REDIRECTS = 5


class UnsafeURLError(Exception):
    """Raised when a URL fails SSRF safety checks."""


def _is_private_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return True  # unparseable -> treat as unsafe

    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
    )


def assert_safe_url(url: str) -> None:
    """Raises UnsafeURLError if the URL is not safe to fetch."""

    parsed = urlparse(url)

    if parsed.scheme not in ALLOWED_SCHEMES:
        raise UnsafeURLError(f"Blocked scheme: {parsed.scheme!r}")

    hostname = parsed.hostname
    if not hostname:
        raise UnsafeURLError("URL has no hostname")

    try:
        # Resolve to catch DNS pointing at internal infrastructure,
        # not just literal IPs in the URL.
        addrinfo = socket.getaddrinfo(hostname, None)
    except socket.gaierror as exc:
        raise UnsafeURLError(f"Could not resolve host: {hostname}") from exc

    for family, _, _, _, sockaddr in addrinfo:
        ip_str = sockaddr[0]
        if _is_private_ip(ip_str):
            raise UnsafeURLError(
                f"Blocked private/internal address: {ip_str} for host {hostname}"
            )


def safe_get(url: str, **kwargs) -> requests.Response:
    """
    Drop-in replacement for requests.get() that validates the URL
    (and every redirect hop) against SSRF before following it.
    """

    kwargs["allow_redirects"] = False
    current_url = url

    for _ in range(MAX_REDIRECTS + 1):
        assert_safe_url(current_url)

        response = requests.get(current_url, **kwargs)

        if response.is_redirect or response.is_permanent_redirect:
            next_url = response.headers.get("Location")
            if not next_url:
                return response
            # Resolve relative redirects against the current URL.
            current_url = requests.compat.urljoin(current_url, next_url)
            continue

        return response

    raise UnsafeURLError(f"Too many redirects while fetching {url}")