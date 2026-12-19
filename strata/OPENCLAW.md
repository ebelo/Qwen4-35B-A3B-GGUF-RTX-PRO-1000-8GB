# OpenClaw with Strata Qwen 4 at 272K

Start the Windows Strata launcher with `-Profile Pi272K` on port 18099. OpenClaw runs in WSL and connects to the same model server as Pi through a WSL loopback relay. The provider advertises 278,528 context tokens and an 8,192-token output limit. The full input and output share the context window.

From this `strata/` directory in WSL, with Windows interop, Python 3, and a systemd user session:

```bash
mkdir -p ~/.local/bin
cp qwen4-strata-272k-bridge.py ~/.local/bin/
systemd-run --user --unit=qwen4-strata-272k-relay \
  /usr/bin/python3 "$HOME/.local/bin/qwen4-strata-272k-bridge.py" --serve
curl -fsS http://127.0.0.1:18100/health
```

Start the shared relay once per WSL boot. It stays available across Pi and OpenClaw sessions. If Pi already owns port 18100 through its session-scoped relay, exit that Pi session before starting the shared relay. The health response should report `max_context: 278528`.

Validate and apply the provider patch:

```bash
openclaw config patch --file openclaw-272k.json --dry-run
openclaw config patch --file openclaw-272k.json
openclaw models list --provider strata-qwen4-272k
```

If `agents.defaults.modelPolicy.allow` already restricts model selection, append `strata-qwen4-272k/qwen4-local` to the existing list. The patch adds the provider and model alias. Your existing OpenClaw default stays selected.

Select **Qwen4 Strata 272K** in OpenClaw, or verify a run without external delivery:

```bash
openclaw agent --session-id strata-272k-smoke --model strata-qwen4-272k/qwen4-local --thinking off -m 'Reply with only OK.'
```

The model is served on Windows loopback and the relay listens on WSL loopback. Start the Windows server before selecting the model.

## Optional 512K Windows server

Stop the existing Strata server and run from the repository root.

```powershell
.\strata\Start-Strata.ps1 -Profile OpenClaw512K
```

This profile uses UD-IQ3_XXS and reserves a 524,288-token window on the same endpoint. Set the OpenClaw provider model's contextWindow to 524288 only while this profile is the one started on Windows. Keep Pi's model context at 278528 to match the tested Pi limit. Starting the default 272K server again requires resetting OpenClaw's advertised context to 278528. Startup and short generation were checked at 512K. Accuracy with a filled 512K prompt has not been benchmarked.
