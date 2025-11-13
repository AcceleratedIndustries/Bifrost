# Bifrost

**Bidirectional Notification System for Claude Code**

Bifrost creates a communication bridge between Claude Code running on your dev machine and your iPhone via Signal messaging. Get notified when Claude Code needs input, respond from your phone, and have those responses automatically injected back into the terminal.  

The name "Bifrost" comes from Nordic mythology.  The Bifrost Bridge connects Midgard (Earth) to Valhalla.  The Bifrost tool, is a "bridge" between Claude Code in your terminal and the Signal app on your phone. This way, during long builds and tests, you aren't tethered to your computer.  NB: This isn't a release version, it is very alpha.  If you try it, I'd be pleased to receive bug reports, comments, etc.  

Built by [Accelerated Industries](https://acceleratedindustries.com) for Arch Linux with Hyprland/Wayland.
FYI: Built using a tiny portion of Anthropic's $1000 credit for the newly released web version of Claude Code.

## Features

- **Bidirectional Communication**: Send notifications from Claude Code to Signal and receive responses back
- **Automatic Terminal Injection**: Responses are automatically typed into your terminal using ydotool
- **State Management**: Track pending requests, timeouts, and response history
- **CLI Management**: Start/stop daemon, view status, check logs, and more
- **Systemd Integration**: Run as a user service for automatic startup
- **Secure**: Input sanitization and configurable timeouts

## System Requirements

- **OS**: Arch Linux (adaptable to other distros)
- **Compositor**: Hyprland (Wayland) - focus management uses hyprctl
- **Terminal Automation**: ydotool (for Wayland input injection)
- **Messaging**: signal-cli
- **Python**: 3.9+

## Architecture

### Components

1. **bifrost-send** - Called by Claude Code hooks to send notifications via Signal
2. **bifrost-listen** - Daemon that polls Signal for responses and injects them into the terminal
3. **bifrost** - Main CLI tool for management (start/stop daemon, check status, etc.)

### Data Flow

1. Claude Code triggers Notification hook → `bifrost-send` receives JSON on stdin
2. `bifrost-send` generates unique message ID and sends via Signal
3. You respond via Signal on your iPhone
4. `bifrost-listen` polls Signal, receives your response
5. `bifrost-listen` matches response to pending request via message ID
6. `bifrost-listen` uses ydotool to type response into Claude Code's terminal

## Installation

### 1. Install System Dependencies

```bash
# Install signal-cli from AUR
yay -S signal-cli

# ydotool should already be installed and running
# If not:
sudo pacman -S ydotool
systemctl --user enable --now ydotoold.service
```

### 2. Set Up Signal CLI

Signal CLI needs to be linked to your Signal account. You have two options:

#### Option A: Link as Secondary Device (Recommended)

This links your computer as a secondary device to your existing Signal account:

```bash
# Generate QR code for linking
signal-cli -a +YOUR_PHONE_NUMBER link -n "Bifrost"

# This will display a QR code in the terminal
# Scan it with your phone: Signal → Settings → Linked Devices → Add Device
```

#### Option B: Register New Account

Only use this if you want to dedicate a separate phone number:

```bash
# Register new number
signal-cli -a +YOUR_PHONE_NUMBER register

# Verify with code received via SMS
signal-cli -a +YOUR_PHONE_NUMBER verify CODE
```

#### Verify Signal CLI Works

```bash
# Test sending a message to yourself
signal-cli -a +YOUR_PHONE_NUMBER send -m "Test message" +RECIPIENT_NUMBER

# Test receiving messages
signal-cli -a +YOUR_PHONE_NUMBER receive
```

### 3. Install Bifrost

```bash
# Clone the repository
git clone https://github.com/AcceleratedIndustries/Bifrost.git
cd Bifrost

# Install in development mode
pip install -e .

# Or install system-wide
sudo python setup.py install
```

### 4. Configure Bifrost

```bash
# Initialize configuration
bifrost config --init

# Edit configuration
bifrost config --edit

# Or manually edit ~/.config/bifrost/config.json
# Set:
#   - signal.phone_number: Your Signal phone number
#   - signal.recipient: Phone number to receive notifications (usually same as phone_number)
```

Example configuration:

```json
{
  "signal": {
    "phone_number": "+12345678900",
    "recipient": "+12345678900",
    "cli_path": "/usr/bin/signal-cli"
  },
  "terminal": {
    "tool": "ydotool"
  },
  "daemon": {
    "poll_interval": 2,
    "request_timeout": 300
  }
}
```

### 5. Set Up Claude Code Hook

Add the notification hook to Claude Code's settings file at `~/.claude/settings.json`:

```json
{
  "hooks": {
    "Notification": [
      {
        "matcher": "permission_prompt",
        "hooks": [
          {
            "type": "command",
            "command": "/usr/local/bin/bifrost-send"
          }
        ]
      }
    ]
  }
}
```

Adjust the path to `bifrost-send` based on where it was installed:
- Development install: `/path/to/Bifrost/bin/bifrost-send`
- System install: `/usr/local/bin/bifrost-send` or `/usr/bin/bifrost-send`

### 6. Start the Daemon

```bash
# Start manually in foreground (for testing)
bifrost start -f

# Start in background
bifrost start

# Or set up systemd service (recommended)
# Copy service file
mkdir -p ~/.config/systemd/user
cp systemd/bifrost.service ~/.config/systemd/user/

# Edit service file to use correct path to bifrost-listen
vi ~/.config/systemd/user/bifrost.service

# Enable and start service
systemctl --user enable --now bifrost.service

# Check status
systemctl --user status bifrost.service
```

## Usage

### CLI Commands

```bash
# Start the daemon
bifrost start
bifrost start -f  # Run in foreground

# Stop the daemon
bifrost stop

# Restart the daemon
bifrost restart

# Check status
bifrost status

# View logs
bifrost logs           # Show last 50 lines
bifrost logs -f        # Follow logs
bifrost logs -n 100    # Show last 100 lines

# View response history
bifrost history
bifrost history -n 50  # Show last 50 entries

# Clear history
bifrost clear
bifrost clear -y       # Skip confirmation

# Configuration
bifrost config         # Show config
bifrost config --show  # Show config (same)
bifrost config --edit  # Edit in $EDITOR
bifrost config --init  # Initialize with defaults

# Test notification
bifrost test-send
bifrost test-send -m "Custom test message"
```

### Testing the System

1. **Test Signal CLI independently:**
   ```bash
   signal-cli -a +YOUR_NUMBER send -m "Test" +YOUR_NUMBER
   signal-cli -a +YOUR_NUMBER receive
   ```

2. **Test ydotool:**
   ```bash
   # In a terminal, this should type "test"
   ydotool type "test"
   ```

3. **Test Bifrost notification:**
   ```bash
   bifrost test-send
   # Check your phone for the notification
   # Reply with "yes" or "test response"
   # Watch the terminal for the injected response
   ```

4. **Test with Claude Code:**
   - Start Claude Code
   - Trigger a permission prompt (e.g., run a bash command)
   - Check your phone for the notification
   - Reply with "yes" or "no"
   - The response should be automatically typed into Claude Code

### Message Format

Notifications sent to Signal look like this:

```
--- Claude Code Notification ---
ID: a1b2c3d4
Session: abc123...
Type: permission_prompt

Claude needs your permission to use Bash

Reply with your response or 'cancel' to ignore.
```

### Response Handling

The system normalizes common responses:
- `y`, `yes`, `yeah`, `yep`, `sure`, `ok`, `okay`, `approve` → `yes`
- `n`, `no`, `nope`, `deny`, `cancel`, `nah` → `no`
- Any other text → passed through as-is

## Configuration

### Configuration File

Location: `~/.config/bifrost/config.json`

```json
{
  "signal": {
    "phone_number": "+12345678900",      // Your Signal number
    "recipient": "+12345678900",          // Where to send notifications
    "cli_path": "/usr/bin/signal-cli"    // Path to signal-cli
  },
  "terminal": {
    "tool": "ydotool"                    // Terminal automation tool
  },
  "daemon": {
    "poll_interval": 2,                  // Poll Signal every N seconds
    "request_timeout": 300,               // Timeout after 5 minutes
    "log_file": "~/.config/bifrost/bifrost.log",
    "pid_file": "~/.config/bifrost/bifrost.pid"
  },
  "state": {
    "db_path": "~/.config/bifrost/state.json"  // State database
  }
}
```

### State Management

Bifrost maintains state in `~/.config/bifrost/state.json`:

- **Pending Requests**: Active notifications waiting for responses
- **History**: Completed requests with responses and status
- **Cleanup**: Automatic removal of expired requests (after timeout)

### Logging

Logs are written to `~/.config/bifrost/bifrost.log` and include:
- Daemon start/stop events
- Messages sent and received
- Response injection attempts
- Errors and warnings

View logs:
```bash
bifrost logs -f     # Follow live
tail -f ~/.config/bifrost/bifrost.log
```

## Troubleshooting

### Signal CLI Issues

**Problem**: `signal-cli not found`
```bash
# Install signal-cli
yay -S signal-cli

# Update config with correct path
which signal-cli
bifrost config --edit
```

**Problem**: Messages not sending/receiving
```bash
# Test Signal CLI directly
signal-cli -a +YOUR_NUMBER send -m "test" +YOUR_NUMBER
signal-cli -a +YOUR_NUMBER receive

# Check if registered
signal-cli -a +YOUR_NUMBER listIdentities
```

**Problem**: "Not registered" error
```bash
# Re-link device
signal-cli -a +YOUR_NUMBER link -n "Bifrost"
```

### ydotool Issues

**Problem**: `ydotool not found`
```bash
sudo pacman -S ydotool
systemctl --user enable --now ydotoold.service
```

**Problem**: ydotool not injecting text
```bash
# Check daemon is running
systemctl --user status ydotoold.service

# Test manually
ydotool type "test"

# Check permissions
ls -la /run/user/$UID/ydotool_socket
```

### Daemon Issues

**Problem**: Daemon won't start
```bash
# Check logs
bifrost logs

# Check config validation
bifrost status

# Run in foreground for debugging
bifrost start -f
```

**Problem**: Daemon crashes
```bash
# View recent logs
bifrost logs -n 200

# Check systemd journal
journalctl --user -u bifrost.service -f
```

### Response Injection Issues

**Problem**: Responses not being injected
```bash
# Verify ydotool works
ydotool type "test"

# Check daemon logs
bifrost logs -f

# Verify terminal is focused
# On Hyprland, the daemon tries to auto-focus
```

**Problem**: Wrong terminal receives input
```bash
# Currently uses most recent pending request
# Ensure only one Claude Code session is active
# Or focus the correct terminal manually before response arrives
```

## Advanced Usage

### Multiple Claude Code Sessions

Currently, Bifrost matches responses to the most recent pending request. For multiple concurrent sessions, you may need to:

1. Manually track which notification corresponds to which session
2. Ensure only one session has pending prompts at a time
3. Focus the correct terminal before the response arrives

### Custom Terminal Focus

If not using Hyprland, you may need to manually focus the terminal before responses arrive, or modify `bifrost/terminal.py` to add focus management for your window manager.

### Extending Response Parsing

To add custom response parsing, edit `bifrost/signal_client.py` in the `MessageParser` class:

```python
@staticmethod
def normalize_response(response: str) -> str:
    # Add your custom mappings here
    lower = response.lower().strip()

    if lower in ["custom", "value"]:
        return "mapped_value"

    # ... existing code ...
```

## Security Considerations

- **Input Sanitization**: All responses are sanitized before injection to prevent command injection
- **Length Limits**: Responses are limited to 1000 characters by default
- **Timeouts**: Requests expire after 5 minutes (configurable)
- **Phone Number Verification**: Only messages from configured recipient are processed
- **No Secrets in Messages**: Session IDs are truncated in Signal messages

## Development

### Project Structure

```
Bifrost/
├── bifrost/                    # Python package
│   ├── __init__.py
│   ├── config.py              # Configuration handling
│   ├── signal_client.py       # Signal CLI wrapper
│   ├── terminal.py            # ydotool integration
│   ├── state.py               # State management
│   └── daemon.py              # Daemon main loop
├── bin/
│   ├── bifrost                # Main CLI tool
│   ├── bifrost-send           # Hook script
│   └── bifrost-listen         # Daemon entry point
├── systemd/
│   └── bifrost.service        # Systemd service file
├── config/
│   └── config.example.json    # Example configuration
├── setup.py                   # Installation script
├── README.md
└── LICENSE
```

### Running Tests

```bash
# Manual testing
bifrost test-send

# Test Signal CLI
signal-cli -a +NUMBER receive

# Test ydotool
ydotool type "test"
```

### Contributing

This is an internal tool for Accelerated Industries, but contributions and suggestions are welcome via GitHub issues and pull requests.

## FAQ

**Q: Can I use this with other messaging services?**
A: The architecture is modular - you could swap out `signal_client.py` for another service, but Signal is the only currently supported backend.

**Q: Does this work on X11?**
A: ydotool works on both Wayland and X11. The focus management is Hyprland-specific but can be adapted for other window managers.

**Q: Can I receive notifications for all Claude Code events?**
A: You can configure hooks for any Claude Code event type in `~/.claude/settings.json`. See Claude Code documentation for available hook types.

**Q: What happens if my phone is offline?**
A: Messages will queue in Signal and be delivered when your phone comes online. However, the request may time out (default 5 minutes) before you can respond.

**Q: Can I use this with multiple phones?**
A: Signal CLI can only be linked to one primary account. You could set up multiple instances with different phone numbers, but that's not currently supported by the configuration.

## License

See LICENSE file for details.

## Support

For issues, questions, or contributions:
- GitHub Issues: https://github.com/AcceleratedIndustries/Bifrost/issues
- Documentation: This README
- Logs: `bifrost logs -f`

## Changelog

### v0.1.0 - Initial Release
- Bidirectional Signal notifications
- Automatic terminal injection via ydotool
- State management and history
- CLI management tools
- Systemd service integration
- Support for Arch Linux + Hyprland

---

Built with ❤️ by Accelerated Industries
