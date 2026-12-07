"""Explicit opt-in HTTP transport for a later authorized native integration."""
import json
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .drive import CHUNK, RemoteError, Response


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class HttpsTransport:
    def __init__(self, timeout=30):
        self.timeout = timeout
        self.opener = build_opener(NoRedirect())

    def __call__(self, method, url, *, headers, params, document, data):
        if params:
            url += ("&" if "?" in url else "?") + urlencode(params)
        if document is not None:
            if data is not None:
                raise ValueError("Choose one HTTP body")
            data = json.dumps(document, separators=(",", ":")).encode()
            headers = {**headers, "Content-Type": "application/json"}
        request = Request(url, data=data, headers=headers, method=method)
        try:
            result = self.opener.open(request, timeout=self.timeout)
        except HTTPError as error:
            result = error
        except OSError:
            raise ConnectionError("Drive transport unavailable") from None
        with result:
            payload = result.read(CHUNK + 1)
            if len(payload) > CHUNK:
                raise RemoteError("Drive response exceeded configured bound")
            metadata = {key.lower(): value for key, value in result.headers.items()}
            if "application/json" in metadata.get("content-type", "") and result.status != 206:
                return Response(result.status, metadata, json.loads(payload) if payload else {})
            return Response(result.status, metadata, data=payload)
