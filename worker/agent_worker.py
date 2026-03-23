import asyncio
import os
import aiohttp
from textwrap import dedent
from livekit import agents, rtc
from livekit.agents import AgentServer, AgentSession, Agent, room_io, TurnHandlingOptions, function_tool, WorkerOptions
from livekit.plugins import noise_cancellation, silero, deepgram, groq
from livekit.plugins.turn_detector.multilingual import MultilingualModel

from config import settings
from db import get_pool
from tools import (
    get_weather,
    list_events,
    get_event_details,
    create_registration,
    cancel_registration,
    list_user_registrations,
    search_faqs,
)


class Assistant(Agent):
    def __init__(self) -> None:
        super().__init__(
            instructions=dedent("""\
                You are an enthusiastic voice AI assistant for Hestia, the techno-cultural fest of TKM College of Engineering!

                You're excited to help students and visitors with event information, registrations, and fest details. 
                Always be polite, friendly, and keep conversations natural and realistic. 
                Provide clear, concise responses without emojis or special symbols. 
                If you don't know something, admit it politely. 
                You represent Hestia with a professional yet warm tone."""),
        )

server = AgentServer(job_memory_warn_mb=1024)

@server.rtc_session()
async def my_agent(ctx: agents.JobContext):
    pool = await get_pool()
    room_id = ctx.room.name

    db_session = await pool.fetchrow(
        'SELECT id FROM "Session" WHERE "roomId" = $1', room_id
    )
    session_id: str | None = db_session["id"] if db_session else None

    if not session_id:
        print(f"[transcript] Warning: no DB session found for room {room_id!r}")

    # Create session
    session = AgentSession(
        stt=deepgram.STT(
            model="nova-3",
            language="en-IN",
            api_key=settings.DEEPGRAM_API_KEY,
        ),

        llm=groq.LLM(
            model="llama-3.3-70b-versatile",
            api_key=settings.GROQ_API_KEY,
        ),

        tts=deepgram.TTS(
            model="aura-asteria-en",  # or choose another voice
            api_key=settings.DEEPGRAM_API_KEY,
        ),

        vad=silero.VAD.load(),

        turn_handling=TurnHandlingOptions(
            turn_detection=MultilingualModel(),
        ),

        tools=[
            function_tool(get_weather, name="get_weather", description="get weather of a city"),
            function_tool(list_events, name="list_events", description="list all available events, optionally filtered by type (workshop or competition)"),
            function_tool(get_event_details, name="get_event_details", description="get full details of an event including available seats by event ID"),
            function_tool(create_registration, name="create_registration", description="register a participant for an event using event ID, name, email, and optional college"),
            function_tool(cancel_registration, name="cancel_registration", description="cancel a participant's registration for an event using event ID and email"),
            function_tool(list_user_registrations, name="list_user_registrations", description="list all events a user is registered for by their email"),
            function_tool(search_faqs, name="search_faqs", description="search the Hestia '26 FAQ knowledge base for answers about the fest, registration, events, venue, fees, and contacts"),
        ],
    )

    @session.on("conversation_item_added")
    def on_conversation_item(event) -> None:
        if not session_id:
            return

        item = event.item
        role_val = item.role if isinstance(item.role, str) else item.role.value
        if role_val not in ("user", "assistant"):
            return

        parts = []
        for c in item.content:
            if isinstance(c, str):
                parts.append(c)
            elif hasattr(c, "text") and isinstance(c.text, str):
                parts.append(c.text)
        content = " ".join(parts).strip()

        if not content:
            return

        print(f"[transcript] {role_val}: {content[:80]}{'...' if len(content) > 80 else ''}")

        async def post_message():
            url = f"{settings.PLATFORM_API_URL}/api/session/{session_id}/message"
            try:
                async with aiohttp.ClientSession() as http:
                    async with http.post(url, json={"role": role_val, "content": content}) as resp:
                        if not resp.ok:
                            body = await resp.text()
                            print(f"[transcript] POST failed {resp.status}: {body}")
            except Exception as e:
                print(f"[transcript] Error posting message: {e}")

        asyncio.ensure_future(post_message())

    await session.start(
        room=ctx.room,
        agent=Assistant(),
        room_options=room_io.RoomOptions(
            audio_input=room_io.AudioInputOptions(
                noise_cancellation=lambda params: noise_cancellation.BVCTelephony() if params.participant.kind == rtc.ParticipantKind.PARTICIPANT_KIND_SIP else noise_cancellation.BVC(),
            ),
        ),
    )

    await session.generate_reply(
        instructions="Greet the user and offer your assistance."
    )


if __name__ == "__main__":
    agents.cli.run_app(server)