"""Turning internal exceptions into messages that are safe to show users (S6).

Exception text can contain file paths, URLs, response bodies from model
servers or fragments of prompts. Routes log the full exception and return
only what :func:`public_error_message` produces.
"""

from __future__ import annotations

GENERIC_MESSAGE = "The request could not be completed. Details are in the server log."


def public_error_message(exc: BaseException) -> str:
    """Return a short, user-facing explanation of ``exc`` that leaks no internals.

    Callers have already logged ``exc`` with its traceback; this text goes to
    the browser or API client. Never include ``str(exc)`` from third-party
    code here.
    """
    # TODO(owner): decide which failures deserve a specific, actionable message.
    # Useful exception types (from packages.ai_core.providers):
    #   - base.ProviderCapabilityError: the request needs a feature the provider lacks
    #   - base.ProviderError: the model server failed or could not be reached
    #     (its message is already sanitised, e.g. "llama_server request failed:
    #     APIConnectionError")
    #   - factory.ProviderConfigurationError: settings are incomplete (missing key)
    # Default until then: one generic message for everything (safe, but unhelpful).
    return GENERIC_MESSAGE


__all__ = ["GENERIC_MESSAGE", "public_error_message"]
