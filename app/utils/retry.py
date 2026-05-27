import logging
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.errors import LLMError

logger = logging.getLogger(__name__)


def retry_on_rate_limit(function):
    return retry(
        retry=retry_if_exception_type(LLMError),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        stop=stop_after_attempt(4),
    )(function)
