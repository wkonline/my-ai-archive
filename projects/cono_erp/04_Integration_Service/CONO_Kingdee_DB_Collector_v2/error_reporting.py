"""Format exception stacks without including local variables."""
import traceback


def exception_details(exc, secrets=()):
    text = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    for secret in secrets:
        if secret:
            text = text.replace(str(secret), "[REDACTED]")
    return text
