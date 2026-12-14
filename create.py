"""Generate the Kaggle notebook and kernel metadata for the VoiceStudio tunnel host.

The notebook installs VoiceStudio at a pinned commit, starts the backend once,
then supervises a Pinggy tunnel. Pinggy's free tier drops the SSH session after
60 minutes; the supervisor reconnects and prints a fresh public URL, so the
backend (and its loaded model, jobs, and /kaggle/working data) survives a
tunnel rotation. The allowed-host list carries Pinggy domain suffixes so a
rotated subdomain still passes the DNS-rebinding gate.
"""
import json
import os
import pathlib
import sys

p = pathlib.Path(__file__).parent

code = '''import os, subprocess, sys, time, secrets, urllib.request, json
from urllib.parse import urlparse

def run(args):
    print('RUN:', ' '.join(args), flush=True)
    subprocess.run(args, check=True)

# Pinggy free rotates the public hostname on every reconnect, so the
# DNS-rebinding allow-list carries domain suffixes instead of one exact host.
# The origin check stays exact but is satisfied because the browser page and
# the API share the same tunnel origin.
os.environ.update(
    OMNIVOICE_SERVER_MODE='1',
    OMNIVOICE_ANALYTICS_DISABLED='1',
    OMNIVOICE_DATA_DIR='/kaggle/working/voicestudio-data',
    OMNIVOICE_ALLOWED_HOSTS='.pinggy-free.link,.free.pinggy.net,.pinggy.link,.pinggy.io',
    PYTHONUNBUFFERED='1',
    TORCH_COMPILE_DISABLE='1',
)
run(['nvidia-smi'])
run(['git','clone','--filter=blob:none','https://github.com/debpalash/VoiceStudio.git','/kaggle/working/VoiceStudio'])
os.chdir('/kaggle/working/VoiceStudio')
run(['git','checkout','d535c6b26'])
run([sys.executable,'-m','pip','install','-q','uv'])
run([sys.executable,'-m','uv','pip','install','--python',sys.executable,'--no-cache','--constraint','deploy/torch-constraints.txt','--constraint','deploy/security-constraints.txt','--override','deploy/uv-overrides.txt','.'])
cudnn_dir=os.path.join(sys.prefix,'lib',f'python{sys.version_info.major}.{sys.version_info.minor}','site-packages','cudnn8_compat')
run([sys.executable,'-m','uv','pip','install','--python',sys.executable,'--no-cache','--no-deps','--target',cudnn_dir,'nvidia-cudnn-cu12==8.9.7.29'])
import torch
assert torch.cuda.is_available(), 'GPU unavailable'
print('GPU:', torch.cuda.get_device_name(0), flush=True)
run(['npm','install','-g','bun@1.4.2'])
run(['bun','install','--frozen-lockfile'])
run(['bun','run','--cwd','electron','build:web'])

password = secrets.token_urlsafe(18)
os.environ['PYTHONPATH'] = '/kaggle/working/VoiceStudio/backend'

def start_backend():
    # --no-proxy-headers keeps request.client.host at 127.0.0.1. Pinggy
    # forwards over the SSH tunnel, so trusting X-Forwarded-For would turn
    # every caller into a remote address and trip the admin loopback gate
    # during model-package install.
    return subprocess.Popen([
        sys.executable, '-m', 'uvicorn', 'main:app',
        '--app-dir', 'backend', '--host', '127.0.0.1', '--port', '3900',
        '--no-proxy-headers',
    ])

def backend_ready(proc):
    if proc.poll() is not None:
        return False
    try:
        with urllib.request.urlopen('http://127.0.0.1:3900/health', timeout=3) as r:
            return r.status == 200
    except Exception:
        return False

server = start_backend()
for i in range(240):
    if backend_ready(server):
        break
    time.sleep(2)
else:
    raise RuntimeError('Backend not ready')
print('Backend healthy', flush=True)

def start_tunnel():
    return subprocess.Popen(
        ['ssh','-p','443','-o','StrictHostKeyChecking=accept-new',
         '-o','ServerAliveInterval=30','-o','ExitOnForwardFailure=yes',
         '-L','4300:localhost:4300','-R','0:localhost:3900','-t','-t',
         'free.pinggy.io', f'b:studio:{password}'],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

def tunnel_url(proc):
    if proc.poll() is not None:
        return None
    try:
        with urllib.request.urlopen('http://127.0.0.1:4300/urls', timeout=2) as r:
            urls = json.load(r).get('urls') or []
    except Exception:
        return None
    return next((x for x in urls if x.startswith('https://')), urls[0] if urls else None)

rotation = 0
while True:
    if server.poll() is not None:
        print('BACKEND_EXITED code', server.returncode, 'restarting', flush=True)
        server = start_backend()
        for i in range(240):
            if backend_ready(server):
                break
            time.sleep(2)
        else:
            raise RuntimeError('Backend failed to restart')
        print('Backend healthy', flush=True)

    tunnel = start_tunnel()
    url = None
    for i in range(60):
        if tunnel.poll() is not None:
            break
        url = tunnel_url(tunnel)
        if url:
            break
        time.sleep(2)
    if url:
        rotation += 1
        host = urlparse(url).hostname
        # The origin gate reads its allow-list once at import, so a rotated
        # host cannot be added to OMNIVOICE_ALLOWED_ORIGINS without a restart.
        # Same-origin pages still pass: the browser's Origin equals the
        # tunnel's own origin (destination check), so no extra entry is needed.
        print(f'VOICESTUDIO_URL[{rotation}]:', url, flush=True)
        print('TUNNEL_USER: studio', flush=True)
        print('TUNNEL_PASSWORD:', password, flush=True)
        print('TUNNEL_HOST:', host, flush=True)
    else:
        print('TUNNEL_DOWN no url; reconnecting', flush=True)

    while tunnel.poll() is None:
        if server.poll() is not None:
            break
        time.sleep(15)
    if tunnel.poll() is not None:
        print('TUNNEL_DOWN code', tunnel.returncode, 'reconnecting', flush=True)
    time.sleep(5)
'''

