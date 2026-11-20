"""Generates ORIGINAL symbolic test illustrations. Not natural-world photographs and never proof of model quality."""
import argparse, random, math
from pathlib import Path
from PIL import Image, ImageDraw
ROOT=Path(__file__).resolve().parents[2]
def draw_one(label,seed):
 r=random.Random(seed); im=Image.new('RGB',(224,224),(r.randint(175,220),r.randint(195,230),r.randint(170,205)));d=ImageDraw.Draw(im)
 d.rectangle((0,150,224,224),fill=(113,111,105));d.line((0,149,224,149),fill=(235,235,235),width=4)
 if label=='relevant':
  d.rectangle((50,70,173,174),fill=(37,110,90),outline=(24,52,43),width=4)
  d.rectangle((43,64,180,76),fill=(35,73,66))
  for _ in range(16):
   x=r.randint(20,205);y=r.randint(60,166);s=r.randint(6,20)
   d.ellipse((x,y,x+s,y+s),fill=r.choice([(230,189,57),(70,65,62),(225,225,212),(160,90,66)]))
 else:
  if seed%2:
   d.ellipse((48,44,172,148),fill=(50,110,160));d.ellipse((76,72,144,120),fill=(229,227,202))
  else:
   d.rectangle((70,54,154,150),fill=(200,193,181));d.line((70,54,154,150),fill=(78,96,140),width=8)
 return im

def main():
 p=argparse.ArgumentParser();p.add_argument('--count',type=int,default=24);args=p.parse_args();r=random.Random(1234)
 base=ROOT/'ml/datasets/synthetic';base.mkdir(parents=True,exist_ok=True)
 for split,n in [('train',args.count),('val',max(8,args.count//4)),('test',max(8,args.count//4))]:
  for label in ['relevant','irrelevant']:
   folder=base/split/label;folder.mkdir(parents=True,exist_ok=True)
   for i in range(n):draw_one(label, 42+10000*['train','val','test'].index(split)+i*2+(label=='relevant')).save(folder/f'{label}_{i:04d}.png')
 print(f'Données ILLUSTRATIVES générées: {base} ; ne PAS mesurer la performance terrain sur ces images.')
if __name__=='__main__':main()
