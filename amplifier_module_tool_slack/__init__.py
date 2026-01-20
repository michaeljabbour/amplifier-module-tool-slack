"""Amplifier Slack collaboration module."""

from .providers.slack import SlackProvider

__all__ = ["SlackProvider", "mount"]


def mount(session):
    """Mount Slack collaboration to an Amplifier session.
    
    This module extends tool-collab-core with Slack support.
    After mounting, the collab_* tools can use provider_name='slack'.
    """
    # Register Slack provider with the core module
    from amplifier_module_tool_collab_core import get_provider
    
    # The provider is registered when imported
    # Tools from collab-core can now use provider_name='slack'
    pass
