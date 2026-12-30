"""Preserve the server's explanation when a request is refused."""


def include_error_body(exc):
    body = exc.read(8000).decode("utf-8", errors="replace")[:2000]
    if body:
        exc.msg = f"{exc.msg}: {body}"

