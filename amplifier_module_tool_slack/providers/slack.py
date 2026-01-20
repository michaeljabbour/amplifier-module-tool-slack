"""Slack collaboration provider."""

import os
from dataclasses import dataclass

import httpx
from slack_sdk.web.async_client import AsyncWebClient
from slack_sdk.errors import SlackApiError

# Import base types from core module
from amplifier_module_tool_collab_core import (
    CollaborationProvider,
    User,
    Channel,
    Message,
    Document,
    Task,
)


@dataclass
class SlackConfig:
    """Slack configuration."""
    bot_token: str
    app_token: str | None = None
    webhooks: dict[str, str] | None = None  # channel_name -> webhook_url
    
    @classmethod
    def from_env(cls) -> "SlackConfig":
        """Load configuration from environment variables."""
        bot_token = os.environ.get("SLACK_BOT_TOKEN")
        
        if not bot_token:
            raise ValueError("Missing required environment variable: SLACK_BOT_TOKEN")
        
        app_token = os.environ.get("SLACK_APP_TOKEN")
        
        # Parse webhooks: "general=url1,alerts=url2,handoffs=url3"
        webhooks = {}
        webhook_str = os.environ.get("SLACK_WEBHOOKS", "")
        if webhook_str:
            for pair in webhook_str.split(","):
                if "=" in pair:
                    name, url = pair.split("=", 1)
                    webhooks[name.strip()] = url.strip()
        
        return cls(
            bot_token=bot_token,
            app_token=app_token,
            webhooks=webhooks or None,
        )


