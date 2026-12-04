# Pi in WSL

The Windows Qwen 4 server stays on loopback. The included Pi extension starts a session-local HTTP relay on WSL loopback port 18095, on demand for Qwen 4. The relay calls Windows curl via WSL interop to reach the Windows listener on port 8094.

With Pi, Python 3, and Windows interop available, run from the repository root in WSL:

```bash
mkdir -p ~/.local/bin ~/.pi/agent/extensions
cp pi/qwen4-windows-bridge.py ~/.local/bin/
cp pi/qwen4-windows.ts ~/.pi/agent/extensions/
```

Merge the entry from [provider.json](provider.json) into the existing `providers` object in `~/.pi/agent/models.json`. If `~/.pi/agent/settings.json` specifies `enabledModels`, add `qwen4-windows/qwen4-local` to that array. Start the Windows server before sending a prompt.

In Pi, run `/reload`, then `/model` and select `qwen4-local`. You can also use `pi --model qwen4-windows/qwen4-local --thinking off`. Pi thinking level is independent of the server's MTP setting.
