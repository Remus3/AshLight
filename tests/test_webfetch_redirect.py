"""WEBFETCH-REDIRECT-BAD-LOCATION: a 3xx Location that does not join reads
as a failed fetch (webfetch.FetchError), never a bare ValueError, in
webfetch.request, pinfetch.http_stream and the installer download.

No network: every fetch and opener is a fake. The "real opener" cases run
urllib's own redirect handling, which parses the Location before the
handler is asked, over a fake https handler."""

import email.message
import io
import sys
import urllib.error
import urllib.request
import urllib.response
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server.al import pinfetch, webfetch  # noqa: E402
from server.al.install import payload  # noqa: E402

HOSTS = ("github.com",)
URL = "https://github.com/x.zip"
BAD = ["https://[", "//[x/y"]


def _headers(location):
    hdrs = email.message.Message()
    hdrs["Location"] = location
    return hdrs


class _Opener:
    """Every open() is a 302 to `location`, raised as HTTPError."""

    def __init__(self, location):
        self.location = location
        self.requests = []

    def open(self, req, timeout=None):
        self.requests.append(req)
        raise urllib.error.HTTPError(req.full_url, 302, "redirect",
                                     _headers(self.location), io.BytesIO(b""))


def _real_opener(location):
    class _Https(urllib.request.HTTPSHandler):
        def https_open(self, req):
            resp = urllib.response.addinfourl(io.BytesIO(b""), _headers(location),
                                              req.full_url, 302)
            resp.msg = "redirect"
            return resp

    return urllib.request.build_opener(pinfetch._NoRedirect(), _Https())


@pytest.mark.parametrize("location", BAD)
def test_request_raises_url_not_allowed(location):
    calls = []

    def fetch(method, url, headers, body=None):
        calls.append(url)
        return 302, {"Location": location}, b""

    with pytest.raises(webfetch.UrlNotAllowed):
        webfetch.request("GET", URL, {"User-Agent": webfetch.user_agent("test")},
                         HOSTS, fetch=fetch)
    assert calls == [URL]


@pytest.mark.parametrize("make", [_Opener, _real_opener])
@pytest.mark.parametrize("location", BAD)
def test_pinfetch_raises_fetch_error(location, make):
    with pytest.raises(webfetch.FetchError):
        list(pinfetch.http_stream(URL, 10, HOSTS, "test: redirect",
                                  opener=make(location)))


@pytest.mark.parametrize("make", [_Opener, _real_opener])
@pytest.mark.parametrize("location", BAD)
def test_payload_download_raises_fetch_error(location, make):
    with pytest.raises(webfetch.FetchError):
        list(payload.installer_stream(URL, 10, opener=make(location), hosts=HOSTS))
