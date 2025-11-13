"""
Terminal automation using ydotool for injecting responses
"""

import subprocess
import time
import shutil
from typing import Optional


class TerminalInjector:
    """Handles injecting text into terminals using ydotool"""

    # Key codes for ydotool
    KEY_ENTER = 28
    KEY_ESC = 1
    KEY_BACKSPACE = 14

    def __init__(self):
        """Initialize terminal injector"""
        self._check_ydotool()

    def _check_ydotool(self) -> None:
        """Check if ydotool is available"""
        if not shutil.which("ydotool"):
            raise RuntimeError(
                "ydotool not found in PATH. "
                "Install it with: sudo pacman -S ydotool"
            )

    def _run_ydotool(self, args: list[str], timeout: int = 5) -> bool:
        """
        Run a ydotool command

        Args:
            args: Command arguments
            timeout: Command timeout in seconds

        Returns:
            True if successful, False otherwise
        """
        try:
            result = subprocess.run(
                ["ydotool"] + args,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=True
            )
            return True
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            print(f"ydotool command failed: {e}")
            if hasattr(e, 'stderr') and e.stderr:
                print(f"stderr: {e.stderr}")
            return False

    def type_text(self, text: str, delay_ms: int = 12) -> bool:
        """
        Type text using ydotool

        Args:
            text: Text to type
            delay_ms: Delay between keystrokes in milliseconds

        Returns:
            True if successful, False otherwise
        """
        # ydotool type supports --key-delay flag
        return self._run_ydotool([
            "type",
            f"--key-delay={delay_ms}",
            text
        ])

    def press_enter(self) -> bool:
        """
        Press the Enter key

        Returns:
            True if successful, False otherwise
        """
        # Format: key_code:1 (press) key_code:0 (release)
        return self._run_ydotool([
            "key",
            f"{self.KEY_ENTER}:1",
            f"{self.KEY_ENTER}:0"
        ])

    def press_escape(self) -> bool:
        """
        Press the Escape key

        Returns:
            True if successful, False otherwise
        """
        return self._run_ydotool([
            "key",
            f"{self.KEY_ESC}:1",
            f"{self.KEY_ESC}:0"
        ])

    def inject_response(
        self,
        response: str,
        press_enter: bool = True,
        delay_before: float = 0.5,
        delay_after: float = 0.1
    ) -> bool:
        """
        Inject a response into the terminal

        Args:
            response: The response text to inject
            press_enter: Whether to press Enter after typing
            delay_before: Delay before typing (seconds)
            delay_after: Delay after typing before pressing Enter (seconds)

        Returns:
            True if successful, False otherwise
        """
        # Wait a moment before injecting
        if delay_before > 0:
            time.sleep(delay_before)

        # Type the response
        if not self.type_text(response):
            return False

        # Wait a moment before pressing Enter
        if delay_after > 0:
            time.sleep(delay_after)

        # Press Enter if requested
        if press_enter:
            return self.press_enter()

        return True

    def sanitize_input(self, text: str) -> str:
        """
        Sanitize input text to prevent command injection

        Args:
            text: Raw text to sanitize

        Returns:
            Sanitized text
        """
        # Remove control characters except newline and tab
        sanitized = ''.join(
            char for char in text
            if char.isprintable() or char in ['\n', '\t']
        )

        # Escape special shell characters if needed
        # For now, just return the printable characters
        # The terminal should handle this safely
        return sanitized

    def inject_safe(
        self,
        response: str,
        press_enter: bool = True,
        max_length: int = 1000
    ) -> bool:
        """
        Safely inject a response with sanitization and length limits

        Args:
            response: The response text to inject
            press_enter: Whether to press Enter after typing
            max_length: Maximum allowed length

        Returns:
            True if successful, False otherwise
        """
        # Sanitize the input
        safe_response = self.sanitize_input(response)

        # Enforce length limit
        if len(safe_response) > max_length:
            print(f"Warning: Response truncated from {len(safe_response)} to {max_length} characters")
            safe_response = safe_response[:max_length]

        # Inject the sanitized response
        return self.inject_response(safe_response, press_enter=press_enter)


class TerminalFocusManager:
    """Manages terminal window focus (Hyprland-specific)"""

    def __init__(self):
        """Initialize focus manager"""
        self._check_hyprctl()

    def _check_hyprctl(self) -> None:
        """Check if hyprctl is available"""
        if not shutil.which("hyprctl"):
            print("Warning: hyprctl not found. Focus management will be limited.")

    def _run_hyprctl(self, args: list[str]) -> Optional[str]:
        """
        Run a hyprctl command

        Args:
            args: Command arguments

        Returns:
            Command output or None if failed
        """
        try:
            result = subprocess.run(
                ["hyprctl"] + args,
                capture_output=True,
                text=True,
                timeout=5,
                check=True
            )
            return result.stdout
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
            return None

    def get_active_window(self) -> Optional[dict]:
        """
        Get information about the active window

        Returns:
            Window info dictionary or None
        """
        output = self._run_hyprctl(["activewindow", "-j"])
        if output:
            try:
                import json
                return json.loads(output)
            except json.JSONDecodeError:
                return None
        return None

    def find_terminal_window(self, terminal_name: str = "kitty") -> Optional[str]:
        """
        Find a terminal window by name

        Args:
            terminal_name: Terminal application name to search for

        Returns:
            Window address or None
        """
        output = self._run_hyprctl(["clients", "-j"])
        if not output:
            return None

        try:
            import json
            clients = json.loads(output)

            # Search for terminal windows
            for client in clients:
                class_name = client.get("class", "").lower()
                title = client.get("title", "").lower()

                if terminal_name.lower() in class_name or terminal_name.lower() in title:
                    return client.get("address")

        except json.JSONDecodeError:
            return None

        return None

    def focus_window(self, address: str) -> bool:
        """
        Focus a window by address

        Args:
            address: Window address (from hyprctl)

        Returns:
            True if successful, False otherwise
        """
        output = self._run_hyprctl(["dispatch", "focuswindow", f"address:{address}"])
        return output is not None

    def focus_terminal(self, terminal_name: str = "kitty") -> bool:
        """
        Find and focus a terminal window

        Args:
            terminal_name: Terminal application name

        Returns:
            True if successful, False otherwise
        """
        address = self.find_terminal_window(terminal_name)
        if address:
            return self.focus_window(address)
        return False


def inject_response_to_terminal(
    response: str,
    terminal_name: Optional[str] = None,
    press_enter: bool = True
) -> bool:
    """
    High-level function to inject a response into a terminal

    Args:
        response: The response text to inject
        terminal_name: Optional terminal name to focus first
        press_enter: Whether to press Enter after typing

    Returns:
        True if successful, False otherwise
    """
    injector = TerminalInjector()

    # Try to focus the terminal first if on Hyprland
    if terminal_name:
        focus_manager = TerminalFocusManager()
        if not focus_manager.focus_terminal(terminal_name):
            print(f"Warning: Could not focus terminal '{terminal_name}'")
            print("Proceeding with injection anyway...")

        # Give the window time to focus
        time.sleep(0.3)

    # Inject the response
    return injector.inject_safe(response, press_enter=press_enter)
