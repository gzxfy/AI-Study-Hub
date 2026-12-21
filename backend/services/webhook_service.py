import os
from datetime import timezone
import httpx
from flask import current_app
from ..models.quiz_attempt import QuizAttempt

def send_quiz_completed(quiz_attempt):
    # Study Hub can run on its own without the delivery service.
    service_url = os.getenv("WEBHOOK_SERVICE_URL")
    ingest_key = os.getenv("WEBHOOK_INGEST_API_KEY")
    if not service_url or not ingest_key:
        return

    attempt_number = QuizAttempt.query.filter(
        QuizAttempt.user_id == quiz_attempt.user_id,
        QuizAttempt.status == 'completed',
        QuizAttempt.id <= quiz_attempt.id
    ).count()

    payload = {
        "event_id": quiz_attempt.id,
        "event_type": "quiz_completed",
        "user_id": quiz_attempt.user_id,
        "quiz_id": quiz_attempt.quiz_id,       # None for general quizzes. Good.
        "attempt_number": attempt_number,
        "attempt_id": quiz_attempt.id,
        "score": quiz_attempt.score,
        "completed_at": quiz_attempt.finished_at.replace(tzinfo=timezone.utc).isoformat() if quiz_attempt.finished_at else None,
    }

    try:
        response = httpx.post(service_url, json=payload,
                              headers={"X-Ingest-Api-Key": ingest_key}, timeout=2.0)
        response.raise_for_status()
    except (httpx.HTTPError, httpx.InvalidURL, ImportError, ValueError) as error:
        # The quiz score is already committed, so delivery failures stay in the logs.
        current_app.logger.warning(
            "Quiz completion event %s could not be sent (%s).",
            payload["event_id"], type(error).__name__,
        )
