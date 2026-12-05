"""Serves the built web app when one process has to serve both it and the API (Vercel).

Vercel gives every deployed file the same fixed date, so the usual date-and-size tag stays the same across
releases and a returning browser is told its old page is current, though the files it points at are gone.
"""

from fastapi.staticfiles import StaticFiles


class WebFiles(StaticFiles):
    def is_not_modified(self, response_headers, request_headers) -> bool:
        return False

    def file_response(self, full_path, stat_result, scope, status_code=200):
        response = super().file_response(full_path, stat_result, scope, status_code)
        for header in ("etag", "last-modified"):
            if header in response.headers:
                del response.headers[header]
        hashed = "assets" in str(full_path).replace("\\", "/").split("/")[-2:-1]
        response.headers["cache-control"] = "public, max-age=31536000, immutable" if hashed else "no-cache"
        return response