class SlackProvider(CollaborationProvider):
    """Slack collaboration provider using Slack SDK."""
    
    def __init__(self, config: dict | None = None):
        """Initialize the Slack provider.
        
        Args:
            config: Optional config dict. If not provided, loads from environment.
        """
        self._config = SlackConfig.from_env()
        self._client = AsyncWebClient(token=self._config.bot_token)
    
    @property
    def name(self) -> str:
        return "slack"
    
    # =========================================================================
    # Users & Directory
    # =========================================================================
    
    async def list_users(self, limit: int = 25) -> list[User]:
        """List users in the Slack workspace."""
        try:
            result = await self._client.users_list(limit=limit)
            users = []
            for member in result.get("members", []):
                if member.get("deleted") or member.get("is_bot"):
                    continue
                profile = member.get("profile", {})
                users.append(User(
                    id=member["id"],
                    display_name=profile.get("display_name") or profile.get("real_name", ""),
                    email=profile.get("email"),
                    department=profile.get("title"),
                ))
            return users[:limit]
        except SlackApiError as e:
            raise RuntimeError(f"Failed to list users: {e.response['error']}")
    
    async def get_user(self, user_id: str) -> User:
        """Get a specific user by ID."""
        try:
            result = await self._client.users_info(user=user_id)
            member = result["user"]
            profile = member.get("profile", {})
            return User(
                id=member["id"],
                display_name=profile.get("display_name") or profile.get("real_name", ""),
                email=profile.get("email"),
                department=profile.get("title"),
            )
        except SlackApiError as e:
            raise RuntimeError(f"Failed to get user: {e.response['error']}")
    
    # =========================================================================
    # Channels & Messaging
    # =========================================================================
    
    async def list_channels(self, team_id: str | None = None) -> list[Channel]:
        """List Slack channels."""
        try:
            result = await self._client.conversations_list(
                types="public_channel,private_channel",
                limit=100,
            )
            return [
                Channel(
                    id=ch["id"],
                    name=ch["name"],
                    description=ch.get("purpose", {}).get("value"),
                    team_id=ch.get("shared_team_ids", [None])[0] if ch.get("shared_team_ids") else None,
                )
                for ch in result.get("channels", [])
            ]
        except SlackApiError as e:
            raise RuntimeError(f"Failed to list channels: {e.response['error']}")
    
    async def get_messages(
        self, 
        channel_id: str, 
        limit: int = 20,
        team_id: str | None = None,
    ) -> list[Message]:
        """Get recent messages from a Slack channel."""
        try:
            result = await self._client.conversations_history(
                channel=channel_id,
                limit=limit,
            )
            messages = []
            for msg in result.get("messages", []):
                # Get user info for display name
                sender = msg.get("user", "Unknown")
                if sender != "Unknown":
                    try:
                        user_info = await self._client.users_info(user=sender)
                        profile = user_info["user"].get("profile", {})
                        sender = profile.get("display_name") or profile.get("real_name", sender)
                    except SlackApiError:
                        pass
                
                messages.append(Message(
                    id=msg.get("ts", ""),
                    content=msg.get("text", ""),
                    sender=sender,
                    timestamp=msg.get("ts", ""),
                    channel_id=channel_id,
                ))
            return messages
        except SlackApiError as e:
            raise RuntimeError(f"Failed to get messages: {e.response['error']}")
    
    async def post_message(
        self,
        channel_name: str,
        message: str,
        title: str | None = None,
    ) -> bool:
        """Post a message to a Slack channel.
        
        Uses webhook if available, otherwise uses the API.
        """
        # Try webhook first (simpler, works without channel membership)
        if self._config.webhooks and channel_name in self._config.webhooks:
            webhook_url = self._config.webhooks[channel_name]
            
            if title:
                payload = {
                    "blocks": [
                        {
                            "type": "header",
                            "text": {"type": "plain_text", "text": title}
                        },
                        {
                            "type": "section",
                            "text": {"type": "mrkdwn", "text": message}
                        }
                    ]
                }
            else:
                payload = {"text": message}
            
            async with httpx.AsyncClient() as client:
                response = await client.post(webhook_url, json=payload)
                return response.status_code == 200
        
        # Fall back to API
        try:
            # Find channel by name
            channels = await self.list_channels()
            channel = next((c for c in channels if c.name == channel_name), None)
            
            if not channel:
                raise ValueError(f"Channel '{channel_name}' not found")
            
            if title:
                full_message = f"*{title}*\n{message}"
            else:
                full_message = message
            
            await self._client.chat_postMessage(
                channel=channel.id,
                text=full_message,
                mrkdwn=True,
            )
            return True
        except SlackApiError as e:
            raise RuntimeError(f"Failed to post message: {e.response['error']}")
    
    # =========================================================================
    # Files (Slack Files API)
    # =========================================================================
    
    async def list_documents(
        self, 
        folder_path: str | None = None,
        site_id: str | None = None,
    ) -> list[Document]:
        """List files in Slack (channel or all)."""
        try:
            kwargs = {"count": 100}
            if folder_path:
                # folder_path is treated as channel name
                channels = await self.list_channels()
                channel = next((c for c in channels if c.name == folder_path), None)
                if channel:
                    kwargs["channel"] = channel.id
            
            result = await self._client.files_list(**kwargs)
            return [
                Document(
                    id=f["id"],
                    name=f.get("name", ""),
                    path=f.get("permalink", ""),
                    web_url=f.get("permalink"),
                    size=f.get("size"),
                )
                for f in result.get("files", [])
            ]
        except SlackApiError as e:
            raise RuntimeError(f"Failed to list files: {e.response['error']}")
    
    async def upload_document(
        self,
        name: str,
        content: bytes | str,
        folder_path: str | None = None,
        site_id: str | None = None,
    ) -> Document:
        """Upload a file to Slack."""
        try:
            if isinstance(content, str):
                content = content.encode("utf-8")
            
            kwargs = {
                "content": content,
                "filename": name,
                "title": name,
            }
            
            if folder_path:
                # folder_path is channel name
                channels = await self.list_channels()
                channel = next((c for c in channels if c.name == folder_path), None)
                if channel:
                    kwargs["channels"] = channel.id
            
            result = await self._client.files_upload_v2(**kwargs)
            f = result.get("file", {})
            return Document(
                id=f.get("id", ""),
                name=name,
                path=f.get("permalink", ""),
                web_url=f.get("permalink"),
                size=f.get("size"),
            )
        except SlackApiError as e:
            raise RuntimeError(f"Failed to upload file: {e.response['error']}")
    
    async def download_document(
        self,
        document_id: str,
        site_id: str | None = None,
    ) -> bytes:
        """Download a file from Slack."""
        try:
            # Get file info first
            result = await self._client.files_info(file=document_id)
            file_info = result.get("file", {})
            url = file_info.get("url_private_download") or file_info.get("url_private")
            
            if not url:
                raise ValueError("File URL not available")
            
            # Download with auth header
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    url,
                    headers={"Authorization": f"Bearer {self._config.bot_token}"}
                )
                return response.content
        except SlackApiError as e:
            raise RuntimeError(f"Failed to download file: {e.response['error']}")
    
    # =========================================================================
    # Tasks (Slack doesn't have native tasks - stub)
    # =========================================================================
    
    async def list_tasks(self, plan_id: str | None = None) -> list[Task]:
        """Slack doesn't have native task management."""
        return []
    
    # =========================================================================
    # Email (Not applicable for Slack)
    # =========================================================================
    
    async def send_email(
        self,
        to: list[str],
        subject: str,
        body: str,
        from_user: str | None = None,
    ) -> bool:
        """Slack doesn't support email - use DMs instead."""
        raise NotImplementedError("Slack does not support email. Use post_message with DM channel.")
