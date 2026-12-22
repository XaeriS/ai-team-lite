"""2.0: the team's instructions may be longer than a Windows command line (32,767 characters). The real engine is started
against a stand-in for Claude's server on this PC, so nothing is sent out and nothing is spent."""
import asyncio
import http.server
import json
import threading

import pytest

from app import auth, paths, winhelpers
from app.engine_text import friendly_error


def test_only_long_instructions_go_to_a_file(isolated):
    long = "é" * 3000
    got = winhelpers.instructions_from_files(["claude", "--append-system-prompt", long, "--system-prompt", "short"])
    assert got[1] == "--append-system-prompt-file" and open(got[2], encoding="utf-8").read() == long
    assert got[3:] == ["--system-prompt", "short"]


@pytest.mark.skipif(not paths.IS_WINDOWS or not auth.cli_path(), reason="needs the engine on Windows")
@pytest.mark.parametrize("preset", [True, False])
def test_the_engine_starts_and_reads_all_of_very_long_instructions(isolated, tmp_path, preset):
    from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKClient
    assert winhelpers.hide_engine_console()   # as the app does when it starts
    bodies = []

    class Stub(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            bodies.append(self.rfile.read(int(self.headers.get("content-length") or 0)).decode("utf-8", "replace"))
            out = json.dumps({"type": "error", "error": {"type": "invalid_request_error", "message": "stand-in"}}).encode()
            self.send_response(400)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *a):
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Stub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    text = "FIRST-MARK " + 'say "yes" \n' * 5000 + " LAST-MARK"
    options = ClaudeAgentOptions(
        cwd=str(tmp_path), setting_sources=[], max_turns=1,
        system_prompt={"type": "preset", "preset": "claude_code", "append": text} if preset else text,
        env={"ANTHROPIC_BASE_URL": f"http://127.0.0.1:{server.server_port}", "ANTHROPIC_API_KEY": "test-key",
             "ANTHROPIC_AUTH_TOKEN": "", "CLAUDE_CONFIG_DIR": str(tmp_path / "config"), "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"})

    async def run():
        client = ClaudeSDKClient(options)
        await client.connect()
        await client.query("hello")
        for _ in range(300):
            if any("LAST-MARK" in b for b in bodies):
                break
            await asyncio.sleep(0.1)
        await client.disconnect()
    try:
        asyncio.run(run())
    finally:
        server.shutdown()
        winhelpers.end_leftovers(everything=True)
    assert any("FIRST-MARK" in b and "LAST-MARK" in b for b in bodies)


def test_the_message_does_not_ask_to_reinstall_what_is_there(monkeypatch):
    from claude_agent_sdk import CLINotFoundError
    e = CLINotFoundError("Claude Code not found")
    e.__cause__ = FileNotFoundError(206, "The filename or extension is too long")
    monkeypatch.setattr(auth, "cli_path", lambda: "claude.exe")
    assert "Reinstall" not in friendly_error(e) and "too long" in friendly_error(e)
    monkeypatch.setattr(auth, "cli_path", lambda: None)
    assert "Reinstall" in friendly_error(e)
