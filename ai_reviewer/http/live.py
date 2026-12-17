"""In-memory review runs, fact buffering, and socket fan-out."""

import logging
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path
from queue import SimpleQueue

from ai_reviewer.errors import ReviewError
from ai_reviewer.http.events import FactJson
from ai_reviewer.users import User
from ai_reviewer.messages import Fact
from ai_reviewer.review.facts import (
    PIPELINE_FACTS,
    ReviewCompleted,
    ReviewFailed,
    is_review_end,
)
from ai_reviewer.review.requirements import ReviewArticle
from ai_reviewer.review.run import ReviewRun
from ai_reviewer.run_dir import REPORT_FILES

logger = logging.getLogger(__name__)

SOCKET_CLOSE = object()


@dataclass(frozen=True)
class ReportFileAnswer:
    """Result of resolving one report artifact for a live review."""

    running: bool = False
    failed_reason: str | None = None
    path: Path | None = None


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
        ended = is_review_end(message)
        close_after = False
        with self._live._lock:
            self._live._facts.append((payload, ended))
            self._live._remember_run_dir(message)
            close_after = self._live._remember_end(message)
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
        self._facts: list[tuple[dict, bool]] = []
        self._queues: list[SimpleQueue] = []
        self._run_dir: Path | None = None
        self._end_fact: ReviewCompleted | ReviewFailed | None = None

    @property
    def review_id(self) -> str:
        """In-memory id returned from ``POST /reviews``."""
        return self._review_id

    @property
    def owner_id(self) -> str:
        """Authenticated user id that may access this review."""
        return self._owner_id

    def attach_socket(
        self,
        queue: SimpleQueue,
    ) -> tuple[list[dict], bool]:
        """
        Register a socket queue and return facts already published.

        :param queue: thread-safe queue for live JSON objects

        :return: buffered payloads and whether a terminal fact was already stored
        """
        with self._lock:
            snapshot = [payload for payload, _ in self._facts]
            already_ended = any(ended for _, ended in self._facts)
            self._queues.append(queue)
        return snapshot, already_ended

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

    def report_file(self, report_name: str) -> ReportFileAnswer:
        """
        Resolve one report artifact from pipeline end state.

        :param report_name: one of ``report.json``, ``report.html``,
            ``report.css``, ``report.pdf``

        :return: running, failed, ready path, or absent
        """
        with self._lock:
            if self._end_fact is None:
                return ReportFileAnswer(running=True)
            if isinstance(self._end_fact, ReviewFailed):
                return ReportFileAnswer(failed_reason=self._end_fact.reason)
            if (
                report_name in REPORT_FILES
                and self._run_dir is not None
            ):
                return ReportFileAnswer(path=self._run_dir / report_name)
            return ReportFileAnswer()

    def _remember_run_dir(self, message: Fact) -> None:
        run_dir = getattr(message, "run_dir", None)
        if run_dir is not None:
            self._run_dir = Path(run_dir)

    def _remember_end(self, message: Fact) -> bool:
        if isinstance(message, (ReviewCompleted, ReviewFailed)):
            self._end_fact = message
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
        for fact_type in PIPELINE_FACTS:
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