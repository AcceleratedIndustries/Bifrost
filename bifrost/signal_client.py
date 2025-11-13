"""
Signal CLI wrapper for sending and receiving messages
"""

import json
import subprocess
import time
from typing import List, Dict, Any, Optional
from pathlib import Path


class SignalMessage:
    """Represents a Signal message"""

    def __init__(self, data: Dict[str, Any]):
        """
        Initialize from signal-cli JSON output

        Args:
            data: JSON data from signal-cli
        """
        self.raw_data = data
        self.envelope = data.get("envelope", {})

        # Handle both incoming message types
        self.data_message = self.envelope.get("dataMessage", {})
        self.sync_message = self.envelope.get("syncMessage", {})

        # For sent messages (via sync)
        if self.sync_message:
            sent_message = self.sync_message.get("sentMessage", {})
            self.message = sent_message.get("message", "")
            self.timestamp = sent_message.get("timestamp", 0)
            self.source = self.envelope.get("sourceNumber", "")
            self.is_sync = True
        else:
            # For received messages
            self.message = self.data_message.get("message", "")
            self.timestamp = self.data_message.get("timestamp", 0)
            self.source = self.envelope.get("sourceNumber", "")
            self.is_sync = False

        self.source_name = self.envelope.get("sourceName", "")

    def __repr__(self) -> str:
        return f"SignalMessage(from={self.source}, message={self.message[:50]}...)"


class SignalClient:
    """Wrapper for signal-cli operations"""

    def __init__(self, signal_cli_path: str, phone_number: str):
        """
        Initialize Signal CLI client

        Args:
            signal_cli_path: Path to signal-cli binary
            phone_number: Your Signal phone number
        """
        self.signal_cli_path = signal_cli_path
        self.phone_number = phone_number

    def _run_command(
        self,
        args: List[str],
        input_data: Optional[str] = None,
        timeout: int = 30
    ) -> subprocess.CompletedProcess:
        """
        Run a signal-cli command

        Args:
            args: Command arguments
            input_data: Optional stdin data
            timeout: Command timeout in seconds

        Returns:
            Completed process

        Raises:
            subprocess.CalledProcessError: If command fails
            subprocess.TimeoutExpired: If command times out
        """
        cmd = [self.signal_cli_path, "-a", self.phone_number] + args

        try:
            result = subprocess.run(
                cmd,
                input=input_data,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=True
            )
            return result
        except subprocess.CalledProcessError as e:
            print(f"Signal CLI command failed: {e}")
            print(f"stdout: {e.stdout}")
            print(f"stderr: {e.stderr}")
            raise
        except subprocess.TimeoutExpired as e:
            print(f"Signal CLI command timed out after {timeout}s")
            raise

    def send_message(self, recipient: str, message: str) -> bool:
        """
        Send a message via Signal

        Args:
            recipient: Phone number to send to
            message: Message content

        Returns:
            True if successful, False otherwise
        """
        try:
            self._run_command(["send", "-m", message, recipient])
            return True
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            print(f"Failed to send message: {e}")
            return False

    def send_notification(
        self,
        recipient: str,
        message_id: str,
        session_id: str,
        notification_type: str,
        message: str
    ) -> bool:
        """
        Send a formatted notification message

        Args:
            recipient: Phone number to send to
            message_id: Unique message ID
            session_id: Claude Code session ID
            notification_type: Type of notification
            message: The notification message

        Returns:
            True if successful, False otherwise
        """
        formatted_message = self._format_notification(
            message_id, session_id, notification_type, message
        )
        return self.send_message(recipient, formatted_message)

    def _format_notification(
        self,
        message_id: str,
        session_id: str,
        notification_type: str,
        message: str
    ) -> str:
        """
        Format a notification message for Signal

        Args:
            message_id: Unique message ID
            session_id: Claude Code session ID
            notification_type: Type of notification
            message: The notification message

        Returns:
            Formatted message string
        """
        # Use a simple format that's easy to parse
        lines = [
            "--- Claude Code Notification ---",
            f"ID: {message_id}",
            f"Session: {session_id[:8]}...",
            f"Type: {notification_type}",
            "",
            message,
            "",
            "Reply with your response or 'cancel' to ignore."
        ]
        return "\n".join(lines)

    def receive_messages(self, timeout: int = 5) -> List[SignalMessage]:
        """
        Receive new messages from Signal

        Args:
            timeout: Timeout for receive operation in seconds

        Returns:
            List of received messages
        """
        try:
            # Use --output=json to get structured output
            result = self._run_command(
                ["receive", "--output=json", "--ignore-attachments"],
                timeout=timeout
            )

            if not result.stdout.strip():
                return []

            # Parse JSON lines (signal-cli outputs one JSON object per line)
            messages = []
            for line in result.stdout.strip().split('\n'):
                if not line.strip():
                    continue

                try:
                    data = json.loads(line)
                    msg = SignalMessage(data)

                    # Only include messages with actual content
                    if msg.message:
                        messages.append(msg)
                except json.JSONDecodeError as e:
                    print(f"Failed to parse message JSON: {e}")
                    print(f"Line: {line}")
                    continue

            return messages

        except subprocess.TimeoutExpired:
            # Timeout is expected when there are no messages
            return []
        except subprocess.CalledProcessError as e:
            print(f"Failed to receive messages: {e}")
            return []

    def is_registered(self) -> bool:
        """
        Check if signal-cli is registered/linked

        Returns:
            True if registered, False otherwise
        """
        try:
            # Try to get account info
            result = self._run_command(["listIdentities"], timeout=5)
            return result.returncode == 0
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            return False

    def get_account_info(self) -> Optional[Dict[str, Any]]:
        """
        Get account information

        Returns:
            Account info dictionary or None
        """
        try:
            result = self._run_command(["getUserStatus"], timeout=10)
            # This returns information about the account
            # The exact format depends on signal-cli version
            return {"registered": True, "output": result.stdout}
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            return None


class MessageParser:
    """Parser for incoming Signal messages"""

    @staticmethod
    def extract_message_id(message_text: str) -> Optional[str]:
        """
        Extract message ID from a notification message

        Args:
            message_text: The message text to parse

        Returns:
            Message ID if found, None otherwise
        """
        lines = message_text.split('\n')
        for line in lines:
            if line.startswith("ID: "):
                return line[4:].strip()
        return None

    @staticmethod
    def is_notification(message_text: str) -> bool:
        """
        Check if a message is a Bifrost notification

        Args:
            message_text: The message text

        Returns:
            True if this is a Bifrost notification
        """
        return "--- Claude Code Notification ---" in message_text

    @staticmethod
    def parse_response(message_text: str, original_notification: str) -> Optional[str]:
        """
        Parse a user's response message

        Args:
            message_text: The response message
            original_notification: The original notification that was sent

        Returns:
            Cleaned response text or None
        """
        # If this is a reply to a notification, it might quote the original
        # For now, just clean up the response text

        # Remove common noise
        response = message_text.strip()

        # Skip if it's just echoing the notification
        if MessageParser.is_notification(response):
            return None

        # Handle empty responses
        if not response:
            return None

        return response

    @staticmethod
    def normalize_response(response: str) -> str:
        """
        Normalize common responses

        Args:
            response: Raw response text

        Returns:
            Normalized response
        """
        lower = response.lower().strip()

        # Map common variations
        yes_variants = ["y", "yes", "yeah", "yep", "sure", "ok", "okay", "approve"]
        no_variants = ["n", "no", "nope", "deny", "cancel", "nah"]

        if lower in yes_variants:
            return "yes"
        elif lower in no_variants:
            return "no"
        else:
            # Return original for free-form text
            return response
