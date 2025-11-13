"""
State management for tracking pending requests and responses
"""

import json
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
import fcntl


@dataclass
class PendingRequest:
    """Represents a pending notification request"""
    message_id: str
    session_id: str
    notification_type: str
    message: str
    timestamp: float
    timeout: int = 300  # 5 minutes default
    terminal_window: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

    def is_expired(self) -> bool:
        """Check if request has expired"""
        return time.time() - self.timestamp > self.timeout

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'PendingRequest':
        """Create from dictionary"""
        return cls(**data)


class StateManager:
    """Manages pending requests and their responses"""

    def __init__(self, state_file: Path):
        """
        Initialize state manager

        Args:
            state_file: Path to the JSON state file
        """
        self.state_file = Path(state_file)
        self.state_file.parent.mkdir(parents=True, exist_ok=True)

        # Initialize state file if it doesn't exist
        if not self.state_file.exists():
            self._write_state({"pending_requests": {}, "history": []})

    def _read_state(self) -> Dict[str, Any]:
        """Read state from file with file locking"""
        if not self.state_file.exists():
            return {"pending_requests": {}, "history": []}

        try:
            with open(self.state_file, 'r') as f:
                # Acquire shared lock for reading
                fcntl.flock(f.fileno(), fcntl.LOCK_SH)
                try:
                    state = json.load(f)
                finally:
                    fcntl.flock(f.fileno(), fcntl.LOCK_UN)
                return state
        except (json.JSONDecodeError, IOError) as e:
            print(f"Error reading state file: {e}")
            return {"pending_requests": {}, "history": []}

    def _write_state(self, state: Dict[str, Any]) -> None:
        """Write state to file with file locking"""
        try:
            with open(self.state_file, 'w') as f:
                # Acquire exclusive lock for writing
                fcntl.flock(f.fileno(), fcntl.LOCK_EX)
                try:
                    json.dump(state, f, indent=2)
                finally:
                    fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        except IOError as e:
            print(f"Error writing state file: {e}")

    def generate_message_id(self) -> str:
        """Generate a unique message ID"""
        return str(uuid.uuid4())[:8]

    def add_pending_request(
        self,
        session_id: str,
        notification_type: str,
        message: str,
        timeout: int = 300,
        terminal_window: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Add a new pending request

        Args:
            session_id: Claude Code session ID
            notification_type: Type of notification
            message: The notification message
            timeout: Timeout in seconds
            terminal_window: Optional terminal window identifier
            metadata: Optional additional metadata

        Returns:
            Generated message ID
        """
        message_id = self.generate_message_id()
        request = PendingRequest(
            message_id=message_id,
            session_id=session_id,
            notification_type=notification_type,
            message=message,
            timestamp=time.time(),
            timeout=timeout,
            terminal_window=terminal_window,
            metadata=metadata or {}
        )

        state = self._read_state()
        state["pending_requests"][message_id] = request.to_dict()
        self._write_state(state)

        return message_id

    def get_pending_request(self, message_id: str) -> Optional[PendingRequest]:
        """
        Get a pending request by message ID

        Args:
            message_id: The message ID to lookup

        Returns:
            PendingRequest if found, None otherwise
        """
        state = self._read_state()
        request_data = state["pending_requests"].get(message_id)

        if request_data:
            return PendingRequest.from_dict(request_data)
        return None

    def remove_pending_request(self, message_id: str) -> Optional[PendingRequest]:
        """
        Remove a pending request and return it

        Args:
            message_id: The message ID to remove

        Returns:
            Removed PendingRequest if found, None otherwise
        """
        state = self._read_state()
        request_data = state["pending_requests"].pop(message_id, None)

        if request_data:
            self._write_state(state)
            return PendingRequest.from_dict(request_data)
        return None

    def get_all_pending_requests(self) -> List[PendingRequest]:
        """
        Get all pending requests

        Returns:
            List of all pending requests
        """
        state = self._read_state()
        return [
            PendingRequest.from_dict(data)
            for data in state["pending_requests"].values()
        ]

    def clean_expired_requests(self) -> int:
        """
        Remove expired requests

        Returns:
            Number of expired requests removed
        """
        state = self._read_state()
        pending = state["pending_requests"]

        expired_ids = []
        for message_id, request_data in pending.items():
            request = PendingRequest.from_dict(request_data)
            if request.is_expired():
                expired_ids.append(message_id)

        for message_id in expired_ids:
            # Move to history before removing
            request_data = pending.pop(message_id)
            request_data["status"] = "expired"
            request_data["completed_at"] = time.time()
            state["history"].append(request_data)

        if expired_ids:
            self._write_state(state)

        return len(expired_ids)

    def add_to_history(
        self,
        request: PendingRequest,
        response: str,
        status: str = "completed"
    ) -> None:
        """
        Add a completed request to history

        Args:
            request: The completed request
            response: The response that was received
            status: Status (completed, expired, error)
        """
        state = self._read_state()

        history_entry = request.to_dict()
        history_entry["response"] = response
        history_entry["status"] = status
        history_entry["completed_at"] = time.time()

        state["history"].append(history_entry)

        # Keep only last 100 history entries
        if len(state["history"]) > 100:
            state["history"] = state["history"][-100:]

        self._write_state(state)

    def get_history(self, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Get recent history

        Args:
            limit: Maximum number of entries to return

        Returns:
            List of history entries (most recent first)
        """
        state = self._read_state()
        history = state.get("history", [])
        return list(reversed(history[-limit:]))

    def clear_history(self) -> None:
        """Clear all history"""
        state = self._read_state()
        state["history"] = []
        self._write_state(state)

    def get_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the state

        Returns:
            Dictionary with statistics
        """
        state = self._read_state()
        pending = state["pending_requests"]
        history = state["history"]

        # Count by status in history
        status_counts = {}
        for entry in history:
            status = entry.get("status", "unknown")
            status_counts[status] = status_counts.get(status, 0) + 1

        return {
            "pending_count": len(pending),
            "history_count": len(history),
            "status_counts": status_counts,
            "oldest_pending": min(
                (req["timestamp"] for req in pending.values()),
                default=None
            )
        }
