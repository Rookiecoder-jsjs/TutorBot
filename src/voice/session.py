"""Voice session management for real-time follow-up questions"""

import asyncio
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable

import shortuuid


class SessionState(Enum):
    """Voice session state"""
    IDLE = "idle"
    CONNECTING = "connecting"
    ACTIVE = "active"
    SOLVING = "solving"
    ANSWERED = "answered"
    CLOSED = "closed"
    ERROR = "error"


@dataclass
class FollowUpQuestion:
    """A follow-up question in the session"""
    id: str
    text: str
    asr_text: str = ""
    answer_text: str = ""
    audio_data: bytes = b""
    timestamp: float = field(default_factory=time.time)


@dataclass
class VoiceSession:
    """Represents a voice session for a solving task

    Each solve task has a corresponding voice session that allows
    real-time voice follow-up questions after the solution is generated.
    """
    task_id: str
    subject: str = ""
    question: str = ""
    solution: str = ""
    state: SessionState = SessionState.IDLE

    # Session metadata
    session_id: str = field(default_factory=shortuuid.uuid)
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    expires_at: float = 0  # Set when session becomes inactive

    # Follow-up history
    follow_ups: list[FollowUpQuestion] = field(default_factory=list)

    # Callbacks
    on_asr_ready: Callable = field(default=None)
    on_answer_ready: Callable = field(default=None)
    on_audio_ready: Callable = field(default=None)
    on_error: Callable = field(default=None)
    on_state_change: Callable = field(default=None)

    # WebSocket client reference
    ws_client = None

    def update_state(self, new_state: SessionState) -> None:
        """Update session state with callback notification"""
        old_state = self.state
        self.state = new_state
        self.updated_at = time.time()

        if self.on_state_change and old_state != new_state:
            try:
                self.on_state_change(self, old_state, new_state)
            except Exception as e:
                print(f"[VoiceSession] State change callback error: {e}")

    def add_follow_up(self, text: str, asr_text: str = "") -> FollowUpQuestion:
        """Add a new follow-up question to the session"""
        follow_up = FollowUpQuestion(
            id=shortuuid.uuid()[:8],
            text=text,
            asr_text=asr_text,
        )
        self.follow_ups.append(follow_up)
        self.updated_at = time.time()
        return follow_up

    def update_follow_up_answer(
        self,
        follow_up_id: str,
        answer_text: str = "",
        audio_data: bytes = b"",
    ) -> None:
        """Update a follow-up question with its answer"""
        for fu in self.follow_ups:
            if fu.id == follow_up_id:
                if answer_text:
                    fu.answer_text = answer_text
                if audio_data:
                    fu.audio_data = audio_data
                self.updated_at = time.time()
                break

    def is_expired(self) -> bool:
        """Check if the session has expired"""
        if self.expires_at <= 0:
            return False
        return time.time() > self.expires_at

    def to_dict(self) -> dict:
        """Convert session to dictionary for JSON serialization"""
        return {
            "task_id": self.task_id,
            "session_id": self.session_id,
            "subject": self.subject,
            "question": self.question[:100] + "..." if len(self.question) > 100 else self.question,
            "state": self.state.value,
            "follow_ups": [
                {
                    "id": fu.id,
                    "text": fu.text,
                    "asr_text": fu.asr_text,
                    "answer_text": fu.answer_text,
                    "has_audio": bool(fu.audio_data),
                    "timestamp": fu.timestamp,
                }
                for fu in self.follow_ups
            ],
            "created_at": self.created_at,
            "expires_at": self.expires_at,
        }


class VoiceSessionManager:
    """Manages all active voice sessions

    Singleton pattern - use get_instance() to get the manager.
    """

    _instance = None
    _lock = asyncio.Lock()

    def __init__(self):
        self._sessions: dict[str, VoiceSession] = {}
        self._cleanup_task: asyncio.Task | None = None
        self._default_ttl = 300  # 5 minutes default TTL

    @classmethod
    async def get_instance(cls) -> "VoiceSessionManager":
        """Get the singleton instance of VoiceSessionManager"""
        if cls._instance is None:
            async with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
                    cls._instance._start_cleanup_task()
        return cls._instance

    def create_session(
        self,
        task_id: str,
        subject: str = "",
        question: str = "",
        solution: str = "",
    ) -> VoiceSession:
        """Create a new voice session for a task

        Args:
            task_id: The solve task ID
            subject: Subject category
            question: The original question text
            solution: The solution text

        Returns:
            The created VoiceSession
        """
        # Check if session already exists for this task
        existing = self._sessions.get(task_id)
        if existing and existing.state != SessionState.CLOSED:
            return existing

        session = VoiceSession(
            task_id=task_id,
            subject=subject,
            question=question,
            solution=solution,
            state=SessionState.IDLE,
        )

        self._sessions[task_id] = session
        return session

    def get_session(self, task_id: str) -> VoiceSession | None:
        """Get an existing session by task_id"""
        return self._sessions.get(task_id)

    def remove_session(self, task_id: str) -> bool:
        """Remove a session by task_id"""
        if task_id in self._sessions:
            del self._sessions[task_id]
            return True
        return False

    def close_session(self, task_id: str) -> None:
        """Close a session gracefully"""
        session = self._sessions.get(task_id)
        if session:
            session.update_state(SessionState.CLOSED)

    def _start_cleanup_task(self) -> None:
        """Start the background cleanup task"""
        if self._cleanup_task is None:
            self._cleanup_task = asyncio.create_task(self._cleanup_loop())

    async def _cleanup_loop(self) -> None:
        """Periodically cleanup expired sessions"""
        while True:
            try:
                await asyncio.sleep(30)  # Check every 30 seconds
                self._cleanup_expired()
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"[VoiceSessionManager] Cleanup error: {e}")

    def _cleanup_expired(self) -> None:
        """Remove expired sessions"""
        current_time = time.time()
        expired = [
            task_id
            for task_id, session in self._sessions.items()
            if session.expires_at > 0 and current_time > session.expires_at
        ]

        for task_id in expired:
            print(f"[VoiceSessionManager] Removing expired session: {task_id}")
            self.remove_session(task_id)

        # Also cleanup closed sessions after a grace period
        closed = [
            task_id
            for task_id, session in self._sessions.items()
            if session.state == SessionState.CLOSED
            and (current_time - session.updated_at) > 60  # 1 minute grace
        ]

        for task_id in closed:
            self.remove_session(task_id)

    def get_all_sessions(self) -> list[VoiceSession]:
        """Get all active sessions"""
        return list(self._sessions.values())

    def get_stats(self) -> dict:
        """Get session statistics"""
        states = {}
        for session in self._sessions.values():
            state_name = session.state.value
            states[state_name] = states.get(state_name, 0) + 1

        return {
            "total": len(self._sessions),
            "by_state": states,
        }
