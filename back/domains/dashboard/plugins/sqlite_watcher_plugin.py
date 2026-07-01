import asyncio
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import PatternMatchingEventHandler
from core.base_plugin import BasePlugin


class SqliteWatcherPlugin(BasePlugin):
    """
    Watches SQLite-backed agent databases (e.g. OpenCode's opencode.db) for
    writes and publishes 'dashboard.db_changed' events on the event bus.

    Unlike Claude/Gemini, OpenCode keeps every session in one SQLite file
    instead of per-session JSONL files, so there is no per-project directory
    to watch — live writes land in the '-wal' sidecar file under WAL mode,
    with the main '.db' file updated on checkpoint. Both are watched.

    Watchdog runs its observer in a background thread; bridge to asyncio
    is done via loop.call_soon_threadsafe so the event bus (which is
    async) is always called from the correct thread.
    """

    def __init__(self, event_bus, logger, config):
        self.bus = event_bus
        self.logger = logger
        self.config = config
        self._observer = None

    async def on_boot(self):
        opencode_db = Path(
            self.config.get("OPENCODE_DB_PATH", "~/.local/share/opencode/opencode.db")
        ).expanduser()

        dbs_to_watch = []
        for db_path, agent_id in [(opencode_db, "opencode")]:
            if db_path.exists():
                dbs_to_watch.append((db_path, agent_id))
                self.logger.info(f"[SqliteWatcher] Watching {agent_id} db: {db_path}")
            else:
                self.logger.warning(f"[SqliteWatcher] DB not found, skipping ({agent_id}): {db_path}")

        if not dbs_to_watch:
            self.logger.warning("[SqliteWatcher] No databases to watch — observer not started.")
            return

        observer = Observer()
        loop = asyncio.get_event_loop()

        for db_path, agent_id in dbs_to_watch:
            handler = _SqliteEventHandler(
                db_path=db_path,
                agent_id=agent_id,
                event_bus=self.bus,
                loop=loop,
            )
            observer.schedule(handler, str(db_path.parent), recursive=False)

        observer.start()
        self._observer = observer
        self.logger.info("[SqliteWatcher] Observer started.")

    async def shutdown(self):
        if self._observer is not None:
            self._observer.stop()
            self._observer.join()
            self.logger.info("[SqliteWatcher] Observer stopped.")


class _SqliteEventHandler(PatternMatchingEventHandler):
    """Fires on writes to a specific db file or its WAL/journal sidecars."""

    def __init__(self, db_path: Path, agent_id: str, event_bus, loop):
        super().__init__(
            patterns=[db_path.name, f"{db_path.name}-wal", f"{db_path.name}-journal"],
            ignore_directories=True,
            case_sensitive=False,
        )
        self._db_path = db_path
        self._agent_id = agent_id
        self._bus = event_bus
        self._loop = loop

    def _publish(self):
        payload = {
            "agent_id": self._agent_id,
            "db_path": str(self._db_path),
        }
        try:
            self._loop.call_soon_threadsafe(
                asyncio.ensure_future,
                self._bus.publish("dashboard.db_changed", payload),
            )
        except RuntimeError:
            pass  # loop closed during shutdown

    def on_created(self, event):
        self._publish()

    def on_modified(self, event):
        self._publish()
