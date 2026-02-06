"""Amplifier Slack collaboration module.

Provides Slack integration:
- Channels and messaging
- File upload/download
- User directory
- Webhook support
"""

from amplifier_core import ModuleCoordinator
from amplifier_module_tool_collab_core import register_provider
from .providers.slack import SlackProvider

__all__ = ["SlackProvider", "mount"]

# Register provider with core module
register_provider("slack", SlackProvider)


async def mount(coordinator: ModuleCoordinator, config: dict) -> None:
    """Mount Slack collaboration to an Amplifier session.

    The provider is auto-registered on import. Tools from collab-core
    can use provider_name='slack' to access Slack functionality.
    """
    pass  # Provider registration happens on import
