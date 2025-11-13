# Bifrost Quick Start Guide

Fast track to getting Bifrost up and running on Arch Linux.

## 1. Install Dependencies (5 minutes)

```bash
# Install signal-cli
yay -S signal-cli

# Verify ydotool is running
systemctl --user status ydotoold.service
# If not running:
sudo pacman -S ydotool
systemctl --user enable --now ydotoold.service
```

## 2. Link Signal CLI (5 minutes)

```bash
# Link as secondary device (recommended)
signal-cli -a +YOUR_PHONE_NUMBER link -n "Bifrost"

# Scan the QR code with your phone:
# Signal → Settings → Linked Devices → Add Device

# Verify it works
signal-cli -a +YOUR_PHONE_NUMBER send -m "Test" +YOUR_PHONE_NUMBER
signal-cli -a +YOUR_PHONE_NUMBER receive
```

## 3. Install Bifrost (2 minutes)

```bash
cd /path/to/Bifrost

# Install in development mode
pip install -e .

# Or system-wide
sudo python setup.py install
```

## 4. Configure Bifrost (2 minutes)

```bash
# Initialize configuration
bifrost config --init

# Edit configuration
bifrost config --edit

# Set these values:
# - signal.phone_number: +YOUR_PHONE_NUMBER
# - signal.recipient: +YOUR_PHONE_NUMBER (same as above)
```

## 5. Test Bifrost (3 minutes)

```bash
# Test sending a notification
bifrost test-send

# You should receive a Signal message on your phone
# Reply with "test response"
# The response should be typed into your terminal
```

## 6. Set Up Claude Code Hook (3 minutes)

Add to `~/.claude/settings.json`:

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

Adjust path based on where bifrost-send was installed:
```bash
which bifrost-send
```

## 7. Start the Daemon (1 minute)

```bash
# Start in foreground for testing
bifrost start -f

# Or start in background
bifrost start

# Check status
bifrost status
```

## 8. Set Up Systemd (Optional, 2 minutes)

```bash
# Copy service file
mkdir -p ~/.config/systemd/user
cp systemd/bifrost.service ~/.config/systemd/user/

# Edit to set correct path
vi ~/.config/systemd/user/bifrost.service
# Change ExecStart to point to your bifrost-listen

# Enable and start
systemctl --user enable --now bifrost.service
systemctl --user status bifrost.service
```

## 9. Test with Claude Code (2 minutes)

```bash
# Start Claude Code
claude

# Trigger a permission prompt (e.g., run bash command)
# You should receive a notification on your phone
# Reply with "yes" or "no"
# Response should be automatically typed into Claude Code
```

## Troubleshooting Quick Checks

```bash
# Check signal-cli works
signal-cli -a +NUMBER send -m "test" +NUMBER
signal-cli -a +NUMBER receive

# Check ydotool works
ydotool type "test"

# Check bifrost daemon
bifrost status
bifrost logs -f

# Check config is valid
bifrost config --show
```

## Common Issues

**Signal CLI not working**: Re-link with `signal-cli -a +NUMBER link -n "Bifrost"`

**ydotool not working**: Check daemon with `systemctl --user status ydotoold.service`

**Responses not injecting**: Make sure terminal is focused and bifrost daemon is running

**Config invalid**: Run `bifrost config --edit` and verify phone numbers are set

## Next Steps

- Read full README.md for detailed documentation
- Check logs with `bifrost logs -f`
- View history with `bifrost history`
- Customize config for your needs

Total setup time: ~25 minutes
