"""HTTP and WebSocket routes for live reviews."""

import asyncio
import json
import tempfile
from pathlib import Path
from queue import SimpleQueue

from fastapi import Depends, File, HTTPException, UploadFile, WebSocket
from starlette.responses import FileResponse, JSONResponse, Response

from ai_reviewer.http.auth import current_user
from ai_reviewer.http.live import SOCKET_CLOSE, LiveReview, ReviewRegistry
from ai_reviewer.run_dir import CSS_FILE, HTML_FILE, PDF_FILE, REPORT_FILE
from ai_reviewer.users import User

_REPORT_CONTENT_TYPES = {
    REPORT_FILE: "application/json",
    PDF_FILE: "application/pdf",
    HTML_FILE: "text/html; charset=utf-8",
    CSS_FILE: "text/css; charset=utf-8",
}


class ReviewRoutes:
    """FastAPI route handlers for the review HTTP API."""

    def __init__(self, registry: ReviewRegistry) -> None:
        """
        Wire routes to the in-memory review registry.

        :param registry: live reviews keyed by review id
        """
        self._registry = registry

    async def create_review(
        self,
        user: User = Depends(current_user),
        article: UploadFile = File(),
    ) -> JSONResponse:
        """
        Accept a ``.docx`` upload and start a review in the background.

        :param user: authenticated caller
        :param article: multipart field ``article``

        :raises HTTPException: when the upload is not a ``.docx`` file

        :return: ``201`` response with the new review id
        """
        self._reject_non_docx(article)
        temp_path = await self._write_article_temp(article)
        try:
            review_id = self._registry.start(user, temp_path)
        except Exception:
            temp_path.unlink(missing_ok=True)
            raise
        return JSONResponse({"id": review_id}, status_code=201)

    async def review_events(
        self,
        websocket: WebSocket,
        review_id: str,
        user: User = Depends(current_user),
    ) -> None:
        """
        Stream buffered and live pipeline facts as JSON text frames.

        :param websocket: connection at ``/reviews/{review_id}/events``
        :param review_id: id from ``POST /reviews``
        :param user: authenticated caller
        """
        await websocket.accept()
        live = self._registry.lookup(user, review_id)
        if live is None:
            await websocket.close(code=4404)
            return
        queue = SimpleQueue()
        snapshot, already_ended = live.attach_socket(queue)
        try:
            await self._stream_events(
                websocket,
                live,
                queue,
                snapshot,
                already_ended,
            )
        finally:
            live.detach_socket(queue)

    async def report_json(
        self,
        review_id: str,
        user: User = Depends(current_user),
    ) -> Response:
        """
        Return ``report.json`` when the review completed successfully.

        :param review_id: id from ``POST /reviews``
        :param user: authenticated caller

        :return: file bytes or an error response
        """
        return self._report_file(review_id, user, REPORT_FILE)

    async def report_pdf(
        self,
        review_id: str,
        user: User = Depends(current_user),
    ) -> Response:
        """
        Return ``report.pdf`` when the review completed successfully.

        :param review_id: id from ``POST /reviews``
        :param user: authenticated caller

        :return: file bytes or an error response
        """
        return self._report_file(review_id, user, PDF_FILE)

    async def report_html(
        self,
        review_id: str,
        user: User = Depends(current_user),
    ) -> Response:
        """
        Return ``report.html`` when the review completed successfully.

        :param review_id: id from ``POST /reviews``
        :param user: authenticated caller

        :return: file bytes or an error response
        """
        return self._report_file(review_id, user, HTML_FILE)

    async def report_css(
        self,
        review_id: str,
        user: User = Depends(current_user),
    ) -> Response:
        """
        Return ``report.css`` when the review completed successfully.

        :param review_id: id from ``POST /reviews``
        :param user: authenticated caller

        :return: file bytes or an error response
        """
        return self._report_file(review_id, user, CSS_FILE)

    def _report_file(
        self,
        review_id: str,
        user: User,
        report_name: str,
    ) -> Response:
        """
        Resolve a report artifact for ``GET /reviews/{id}/files/...``.

        :param review_id: id from ``POST /reviews``
        :param user: authenticated caller
        :param report_name: one of the four report file basenames

        :return: file bytes or an error response
        """
        live = self._registry.lookup(user, review_id)
        if live is None:
            raise HTTPException(status_code=404)
        answer = live.report_file(report_name)
        if answer.running:
            return JSONResponse(
                {"reason": "review is still running"},
                status_code=409,
            )
        if answer.failed_reason is not None:
            return JSONResponse(
                {"reason": answer.failed_reason},
                status_code=409,
            )
        if answer.path is None:
            raise HTTPException(status_code=404)
        media_type = _REPORT_CONTENT_TYPES[report_name]
        return FileResponse(answer.path, media_type=media_type)

    async def _stream_events(
        self,
        websocket: WebSocket,
        live: LiveReview,
        queue: SimpleQueue,
        snapshot: list[dict],
        already_ended: bool,
    ) -> None:
        """
        Send replayed facts, then live ones until the server closes the socket.

        :param websocket: accepted owner connection
        :param live: review that owns the queue
        :param queue: socket queue from ``attach_socket``
        :param snapshot: facts already published before attach
        :param already_ended: whether a terminal fact was already buffered
        """
        for payload in snapshot:
            await websocket.send_text(json.dumps(payload))
        if already_ended:
            await websocket.close(code=1000)
            return
        while True:
            item = await asyncio.to_thread(queue.get)
            if item is SOCKET_CLOSE:
                break
            await websocket.send_text(json.dumps(item))
        await websocket.close(code=1000)

    def _reject_non_docx(self, article: UploadFile) -> None:
        """
        Reject uploads whose filename does not end with ``.docx``.

        :param article: multipart upload

        :raises HTTPException: when the filename check fails
        """
        filename = article.filename
        if filename is None:
            raise HTTPException(status_code=400, detail="invalid article file")
        if not Path(filename).name.lower().endswith(".docx"):
            raise HTTPException(status_code=400, detail="invalid article file")

    async def _write_article_temp(self, article: UploadFile) -> Path:
        """
        Persist upload bytes to a temporary ``.docx`` path.

        :param article: multipart upload

        :return: path that the review worker will unlink
        """
        data = await article.read()
        with tempfile.NamedTemporaryFile(
            suffix=".docx",
            delete=False,
        ) as temp_file:
            temp_file.write(data)
            return Path(temp_file.name)