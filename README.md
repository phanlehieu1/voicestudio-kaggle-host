# VoiceStudio Kaggle Host

Run VoiceStudio on a Kaggle GPU (Tesla T4) and expose it through a Pinggy tunnel.

Vietnamese version: [README.vi.md](README.vi.md)

## What the notebook does

1. Clones VoiceStudio at pinned commit `d535c6b26`.
2. Installs dependencies with `uv` using the repo's constraint files, and adds `nvidia-cudnn-cu12==8.9.7.29` into `cudnn8_compat`.
3. Builds the frontend with `bun@1.4.2`.
4. Starts the Uvicorn backend once at `127.0.0.1:3900` with `--no-proxy-headers`. Pinggy forwards traffic over an SSH tunnel; trusting `X-Forwarded-For` would turn every request into a remote address and trip the admin gate (`loopback origin required`) during model package installation.
5. Supervises the Pinggy tunnel. The free tier drops the SSH connection after 60 minutes; the notebook reconnects automatically and prints a new `VOICESTUDIO_URL[n]` in Logs. The backend, the loaded model, and `/kaggle/working` survive the rotation.
6. Sets `OMNIVOICE_ALLOWED_HOSTS` to Pinggy domain suffixes (`.pinggy-free.link`, `.free.pinggy.net`, ...) so rotated subdomains pass the DNS-rebinding check without restarting the backend.

## Files

- `create.py` — generates `voicestudio.ipynb` and `kernel-metadata.json`.
- `voicestudio.ipynb` / `kernel-metadata.json` — primary kernel (T4).
- `p100/` — optional second kernel so two sessions can run in parallel. Note: Kaggle has retired `NvidiaTeslaP100`; the session still runs on a T4.

## Running

Requirements: Kaggle CLI authenticated (`kaggle`) and an account with GPU quota.

```bash
git clone https://github.com/phanlehieu1/voicestudio-kaggle-host.git
cd voicestudio-kaggle-host
VOICESTUDIO_KAGGLE_OWNER=<your-kaggle-username> python create.py
kaggle kernels push -p . --accelerator NvidiaTeslaT4 --timeout 4200
```

Optional second session (up to two sessions concurrently):

```bash
cd p100
kaggle kernels push -p . --accelerator NvidiaTeslaT4 --timeout 4200
```

Check status and logs:

```bash
kaggle kernels status <owner>/voicestudio-pinggy-private
kaggle kernels logs <owner>/voicestudio-pinggy-private
```

After `Backend healthy`, the logs contain:

```
VOICESTUDIO_URL[1]: https://<host>.run.pinggy-free.link
TUNNEL_USER: studio
TUNNEL_PASSWORD: <random>
```

Sign in with HTTP Basic auth using `TUNNEL_USER` / `TUNNEL_PASSWORD`. Each tunnel rotation prints a fresh URL and the same tunnel password.

## Configuration

Set `VOICESTUDIO_KAGGLE_OWNER=<your-kaggle-username>` before running `python create.py` so the generated `kernel-metadata.json` files use your Kaggle username (defaults to the placeholder `YOUR_KAGGLE_USERNAME` if unset).

- Linux / macOS: `VOICESTUDIO_KAGGLE_OWNER=<your-kaggle-username> python create.py`
- PowerShell: `$env:VOICESTUDIO_KAGGLE_OWNER="<your-kaggle-username>"; python create.py`

Kernel IDs must match the Kaggle account that owns the active API token; otherwise `kaggle kernels push` fails with `409 Conflict`.

## Cleanup

```bash
kaggle kernels delete <owner>/voicestudio-pinggy-private -y
kaggle kernels delete <owner>/voicestudio-pinggy-p100 -y
```

Kaggle sessions are temporary and consume GPU quota. Data under `/kaggle/working` is lost when the session ends.

## License

MIT — see [LICENSE](LICENSE).
