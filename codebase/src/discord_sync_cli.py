from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

from .core.env import load_dotenv_if_available
from .core.scope import ScopeRegistry
from .sync.discord_connector import collect_channel_records, ensure_discord_imported, source_config_from_channel
from .sync.snapshot_store import SnapshotStore


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv_if_available()

    parser = argparse.ArgumentParser(description="Sync whitelisted Discord channels into a RAG snapshot JSON.")
    parser.add_argument("--scope-config", help="JSON file with allowlisted channels. Defaults to ScopeRegistry.default().")
    parser.add_argument("--output", default="data/discord_snapshot.json", help="Snapshot JSON path to upsert into.")
    parser.add_argument("--guild-id", default=os.getenv("DISCORD_SERVER_ID", ""), help="Discord guild/server id.")
    parser.add_argument("--channel-id", action="append", dest="channel_ids", help="Only sync this allowlisted channel id.")
    parser.add_argument("--limit", type=int, default=int(os.getenv("DISCORD_SYNC_LIMIT", "500")))
    parser.add_argument("--replace", action="store_true", help="Replace the output snapshot with this sync result.")
    args = parser.parse_args()

    token = os.getenv("DISCORD_BOT_TOKEN")
    if not token:
        raise SystemExit("DISCORD_BOT_TOKEN is required.")
    if not args.guild_id:
        raise SystemExit("DISCORD_SERVER_ID or --guild-id is required.")

    asyncio.run(_run_sync(token=token, guild_id=str(args.guild_id), args=args))


async def _run_sync(*, token: str, guild_id: str, args: argparse.Namespace) -> None:
    discord = ensure_discord_imported()
    intents = discord.Intents.default()
    intents.guilds = True
    intents.messages = True
    intents.message_content = True

    registry = ScopeRegistry.from_file(args.scope_config)
    requested = set(args.channel_ids or [])
    channels = [
        channel
        for channel in registry.channels
        if channel.allow_sync and (not requested or channel.channel_id in requested)
    ]
    if not channels:
        raise SystemExit("No allowlisted channels selected for sync.")

    client = discord.Client(intents=intents)
    store = SnapshotStore(Path(args.output))

    @client.event
    async def on_ready() -> None:  # type: ignore[no-untyped-def]
        guild = client.get_guild(int(guild_id))
        if guild is None:
            print(f"Cannot access guild {guild_id}. Check bot membership and DISCORD_SERVER_ID.")
            await client.close()
            return

        all_records = []
        for channel_config in channels:
            discord_channel = guild.get_channel(int(channel_config.channel_id))
            if channel_config.thread_id:
                try:
                    discord_channel = client.get_channel(int(channel_config.thread_id)) or await client.fetch_channel(
                        int(channel_config.thread_id)
                    )
                except Exception:
                    discord_channel = discord_channel
            if discord_channel is None:
                try:
                    discord_channel = await client.fetch_channel(int(channel_config.channel_id))
                except Exception:
                    discord_channel = None
            if discord_channel is None:
                print(f"Skip {channel_config.name}: channel {channel_config.channel_id} not found or inaccessible.")
                continue
            records = await collect_channel_records(
                discord_channel,
                source_config_from_channel(channel_config),
                limit=args.limit,
            )
            all_records.extend(records)
            print(f"Synced {len(records)} records from #{channel_config.name}.")

        if args.replace:
            all_records.sort(key=lambda item: (str(item.get("created_at") or ""), str(item.get("source_id") or "")))
            store.save(all_records)
            print(f"Snapshot replaced at {args.output}. Total={len(all_records)}.")
        else:
            records, inserted, updated = store.upsert(all_records)
            print(f"Snapshot saved to {args.output}. Total={len(records)}, inserted={inserted}, updated={updated}.")
        await client.close()

    await client.start(token)


if __name__ == "__main__":
    main()
