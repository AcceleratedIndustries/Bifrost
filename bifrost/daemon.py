"""
Main daemon loop for bifrost-listen
"""

import os
import sys
import time
import signal
import logging
from pathlib import Path
from typing import Optional

from bifrost.config import BifrostConfig
from bifrost.signal_client import SignalClient, MessageParser
from bifrost.state import StateManager
from bifrost.terminal import inject_response_to_terminal


class BifrostDaemon:
    """Main daemon for listening to Signal and injecting responses"""

    def __init__(self, config: BifrostConfig):
        """
        Initialize daemon

        Args:
            config: Bifrost configuration
        """
        self.config = config
        self.running = False
        self.logger = self._setup_logging()

        # Initialize components
        self.signal_client = SignalClient(
            signal_cli_path=config.get("signal", "cli_path"),
            phone_number=config.get("signal", "phone_number")
        )

        self.state_manager = StateManager(
            state_file=Path(config.get("state", "db_path"))
        )

        # Get configuration
        self.recipient = config.get("signal", "recipient")
        self.poll_interval = config.get("daemon", "poll_interval", default=2)
        self.pid_file = Path(config.get("daemon", "pid_file"))

    def _setup_logging(self) -> logging.Logger:
        """Setup logging configuration"""
        log_file = Path(self.config.get("daemon", "log_file"))
        log_file.parent.mkdir(parents=True, exist_ok=True)

        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file),
                logging.StreamHandler(sys.stdout)
            ]
        )

        return logging.getLogger("bifrost-daemon")

    def _write_pid_file(self) -> None:
        """Write PID file"""
        self.pid_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.pid_file, 'w') as f:
            f.write(str(os.getpid()))

    def _remove_pid_file(self) -> None:
        """Remove PID file"""
        try:
            self.pid_file.unlink()
        except FileNotFoundError:
            pass

    def _signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        self.logger.info(f"Received signal {signum}, shutting down...")
        self.stop()

    def start(self) -> None:
        """Start the daemon"""
        self.logger.info("Starting Bifrost daemon")

        # Write PID file
        self._write_pid_file()

        # Setup signal handlers
        signal.signal(signal.SIGTERM, self._signal_handler)
        signal.signal(signal.SIGINT, self._signal_handler)

        self.running = True
        self._run_loop()

    def stop(self) -> None:
        """Stop the daemon"""
        self.logger.info("Stopping Bifrost daemon")
        self.running = False
        self._remove_pid_file()

    def _run_loop(self) -> None:
        """Main daemon loop"""
        self.logger.info(f"Entering main loop (poll interval: {self.poll_interval}s)")

        while self.running:
            try:
                # Clean up expired requests
                expired_count = self.state_manager.clean_expired_requests()
                if expired_count > 0:
                    self.logger.info(f"Cleaned up {expired_count} expired requests")

                # Receive new messages from Signal
                messages = self.signal_client.receive_messages()

                if messages:
                    self.logger.info(f"Received {len(messages)} message(s)")

                # Process each message
                for msg in messages:
                    # Skip messages from ourselves (sync messages)
                    if msg.is_sync:
                        continue

                    # Only process messages from our configured recipient
                    if msg.source != self.recipient:
                        self.logger.warning(
                            f"Ignoring message from unknown sender: {msg.source}"
                        )
                        continue

                    self._process_message(msg)

                # Sleep before next poll
                time.sleep(self.poll_interval)

            except KeyboardInterrupt:
                self.logger.info("Received keyboard interrupt")
                self.stop()
                break
            except Exception as e:
                self.logger.error(f"Error in main loop: {e}", exc_info=True)
                # Continue running despite errors
                time.sleep(self.poll_interval)

        self.logger.info("Daemon stopped")

    def _process_message(self, msg) -> None:
        """
        Process a received Signal message

        Args:
            msg: SignalMessage to process
        """
        self.logger.info(f"Processing message from {msg.source}: {msg.message[:50]}...")

        # Check if this is a response to a pending request
        # We need to match the response to a pending request
        # For now, we'll use a simple heuristic: use the most recent pending request

        pending_requests = self.state_manager.get_all_pending_requests()

        if not pending_requests:
            self.logger.info("No pending requests, ignoring message")
            return

        # Sort by timestamp (most recent first)
        pending_requests.sort(key=lambda r: r.timestamp, reverse=True)

        # Use the most recent pending request
        # In a more sophisticated version, we could try to match the message
        # to a specific request based on context or message ID extraction
        request = pending_requests[0]

        self.logger.info(f"Matched to request {request.message_id}")

        # Parse the response
        response = MessageParser.parse_response(msg.message, request.message)

        if not response:
            self.logger.warning("Could not parse response, ignoring")
            return

        # Normalize the response
        normalized_response = MessageParser.normalize_response(response)
        self.logger.info(f"Normalized response: {normalized_response}")

        # Inject the response into the terminal
        success = inject_response_to_terminal(
            normalized_response,
            terminal_name=request.terminal_window,
            press_enter=True
        )

        if success:
            self.logger.info("Successfully injected response into terminal")

            # Remove from pending and add to history
            self.state_manager.remove_pending_request(request.message_id)
            self.state_manager.add_to_history(
                request,
                normalized_response,
                status="completed"
            )
        else:
            self.logger.error("Failed to inject response into terminal")
            # Keep the request pending, might retry later
            # Or mark as failed
            self.state_manager.remove_pending_request(request.message_id)
            self.state_manager.add_to_history(
                request,
                normalized_response,
                status="injection_failed"
            )

    def get_status(self) -> dict:
        """
        Get daemon status

        Returns:
            Status dictionary
        """
        is_running = self.pid_file.exists()

        if is_running:
            try:
                with open(self.pid_file, 'r') as f:
                    pid = int(f.read().strip())

                # Check if process is actually running
                try:
                    os.kill(pid, 0)  # Signal 0 just checks if process exists
                except OSError:
                    is_running = False
                    pid = None
            except (ValueError, FileNotFoundError):
                is_running = False
                pid = None
        else:
            pid = None

        stats = self.state_manager.get_stats()

        return {
            "running": is_running,
            "pid": pid,
            "pending_requests": stats["pending_count"],
            "history_count": stats["history_count"],
            "config_path": str(self.config.config_path),
            "state_path": str(self.state_manager.state_file)
        }


def run_daemon(config_path: Optional[Path] = None) -> None:
    """
    Run the daemon

    Args:
        config_path: Optional custom config path
    """
    config = BifrostConfig(config_path)

    # Validate configuration
    is_valid, errors = config.validate()
    if not is_valid:
        print("Configuration validation failed:")
        for error in errors:
            print(f"  - {error}")
        print("\nPlease run 'bifrost config' to set up your configuration.")
        sys.exit(1)

    # Ensure directories exist
    config.ensure_directories()

    # Create and start daemon
    daemon = BifrostDaemon(config)

    try:
        daemon.start()
    except Exception as e:
        print(f"Fatal error: {e}")
        daemon.stop()
        sys.exit(1)
