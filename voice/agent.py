import os

os.environ["HF_HUB_OFFLINE"] = "1"

from dotenv import load_dotenv

load_dotenv()

import asyncio
import json
import logging
import re
import time

from livekit import agents
from livekit.agents import Agent, AgentSession, JobContext, JobProcess, WorkerOptions
from livekit.plugins import deepgram, groq, noise_cancellation, silero

from backend.config.settings import LIVEKIT_AGENT_NAME
from backend.ingestion.embeddings import embed
from voice.retrieval import get_voice_context

logger = logging.getLogger(__name__)

# Normalize project-specific .env names to SDK and LiveKit standard names.
ENV_ALIASES = {
    "GROQ_API_KEY": ("groq_api_key",),
    "DEEPGRAM_API_KEY": ("DEEPGRAM", "DEEPGRAM_API_KEY_HERE", "deepgram_api_key_here"),
    "LIVEKIT_API_KEY": ("livekit_api_key",),
    "LIVEKIT_API_SECRET": ("livekit_api_secret",),
    "LIVEKIT_URL": ("livekit_url", "livekit_url_here"),
}

for standard_name, aliases in ENV_ALIASES.items():
    if os.getenv(standard_name):
        continue
    for alias in aliases:
        value = os.getenv(alias)
        if value:
            os.environ[standard_name] = value
            break

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY")
VOICE_GROQ_MODEL = os.getenv("VOICE_GROQ_MODEL", "openai/gpt-oss-20b")
VOICE_STT_LANGUAGE = os.getenv("VOICE_STT_LANGUAGE", "en-US")

SMALL_TALK = {
    "hi",
    "hello",
    "hey",
    "thanks",
    "thank you",
    "okay",
    "ok",
    "bye",
    "goodbye",
    "how are you",
    "how are you doing",
    "hi how are you",
    "hello how are you",
    "hey how are you",
    "hi how are you doing",
    "hello how are you doing",
    "hey how are you doing",
    "nice to meet you",
    "okay so nice to meet you",
    "yeah nice to meet you",
    "no thank you",
    "no thanks",
}

INSTRUCTIONS = (
    "You are a friendly voice assistant for a website. "
    "Answer only from the provided website context, in 1-2 short spoken sentences. "
    "No lists, markdown, links, or citations. "
    "For greetings and thanks, reply politely in one short sentence. "
    "If the answer isn't in the context, say you don't know."
)

GREETING_INSTRUCTIONS = "Greet the user in one short sentence and ask how you can help."


def _is_small_talk(text: str) -> bool:
    normalized = re.sub(r"[^\w\s]", "", text.lower())
    return " ".join(normalized.split()) in SMALL_TALK


def _read_site_id(metadata_json: str | None) -> int:
    """Parse participant metadata and return a valid positive integer site_id."""
    try:
        metadata = json.loads(metadata_json or "{}")
    except json.JSONDecodeError as error:
        raise ValueError("Participant metadata must contain a valid site_id") from error

    if not isinstance(metadata, dict):
        raise ValueError("Participant metadata must contain a valid site_id")

    site_id = metadata.get("site_id")
    if type(site_id) is not int or site_id < 1:
        raise ValueError("Participant metadata must contain a positive integer site_id")
    return site_id


class RagAgent(Agent):
    def __init__(self, site_id: int):
        super().__init__(instructions=INSTRUCTIONS)
        self.site_id = site_id

    async def on_user_turn_completed(self, turn_ctx, new_message):
        raw = (new_message.text_content or "").strip()
        if not raw:
            return

        
        if _is_small_talk(raw):
            return

        t0 = time.perf_counter()
        try:
            context = await asyncio.to_thread(get_voice_context, self.site_id, raw)
        except Exception:
            logger.exception("Voice retrieval failed")
            context = ""
        logger.info(
            "Voice retrieval for site %s took %.2fs",
            self.site_id,
            time.perf_counter() - t0,
        )

        if context:
            grounding = f"Relevant website context:\n{context}"
        else:
            logger.warning(
                "No website context found for voice question on site %s",
                self.site_id,
            )
            grounding = (
                "No relevant website context was found for this question. "
                "Do not answer from general knowledge; say you don't know based "
                "on this website."
            )
        turn_ctx.add_message(role="system", content=grounding)


def prewarm(proc: JobProcess):
    proc.userdata["vad"] = silero.VAD.load(
        min_speech_duration=0.1,
    )
    embed(["warm up"])


def _attach_debug_logging(session: AgentSession) -> None:
    def log_transcription(event):
        logger.info("STT [final=%s]: %r", event.is_final, event.transcript)

    session.on("user_input_transcribed", log_transcription)
    session.on(
        "user_state_changed",
        lambda e: logger.info("user: %s -> %s", e.old_state, e.new_state),
    )
    session.on(
        "agent_state_changed",
        lambda e: logger.info("agent: %s -> %s", e.old_state, e.new_state),
    )
    session.on("error", lambda e: logger.error("session error: %s", e.error))


async def entrypoint(ctx: JobContext):
    await ctx.connect()
    participant = await ctx.wait_for_participant()
    site_id = _read_site_id(participant.metadata)

    session = AgentSession(
        stt=deepgram.STT(
            model="nova-3",
            language=VOICE_STT_LANGUAGE,
            api_key=DEEPGRAM_API_KEY,
        ),
        llm=groq.LLM(
            model=VOICE_GROQ_MODEL,
            api_key=GROQ_API_KEY,
            reasoning_effort="low",
        ),
        tts=deepgram.TTS(model="aura-2-thalia-en", api_key=DEEPGRAM_API_KEY),
        vad=ctx.proc.userdata["vad"],
        turn_handling={
            "preemptive_generation": {"enabled": False},
        },
    )
    _attach_debug_logging(session)

    await session.start(
        room=ctx.room,
        agent=RagAgent(site_id),
        room_options=agents.room_io.RoomOptions(
            audio_input=agents.room_io.AudioInputOptions(
                noise_cancellation=lambda params: noise_cancellation.BVC(),
            ),
            text_output=agents.room_io.TextOutputOptions(),
        ),
    )
    await session.generate_reply(instructions=GREETING_INSTRUCTIONS)


if __name__ == "__main__":
    agents.cli.run_app(
        WorkerOptions(
            agent_name=LIVEKIT_AGENT_NAME,
            entrypoint_fnc=entrypoint,
            prewarm_fnc=prewarm,
            initialize_process_timeout=60,
            num_idle_processes=1,
        )
    )