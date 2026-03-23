import random
import uuid
from db import get_pool


async def get_weather(city: str) -> str:
    return random.choice(["Sunny", "Rainy", "Windy", "Cloudy", "Stormy", "Snowy"])


async def list_events(event_type: str = "") -> str:
    """List all available events, optionally filtered by type (e.g. 'workshop' or 'competition')."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        if event_type:
            rows = await conn.fetch(
                """
                SELECT e.id, e.title, e.description, e.type, e."maxParticipants",
                       COUNT(p.id) AS registered
                FROM "Event" e
                LEFT JOIN "Participant" p ON p."eventId" = e.id
                WHERE e.type = $1
                GROUP BY e.id
                ORDER BY e."createdAt" DESC
                """,
                event_type,
            )
        else:
            rows = await conn.fetch(
                """
                SELECT e.id, e.title, e.description, e.type, e."maxParticipants",
                       COUNT(p.id) AS registered
                FROM "Event" e
                LEFT JOIN "Participant" p ON p."eventId" = e.id
                GROUP BY e.id
                ORDER BY e."createdAt" DESC
                """,
            )

    if not rows:
        return "No events found."

    lines = []
    for r in rows:
        available = r["maxParticipants"] - r["registered"]
        lines.append(
            f"- [{r['type']}] {r['title']} (ID: {r['id']}) — "
            f"{available} seat(s) available out of {r['maxParticipants']}. "
            f"{r['description']}"
        )
    return "\n".join(lines)


async def get_event_details(event_id: str) -> str:
    """Fetch full details for a specific event including available seats."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT e.id, e.title, e.description, e.type, e."maxParticipants",
                   e."createdAt", COUNT(p.id) AS registered
            FROM "Event" e
            LEFT JOIN "Participant" p ON p."eventId" = e.id
            WHERE e.id = $1
            GROUP BY e.id
            """,
            event_id,
        )

    if not row:
        return f"No event found with ID '{event_id}'."

    available = row["maxParticipants"] - row["registered"]
    return (
        f"Title: {row['title']}\n"
        f"Type: {row['type']}\n"
        f"Description: {row['description']}\n"
        f"Max Participants: {row['maxParticipants']}\n"
        f"Registered: {row['registered']}\n"
        f"Available Seats: {available}\n"
        f"Created At: {row['createdAt']}"
    )


async def create_registration(event_id: str, name: str, email: str, college: str = "") -> str:
    """Register a participant for an event. Returns confirmation or an error message."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        event = await conn.fetchrow(
            """
            SELECT e.id, e.title, e."maxParticipants", COUNT(p.id) AS registered
            FROM "Event" e
            LEFT JOIN "Participant" p ON p."eventId" = e.id
            WHERE e.id = $1
            GROUP BY e.id
            """,
            event_id,
        )
        if not event:
            return f"No event found with ID '{event_id}'."

        if event["registered"] >= event["maxParticipants"]:
            return f"Sorry, '{event['title']}' is fully booked with no available seats."

        existing = await conn.fetchrow(
            'SELECT id FROM "Participant" WHERE "eventId" = $1 AND email = $2',
            event_id,
            email,
        )
        if existing:
            return f"'{email}' is already registered for '{event['title']}'."

        participant_id = str(uuid.uuid4())
        await conn.execute(
            """
            INSERT INTO "Participant" (id, "eventId", name, email, college, "createdAt")
            VALUES ($1, $2, $3, $4, $5, NOW())
            """,
            participant_id,
            event_id,
            name,
            email,
            college,
        )

    return (
        f"Successfully registered {name} ({email}) for '{event['title']}'. "
        f"Registration ID: {participant_id}"
    )


async def cancel_registration(event_id: str, email: str) -> str:
    """Cancel a participant's registration for an event by their email."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            'SELECT p.id, p.name, e.title FROM "Participant" p '
            'JOIN "Event" e ON e.id = p."eventId" '
            'WHERE p."eventId" = $1 AND p.email = $2',
            event_id,
            email,
        )
        if not row:
            return f"No registration found for '{email}' in event '{event_id}'."

        await conn.execute(
            'DELETE FROM "Participant" WHERE id = $1',
            row["id"],
        )

    return f"Registration for {row['name']} ({email}) in '{row['title']}' has been cancelled."


async def list_user_registrations(email: str) -> str:
    """List all events a user (identified by email) is registered for."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT e.id, e.title, e.type, e.description, e."maxParticipants",
                   p.name, p.college, p."createdAt" AS registered_at
            FROM "Participant" p
            JOIN "Event" e ON e.id = p."eventId"
            WHERE p.email = $1
            ORDER BY p."createdAt" DESC
            """,
            email,
        )

    if not rows:
        return f"No registrations found for '{email}'."

    lines = [f"Registrations for {email}:"]
    for r in rows:
        lines.append(
            f"- [{r['type']}] {r['title']} (Event ID: {r['id']}) — "
            f"Registered on {r['registered_at'].strftime('%Y-%m-%d')}"
        )
    return "\n".join(lines)