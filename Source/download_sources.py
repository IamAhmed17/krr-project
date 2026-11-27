"""Download the URLs archived in the manifest to a NEW destination folder.

Usage: python Source/download_sources.py --output Dataset/refetched
The archived raw data is deliberately never overwritten. ChEMBL API data can
change; a checksum mismatch is reported, and must be reviewed before rebuilding.
"""
import argparse
import hashlib
import json
from pathlib import Path
import requests
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--output',required=True)
args=parser.parse_args()
out=Path(args.output).resolve()
if out==(ROOT/'Dataset/raw').resolve(): raise SystemExit('Choose a new destination; raw archives are preserved.')
out.mkdir(parents=True,exist_ok=True)
manifest=json.loads((ROOT/'Dataset/download_manifest.json').read_text())
for item in manifest:
    destination=out/item['file']
    if destination.exists(): raise SystemExit('Refusing to overwrite '+str(destination))
    response=requests.get(item['url'],timeout=120);response.raise_for_status()
    actual=hashlib.sha256(response.content).hexdigest()
    destination.write_bytes(response.content)
    print(item['file'],'matches archive:',actual==item['sha256'])
