"""Download a pinned CPU inference runtime and the official Qwen GGUF model.

Models stay in .runtime, outside source control. No account or API key is needed.
"""
from pathlib import Path
from zipfile import ZipFile
import hashlib
import json
import requests
import argparse
import zlib

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / '.runtime' / 'llm'
MODEL_REPO = 'Qwen/Qwen2.5-3B-Instruct-GGUF'
MODEL_REV = '7dabda4d13d513e3e842b20f0d435c732f172cbe'
MODEL_NAME = 'qwen2.5-3b-instruct-q4_k_m.gguf'
BUILD = 'b12815'
RUNTIME_SHA = '8167d30d05420295ade9b9db3e73d0325aca75b72ced25c030d5dd3d7b0fde5a'


def download(url, path, expected):
    if path.is_file() and hashlib.file_digest(path.open('rb'), 'sha256').hexdigest() == expected:
        print('Verified existing', path.name, flush=True)
        return
    partial = path.with_suffix(path.suffix + '.part')
    offset = partial.stat().st_size if partial.exists() else 0
    with requests.get(url, headers={'Range': f'bytes={offset}-'} if offset else {}, stream=True, timeout=(30, 120)) as response:
        response.raise_for_status()
        append = offset > 0 and response.status_code == 206
        if not append:
            offset = 0
        total = offset + int(response.headers.get('Content-Length', 0))
        last = offset
        with partial.open('ab' if append else 'wb') as out:
            for chunk in response.iter_content(1024 * 1024):
                out.write(chunk)
                offset += len(chunk)
                if offset - last >= 64 * 1024 * 1024:
                    print(f'{path.name}: {offset / 1024**2:.0f} / {total / 1024**2:.0f} MB', flush=True)
                    last = offset
    with partial.open('rb') as f:
        actual = hashlib.file_digest(f, 'sha256').hexdigest()
    if actual != expected:
        raise RuntimeError(f'Checksum mismatch for {path.name}; retained partial download for inspection.')
    partial.replace(path)
    print('Downloaded and verified', path.name, flush=True)


def main():
    global MODEL_REPO, MODEL_REV, MODEL_NAME
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--small', action='store_true', help='Use the lighter 1.5B model instead of 3B')
    args = parser.parse_args()
    if args.small:
        MODEL_REPO = 'Qwen/Qwen2.5-1.5B-Instruct-GGUF'
        MODEL_REV = '91cad51170dc346986eccefdc2dd33a9da36ead9'
        MODEL_NAME = 'qwen2.5-1.5b-instruct-q4_k_m.gguf'
    RUNTIME.mkdir(parents=True, exist_ok=True)
    response = requests.get(f'https://huggingface.co/api/models/{MODEL_REPO}/tree/{MODEL_REV}', timeout=30)
    response.raise_for_status()
    record = next(x for x in response.json() if x['path'] == MODEL_NAME)
    model_sha = record['lfs']['oid']
    model_path = RUNTIME / MODEL_NAME
    download(f'https://huggingface.co/{MODEL_REPO}/resolve/{MODEL_REV}/{MODEL_NAME}', model_path, model_sha)
    archive = RUNTIME / f'llama-{BUILD}-bin-win-cpu-x64.zip'
    download(f'https://github.com/ggml-org/llama.cpp/releases/download/{BUILD}/{archive.name}', archive, RUNTIME_SHA)
    binary_dir = RUNTIME / 'bin'
    binary_dir.mkdir(exist_ok=True)
    with ZipFile(archive) as z:
        for info in z.infolist():
            target = (binary_dir / info.filename).resolve()
            if not target.is_relative_to(binary_dir.resolve()):
                raise RuntimeError('Unexpected archive path')
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            # An unchanged runtime may already be serving a model on Windows.
            # Do not attempt to overwrite an executable that is currently loaded.
            if target.is_file() and target.stat().st_size == info.file_size and zlib.crc32(target.read_bytes()) == info.CRC:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(info))
    metadata = {'model': MODEL_REPO, 'revision': MODEL_REV, 'file': MODEL_NAME, 'sha256': model_sha, 'runtime': BUILD, 'runtime_sha256': RUNTIME_SHA}
    (RUNTIME / 'model_manifest.json').write_text(json.dumps(metadata, indent=2), encoding='utf-8')
    print('Local model ready. Run Source/start_iteration2.ps1.', flush=True)


if __name__ == '__main__':
    main()