nb = {
    'cells': [{
        'cell_type': 'code',
        'execution_count': None,
        'id': 'voicestudio-host',
        'metadata': {},
        'outputs': [],
        'source': code.splitlines(keepends=True),
    }],
    'metadata': {'kernelspec': {'display_name': 'Python 3', 'language': 'python', 'name': 'python3'}},
    'nbformat': 4,
    'nbformat_minor': 5,
}
(p / 'voicestudio.ipynb').write_text(json.dumps(nb, indent=2) + '\n', encoding='utf-8', newline='\n')

# Kernel IDs must match the Kaggle account owning the active API token,
# otherwise `kaggle kernels push` fails with 409 Conflict.
DEFAULT_OWNER = 'YOUR_KAGGLE_USERNAME'
VOICESTUDIO_KAGGLE_OWNER = os.environ.get('VOICESTUDIO_KAGGLE_OWNER', '').strip()
if not VOICESTUDIO_KAGGLE_OWNER:
    VOICESTUDIO_KAGGLE_OWNER = DEFAULT_OWNER
if VOICESTUDIO_KAGGLE_OWNER == DEFAULT_OWNER:
    print(
        f'WARNING: Using placeholder owner "{DEFAULT_OWNER}". '
        'Set VOICESTUDIO_KAGGLE_OWNER=<your-kaggle-username> before running `kaggle kernels push`.',
        file=sys.stderr,
    )


def meta(kernel_id, title, folder):
    m = {
        'id': kernel_id,
        'title': title,
        'code_file': 'voicestudio.ipynb',
        'language': 'python',
        'kernel_type': 'notebook',
        'is_private': True,
        'enable_gpu': True,
        'enable_internet': True,
        'machine_shape': 'NvidiaTeslaT4',
        'dataset_sources': [],
        'competition_sources': [],
        'kernel_sources': [],
        'model_sources': [],
    }
    target = p / folder if folder else p
    target.mkdir(parents=True, exist_ok=True)
    (target / 'kernel-metadata.json').write_text(json.dumps(m, indent=2) + '\n', encoding='utf-8', newline='\n')
    if folder:
        (target / 'voicestudio.ipynb').write_text(json.dumps(nb, indent=2) + '\n', encoding='utf-8', newline='\n')
    print('Prepared', kernel_id, '->', target)


meta(VOICESTUDIO_KAGGLE_OWNER + '/voicestudio-pinggy-private', 'VoiceStudio Pinggy Private', None)
meta(VOICESTUDIO_KAGGLE_OWNER + '/voicestudio-pinggy-p100', 'VoiceStudio Pinggy P100', 'p100')
