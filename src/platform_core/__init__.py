"""Platform core package unifying API orchestration, gateway routing, guardrails, and retrieval."""

from platform_core.settings_loader import PlatformConfig, load_platform_config

__all__ = ["PlatformConfig", "load_platform_config"]
