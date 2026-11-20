"""Prepare deterministic stratified image splits from 2 user-curated folders; no label inference from image contents."""
import argparse,hashlib,shutil
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--source',required=True,help='Directory containing relevant/ and irrelevant/');p.add_argument('--out',default='ml/datasets/prepared/mobile');a=p.parse_args()
source=Path(a.source);out=Path(a.out)
for label in ('relevant','irrelevant'):
 if not (source/label).is_dir():raise SystemExit(f'Missing {source/label}')
 paths=sorted([f for f in (source/label).rglob('*') if f.suffix.lower() in ('.jpeg','.jpg','.png','.webp')])
 if not paths:raise SystemExit('No images in '+str(source/label))
 for file in paths:
  h=int(hashlib.sha256(str(file.relative_to(source)).encode()).hexdigest()[:8],16)%100
  split='train' if h<70 else 'val' if h<85 else 'test'
  dest=out/split/label;dest.mkdir(parents=True,exist_ok=True)
  shutil.copy2(file,dest/(file.stem+'_'+hashlib.sha256(str(file).encode()).hexdigest()[:8]+file.suffix.lower()))
 print(label,len(paths),'images')
print('Prepared',out,'WARNING: split by filename hash, inspect geographic/temporal leakage manually.')
