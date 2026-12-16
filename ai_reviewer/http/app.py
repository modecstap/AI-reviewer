"""FastAPI application factory for the HTTP review transport."""

from pathlib import Path

from fastapi import FastAPI

from ai_reviewer.http.api import ReviewRoutes
from ai_reviewer.http.live import ReviewRegistry
from ai_reviewer.http.openapi import install_websocket_openapi


class ReviewApp:
    """Owns output root, review registry, and the FastAPI application."""

    def __init__(self, output_root: Path) -> None:
        """
        Build the HTTP review API rooted at ``output_root``.

        :param output_root: parent of per-user run directory trees
        """
        self._output_root = output_root
        self._registry = ReviewRegistry(output_root)
        self._application = FastAPI()
        routes = ReviewRoutes(self._registry)
        self._register_routes(routes)
        install_websocket_openapi(self._application)

    @property
    def app(self) -> FastAPI:
        """ASGI application for uvicorn or ``TestClient``."""
        return self._application

    def _register_routes(self, routes: ReviewRoutes) -> None:
        """
        Attach review route handlers to the FastAPI instance.

        :param routes: handlers bound to this app's registry
        """
        application = self._application
        application.post("/reviews")(routes.create_review)
        application.websocket("/reviews/{review_id}/events")(
            routes.review_events,
        )
        application.get("/reviews/{review_id}/files/report.json")(
            routes.report_json,
        )
        application.get("/reviews/{review_id}/files/report.pdf")(
            routes.report_pdf,
        )
        application.get("/reviews/{review_id}/files/report.html")(
            routes.report_html,
        )
        application.get("/reviews/{review_id}/files/report.css")(
            routes.report_css,
        )