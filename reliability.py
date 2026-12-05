import time
import groq

RETRYABLE_ERRORS = (
    groq.APIConnectionError,
    groq.APITimeoutError,
    groq.RateLimitError,
    groq.InternalServerError,
)


def is_retryable(error):
    return isinstance(error, RETRYABLE_ERRORS)


def retry_delay(attempt):
    return min(2 ** attempt, 8)

