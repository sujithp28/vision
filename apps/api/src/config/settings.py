"""API settings: re-exports the single configuration from packages.shared.config.

This module used to define a second, conflicting Settings class
(defect B9 / S10). Use :func:`packages.shared.config.get_settings`.
"""

from packages.shared.config import Settings, get_settings

settings: Settings = get_settings()

__all__ = ["Settings", "get_settings", "settings"]
