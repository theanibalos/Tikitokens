import asyncio
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import PatternMatchingEventHandler
from core.base_plugin import BasePlugin


class FileWatcherPlugin(BasePlugin):
    """
    Watches Claude and Gemini chat directories for new/modified JSONL files
    and publishes 'dashboard.file_changed' events on the event bus.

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
        claude_dir = Path(
            self.config.get("CLAUDE_PROJECTS_DIR", "~/.claude/projects")
        ).expanduser()
        gemini_dir = Path(
            self.config.get("GEMINI_CHATS_DIR", "~/.gemini/tmp")
        ).expanduser()

        dirs_to_watch = []
        for directory, agent_id in [(claude_dir, "claude-code"), (gemini_dir, "gemini-cli")]:
            if directory.exists():
                dirs_to_watch.append((directory, agent_id))
                self.logger.info(f"[FileWatcher] Watching {agent_id} dir: {directory}")
            else:
                self.logger.warning(f"[FileWatcher] Dir not found, skipping ({agent_id}): {directory}")

        if not dirs_to_watch:
            self.logger.warning("[FileWatcher] No directories to watch — observer not started.")
            return

        observer = Observer()
        loop = asyncio.get_event_loop()

        for directory, agent_id in dirs_to_watch:
            handler = _JsonlEventHandler(
                base_dir=directory,
                agent_id=agent_id,
                event_bus=self.bus,
                loop=loop,
            )
            observer.schedule(handler, str(directory), recursive=True)

        observer.start()
        self._observer = observer
        self.logger.info("[FileWatcher] Observer started.")

    async def on_shutdown(self):
        if self._observer is not None:
            self._observer.stop()
            self._observer.join()
            self.logger.info("[FileWatcher] Observer stopped.")


class _JsonlEventHandler(PatternMatchingEventHandler):

    def __init__(self, base_dir: Path, agent_id: str, event_bus, loop):
        super().__init__(patterns=["*.jsonl"], ignore_directories=True, case_sensitive=False)
        self._base_dir = base_dir
        self._agent_id = agent_id
        self._bus = event_bus
        self._loop = loop

    def _publish(self, src_path: str):
        try:
            relative = Path(src_path).relative_to(self._base_dir)
            project_id = relative.parts[0] if relative.parts else ""
        except ValueError:
            project_id = ""

        payload = {
            "agent_id": self._agent_id,
            "project_id": project_id,
            "path": src_path,
        }

        try:
            self._loop.call_soon_threadsafe(
                asyncio.ensure_future,
                self._bus.publish("dashboard.file_changed", payload),
            )
        except RuntimeError:
            pass  # loop closed during shutdown

    def on_created(self, event):
        self._publish(event.src_path)

    def on_modified(self, event):
        self._publish(event.src_path)
