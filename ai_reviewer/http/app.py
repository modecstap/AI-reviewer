"""FastAPI application factory for the HTTP review transport."""

from pathlib import Path

from fastapi import FastAPI

from ai_reviewer.http.accounts import AuthRoutes
from ai_reviewer.http.api import ReviewRoutes
from ai_reviewer.http.live import ReviewRegistry
from ai_reviewer.http.openapi import install_websocket_openapi
from ai_reviewer.run_dir import CSS_FILE, HTML_FILE, PDF_FILE, REPORT_FILE
from ai_reviewer.users import AccountApi, CONFIRM_PATH, RESET_PASSWORD_PATH


class ReviewApp:
    """Owns output root, review registry, and the FastAPI application."""

    def __init__(self, output_root: Path, accounts: AccountApi) -> None:
        """
        Build the HTTP review API rooted at ``output_root``.

        :param output_root: parent of per-user run directory trees
        :param accounts: in-process account API for auth and JWT verification
        """
        self._output_root = output_root
        self._registry = ReviewRegistry(output_root)
        self._application = FastAPI()
        self._application.state.access_tokens = accounts.access_tokens
        self._application.state.authenticate = accounts.authenticate
        review_routes = ReviewRoutes(self._registry)
        auth_routes = AuthRoutes(accounts)
        self._register_routes(review_routes, auth_routes)
        install_websocket_openapi(self._application)

    @property
    def app(self) -> FastAPI:
        """ASGI application for uvicorn or ``TestClient``."""
        return self._application

    def _register_routes(
        self,
        review_routes: ReviewRoutes,
        auth_routes: AuthRoutes,
    ) -> None:
        """
        Attach review and auth route handlers to the FastAPI instance.

        :param review_routes: handlers bound to this app's registry
        :param auth_routes: account registration and login handlers
        """
        application = self._application
        application.post("/auth/register")(auth_routes.register)
        application.post("/auth/login")(auth_routes.login)
        application.get(CONFIRM_PATH)(auth_routes.confirm_get)
        application.post(CONFIRM_PATH)(auth_routes.confirm_post)
        application.post("/auth/resend-confirmation")(
            auth_routes.resend_confirmation,
        )
        application.post("/auth/forgot-password")(auth_routes.forgot_password)
        application.post(RESET_PASSWORD_PATH)(auth_routes.reset_password)
        application.post("/reviews")(review_routes.create_review)
        application.websocket("/reviews/{review_id}/events")(
            review_routes.review_events,
        )
        application.get(f"/reviews/{{review_id}}/files/{REPORT_FILE}")(
            review_routes.report_json,
        )
        application.get(f"/reviews/{{review_id}}/files/{PDF_FILE}")(
            review_routes.report_pdf,
        )
        application.get(f"/reviews/{{review_id}}/files/{HTML_FILE}")(
            review_routes.report_html,
        )
        application.get(f"/reviews/{{review_id}}/files/{CSS_FILE}")(
            review_routes.report_css,
        )