from __future__ import annotations
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential_jitter, retry_if_exception_type

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)
DEFAULT_HEADERS = {"User-Agent": UA, "Accept": "*/*"}


@retry(
    reraise=True,
    stop=stop_after_attempt(4),
    wait=wait_exponential_jitter(initial=1, max=20),
    retry=retry_if_exception_type((httpx.HTTPError,)),
)
def get(url: str, **kw) -> httpx.Response:
    headers = {**DEFAULT_HEADERS, **kw.pop("headers", {})}
    timeout = kw.pop("timeout", 30.0)
    with httpx.Client(headers=headers, timeout=timeout, follow_redirects=True) as c:
        r = c.get(url, **kw)
        r.raise_for_status()
        return r


@retry(
    reraise=True,
    stop=stop_after_attempt(4),
    wait=wait_exponential_jitter(initial=1, max=20),
    retry=retry_if_exception_type((httpx.HTTPError,)),
)
def post(url: str, **kw) -> httpx.Response:
    headers = {**DEFAULT_HEADERS, **kw.pop("headers", {})}
    timeout = kw.pop("timeout", 30.0)
    with httpx.Client(headers=headers, timeout=timeout, follow_redirects=True) as c:
        r = c.post(url, **kw)
        r.raise_for_status()
        return r
