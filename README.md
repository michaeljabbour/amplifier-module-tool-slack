# amplifier-module-tool-slack

Slack collaboration module for Amplifier. Extends `tool-collab-core` with Slack support.

## Features

- **Channel Messaging** - Post and read Slack channel messages
- **File Operations** - Upload/download files via Slack Files API
- **User Directory** - List workspace members
- **Webhook Support** - Simple posting via Incoming Webhooks

## Installation

```bash
pip install amplifier-module-tool-slack
```

Or from source:
```bash
pip install git+https://github.com/michaeljabbour/amplifier-module-tool-slack
```

## Configuration

### Required: Bot Token

```bash
export SLACK_BOT_TOKEN="xoxb-your-bot-token"
```

### Optional: Webhooks (Recommended for Posting)

```bash
export SLACK_WEBHOOKS="general=https://hooks.slack.com/...,alerts=https://hooks.slack.com/...,handoffs=https://hooks.slack.com/..."
```

## Slack App Setup

1. Go to https://api.slack.com/apps
2. Create New App → From scratch
3. Add Bot Token Scopes:
   - `channels:history` - Read messages
   - `channels:read` - List channels
   - `chat:write` - Post messages
   - `files:read` - Read files
   - `files:write` - Upload files
   - `users:read` - List users
   - `users:read.email` - Read user emails
4. Install to Workspace
5. Copy the Bot User OAuth Token

### Setting Up Webhooks

1. Go to Incoming Webhooks in your app settings
2. Activate Incoming Webhooks
3. Add webhook for each channel you need
4. Copy the webhook URLs

## Usage

### With Amplifier Bundle

```yaml
# In your bundle
tools:
  - module: tool-collab-core
    source: git+https://github.com/michaeljabbour/amplifier-module-tool-collab-core
  - module: tool-slack
    source: git+https://github.com/michaeljabbour/amplifier-module-tool-slack
```

Then use the collab tools with `provider_name='slack'`:

```python
collab_channels(operation="post", channel_name="general", 
    message="Hello from Amplifier!", provider_name="slack")
```

### Direct Python Usage

```python
import asyncio
from amplifier_module_tool_slack import SlackProvider

async def main():
    provider = SlackProvider()
    
    # List users
    users = await provider.list_users(limit=5)
    for user in users:
        print(f"  {user.display_name} ({user.email})")
    
    # Post to channel
    await provider.post_message("general", "Hello from Amplifier!", "Status Update")
    
    # List channels
    channels = await provider.list_channels()
    for ch in channels:
        print(f"  #{ch.name}")

asyncio.run(main())
```

## Feature Comparison with M365

| Feature | Slack | M365 |
|---------|-------|------|
| Channel messaging | ✅ | ✅ |
| File storage | ✅ Files API | ✅ SharePoint |
| User directory | ✅ | ✅ |
| Email | ❌ | ✅ Outlook |
| Tasks | ❌ | ✅ Planner |

## License

MIT
