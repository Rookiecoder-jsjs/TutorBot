"""DashScope qwen3-omni WebSocket client using agentscope library"""

import asyncio
import base64
import json
import traceback
from typing import Callable

import shortuuid

from agentscope.realtime import (
    DashScopeRealtimeModel,
    ClientEvents,
    ServerEvents,
    ServerEventType,
    ClientEventType,
)
from agentscope.agent import RealtimeAgent

from src.voice.session import SessionState, VoiceSession


class VoiceFollowUpHandler:
    """Handler for voice follow-up questions using agentscope RealtimeAgent

    This handler uses the qwen3-omni model via agentscope library
    for real-time ASR + voice responses.
    """

    def __init__(
        self,
        api_key: str,
        session: VoiceSession,
        voice: str = "Cherry",
    ):
        """Initialize the follow-up handler

        Args:
            api_key: DashScope API key
            session: The voice session this handler is for
            voice: Voice to use for responses (Cherry, Serena, Ethan, Chelsie)
        """
        self.api_key = api_key
        self.session = session
        self.voice = voice

        # Callbacks for WebSocket forwarding
        self.on_asr_done: Callable[[str], None] = None
        self.on_asr_delta: Callable[[str], None] = None
        self.on_audio_delta: Callable[[bytes], None] = None
        self.on_audio_done: Callable[[], None] = None
        self.on_text_delta: Callable[[str], None] = None
        self.on_text_done: Callable[[str], None] = None
        self.on_session_created: Callable[[str], None] = None
        self.on_error: Callable[[str], None] = None
        self.on_disconnected: Callable[[], None] = None

        # Internal agentscope components
        self._model = None
        self._agent = None
        self._frontend_queue = None
        self._receive_task = None
        self._session_id = ""

    def _build_instructions(self) -> str:
        """Build the system instructions for the agent"""
        instructions = """你是一个智能教学助手的语音助手。用户正在进行一道题目的学习。

当前题目信息：
{}

解题答案：
{}

请用简洁的语音回答用户的追问。如果用户追问的是解题步骤中的某一步，解释该步骤的原理。
回答应该清晰、有条理，适合语音朗读。
""".format(
            self.session.question,
            self.session.solution,
        )

        return instructions

    async def start(self) -> bool:
        """Start the follow-up handler

        Returns:
            True if started successfully
        """
        try:
            # Create the DashScope realtime model
            self._model = DashScopeRealtimeModel(
                model_name="qwen3-omni-flash-realtime",
                api_key=self.api_key,
                voice=self.voice,
                enable_input_audio_transcription=True,
            )

            # Create the frontend queue for message forwarding
            self._frontend_queue = asyncio.Queue()

            # Create the RealtimeAgent
            self._agent = RealtimeAgent(
                name="voice_followup",
                sys_prompt=self._build_instructions(),
                model=self._model,
                toolkit=None,
            )

            # Start the agent - this creates the session
            await self._agent.start(self._frontend_queue)

            # Start the message forwarding task
            self._receive_task = asyncio.create_task(self._forward_messages())

            self.session.update_state(SessionState.ACTIVE)

            # Notify session created
            if self.on_session_created:
                asyncio.ensure_future(self.on_session_created(self._session_id))

            return True

        except Exception as e:
            print(f"[VoiceFollowUpHandler] Start error: {e}")
            traceback.print_exc()
            if self.on_error:
                asyncio.ensure_future(self.on_error(str(e)))
            return False

    async def stop(self) -> None:
        """Stop the follow-up handler"""
        self.session.update_state(SessionState.CLOSED)

        if self._receive_task:
            self._receive_task.cancel()
            try:
                await self._receive_task
            except asyncio.CancelledError:
                pass

        if self._agent:
            try:
                await self._agent.stop()
            except Exception:
                pass

        if self.on_disconnected:
            self.on_disconnected()

    async def send_follow_up(self, audio_data: bytes, asr_text: str = "") -> None:
        """Send a voice follow-up question

        Args:
            audio_data: Raw PCM audio data (16kHz)
            asr_text: Optional ASR text if already transcribed
        """
        if not self._agent:
            return

        # Create new follow-up record
        follow_up = self.session.add_follow_up(
            text=asr_text,
            asr_text=asr_text,
        )

        self.session.update_state(SessionState.SOLVING)

        # Convert audio to base64
        audio_b64 = base64.b64encode(audio_data).decode("ascii")

        # Create and send audio append event
        from agentscope.realtime._events._utils import AudioFormat

        event = ClientEvents.ClientAudioAppendEvent(
            session_id=self._session_id,
            audio=audio_b64,
            format=AudioFormat(type="audio/pcm", rate=16000),
        )

        await self._agent.handle_input(event)

        # Send commit event to trigger processing
        commit_event = ClientEvents.ClientAudioCommitEvent(
            session_id=self._session_id,
        )
        await self._agent.handle_input(commit_event)

    async def _forward_messages(self) -> None:
        """Forward messages from agent to WebSocket callbacks"""
        try:
            while True:
                msg = await self._frontend_queue.get()

                # Check event type
                event_type = getattr(msg, 'type', None)
                if event_type is None:
                    continue

                # Handle different event types
                if event_type == ServerEventType.SERVER_SESSION_CREATED:
                    self._session_id = getattr(msg, 'session_id', '')
                    if self.on_session_created:
                        asyncio.ensure_future(self.on_session_created(self._session_id))

                elif event_type == ServerEventType.AGENT_RESPONSE_AUDIO_TRANSCRIPT_DELTA:
                    delta = getattr(msg, 'delta', '')
                    if delta and self.on_asr_delta:
                        asyncio.ensure_future(self.on_asr_delta(delta))

                elif event_type == ServerEventType.AGENT_RESPONSE_AUDIO_TRANSCRIPT_DONE:
                    transcript = getattr(msg, 'transcript', '')
                    if transcript and self.on_asr_done:
                        asyncio.ensure_future(self.on_asr_done(transcript))

                elif event_type == ServerEventType.AGENT_RESPONSE_AUDIO_DELTA:
                    delta = getattr(msg, 'delta', '')
                    if delta:
                        try:
                            audio_bytes = base64.b64decode(delta)
                            if self.on_audio_delta:
                                asyncio.ensure_future(self.on_audio_delta(audio_bytes))
                        except Exception as e:
                            print(f"[VoiceFollowUpHandler] Audio decode error: {e}")

                elif event_type == ServerEventType.AGENT_RESPONSE_AUDIO_DONE:
                    if self.on_audio_done:
                        asyncio.ensure_future(self.on_audio_done())

                elif event_type == ServerEventType.AGENT_RESPONSE_CREATED:
                    # Response created, reset text buffer
                    pass

                elif event_type == ServerEventType.AGENT_RESPONSE_DONE:
                    # Response completed
                    pass

                elif event_type == ServerEventType.AGENT_ERROR:
                    error_msg = getattr(msg, 'message', 'Unknown error')
                    if self.on_error:
                        asyncio.ensure_future(self.on_error(error_msg))
                    self.session.update_state(SessionState.ERROR)

        except asyncio.CancelledError:
            pass
        except Exception as e:
            print(f"[VoiceFollowUpHandler] Forward error: {e}")
            traceback.print_exc()

    def set_session_id(self, session_id: str) -> None:
        """Set the session ID for subsequent requests"""
        self._session_id = session_id
