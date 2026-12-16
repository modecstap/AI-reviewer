"""In-memory review runs, fact buffering, and socket fan-out."""

import logging
import threading
import uuid
from pathlib import Path
from queue import SimpleQueue

from ai_reviewer.errors import ReviewError
from ai_reviewer.http.events import FactJson
from ai_reviewer.http.user import User
from ai_reviewer.messages import Fact
from ai_reviewer.review.facts import (
    AgentFailed,
    AgentOutputsAccepted,
    AgentStarted,
    AgentSucceeded,
    ArticlePrepared,
    ReportJsonWritten,
    ReportPrintFinished,
    ReportPrintStarted,
    ReviewCompleted,
    ReviewFailed,
)
from ai_reviewer.review.requirements import ReviewArticle
from ai_reviewer.review.run import ReviewRun
from ai_reviewer.run_dir.files import (
    CSS_FILE,
    HTML_FILE,
    PDF_FILE,
    REPORT_FILE,
)

logger = logging.getLogger(__name__)

SOCKET_CLOSE = object()

_PIPELINE_FACT_TYPES = (
    ArticlePrepared,
    AgentStarted,
    AgentSucceeded,
    AgentFailed,
    AgentOutputsAccepted,
    ReportJsonWritten,
    ReportPrintStarted,
    ReportPrintFinished,
    ReviewCompleted,
    ReviewFailed,
)

_REPORT_FILES = {
    "report.json": REPORT_FILE,
    "report.html": HTML_FILE,
    "report.css": CSS_FILE,
    "report.pdf": PDF_FILE,
}


class _LiveFactSubscriber:
    """Buffers serialized facts and pushes them to attached socket queues."""

    def __init__(self, live: "LiveReview", serializer: FactJson) -> None:
        """
        Wire the subscriber to one live review session.

        :param live: review that owns buffers and queues
        :param serializer: maps pipeline facts to WebSocket JSON
        """
        self._live = live
        self._serializer = serializer

    def receive(self, message: Fact) -> None:
        """
        Serialize ``message``, buffer it, and fan out to socket queues.

        :param message: fact delivered by the broker
        """
        try:
            self._deliver(message)
        except Exception:
            logger.exception(
                "live fact subscriber failed for %s",
                type(message).__name__,
            )

    def _deliver(self, message: Fact) -> None:
        payload = self._serializer.object(message, self._live.review_id)
        close_after = False
        with self._live._lock:
            self._live._facts.append(payload)
            self._live._remember_run_dir(message)
            close_after = self._live._remember_terminal(message)
            queues = list(self._live._queues)
            for queue in queues:
                queue.put(payload)
            if close_after:
                for queue in queues:
                    queue.put(SOCKET_CLOSE)


class LiveReview:
    """One HTTP review: buffered facts, terminal state, and socket queues."""

    def __init__(self, review_id: str, owner_id: str) -> None:
        """
        Create an in-memory slot for a review that has not started yet.

        :param review_id: unique id for this process
        :param owner_id: authenticated user id that owns the review
        """
        self._review_id = review_id
        self._owner_id = owner_id
        self._lock = threading.Lock()
        self._facts: list[dict] = []
        self._queues: list[SimpleQueue] = []
        self._run_dir: Path | None = None
        self._terminal: str | None = None
        self._failure_reason: str | None = None

    @property
    def review_id(self) -> str:
        """In-memory id returned from ``POST /reviews``."""
        return self._review_id

    @property
    def owner_id(self) -> str:
        """Authenticated user id that may access this review."""
        return self._owner_id

    def attach_socket(self, queue: SimpleQueue) -> list[dict]:
        """
        Register a socket queue and return facts already published.

        :param queue: thread-safe queue for live JSON objects

        :return: snapshot of buffered facts in pipeline order
        """
        with self._lock:
            snapshot = list(self._facts)
            self._queues.append(queue)
        return snapshot

    def detach_socket(self, queue: SimpleQueue) -> None:
        """
        Stop delivering live facts to ``queue``.

        :param queue: queue previously passed to ``attach_socket``
        """
        with self._lock:
            try:
                self._queues.remove(queue)
            except ValueError:
                pass

    def is_running(self) -> bool:
        """Whether the pipeline has not yet reached a terminal fact."""
        with self._lock:
            return self._terminal is None

    def failure_reason(self) -> str | None:
        """
        Failure reason after ``ReviewFailed``.

        :return: reason when the review failed, else ``None``
        """
        with self._lock:
            if self._terminal != "failed":
                return None
            return self._failure_reason

    def report_file_path(self, report_name: str) -> Path | None:
        """
        Resolve a report artifact path after successful completion.

        :param report_name: one of ``report.json``, ``report.html``,
            ``report.css``, ``report.pdf``

        :return: absolute path when completed and known, else ``None``
        """
        file_name = _REPORT_FILES.get(report_name)
        if file_name is None:
            return None
        with self._lock:
            if self._terminal != "completed" or self._run_dir is None:
                return None
            return self._run_dir / file_name

    def _remember_run_dir(self, message: Fact) -> None:
        run_dir = getattr(message, "run_dir", None)
        if run_dir is not None:
            self._run_dir = Path(run_dir)

    def _remember_terminal(self, message: Fact) -> bool:
        if isinstance(message, ReviewCompleted):
            self._terminal = "completed"
            return True
        if isinstance(message, ReviewFailed):
            self._terminal = "failed"
            self._failure_reason = message.reason
            return True
        return False


class ReviewRegistry:
    """Maps review ids to live sessions and starts pipeline worker threads."""

    def __init__(self, output_root: Path) -> None:
        """
        Create a registry rooted at the HTTP output directory.

        :param output_root: parent of per-user ``<user_id>/<N>/`` trees
        """
        self._output_root = output_root
        self._lock = threading.Lock()
        self._reviews: dict[str, LiveReview] = {}

    def start(self, user: User, article_path: Path) -> str:
        """
        Allocate an id, register the review, and run the pipeline in a thread.

        :param user: authenticated caller
        :param article_path: temp ``.docx`` path; unlinked when the run ends

        :return: new review id
        """
        review_id = str(uuid.uuid4())
        live = LiveReview(review_id, user.id)
        with self._lock:
            self._reviews[review_id] = live
        thread = threading.Thread(
            target=self._run_review,
            args=(live, user, article_path),
            daemon=True,
            name=f"review-{review_id}",
        )
        thread.start()
        return review_id

    def lookup(self, user: User, review_id: str) -> LiveReview | None:
        """
        Find a review owned by ``user``.

        :param user: authenticated caller
        :param review_id: id from ``POST /reviews``

        :return: live review when found and owned, else ``None``
        """
        with self._lock:
            live = self._reviews.get(review_id)
        if live is None or live.owner_id != user.id:
            return None
        return live

    def _run_review(
        self,
        live: LiveReview,
        user: User,
        article_path: Path,
    ) -> None:
        review = ReviewRun()
        subscriber = _LiveFactSubscriber(live, FactJson())
        for fact_type in _PIPELINE_FACT_TYPES:
            review.broker.subscribe(fact_type, subscriber)
        output_dir = self._output_root / user.id
        try:
            review.broker.publish(
                ReviewArticle(article_path, output_dir),
            )
        except ReviewError:
            pass
        finally:
            article_path.unlink(missing_ok=True)