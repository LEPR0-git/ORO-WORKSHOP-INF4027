"""Predict labels for images, emit predictions CSV and side-by-side contact sheet.
Does NOT overwrite gold labels. Enables inspection of false rejects in the demo.
"""
import argparse,csv,json
from pathlib import Path
from PIL import Image,ImageDraw

def main():
 p=argparse.ArgumentParser();p.add_argument('--model',default='ml/outputs/mobile_mobilenet.pt');p.add_argument('--input',default='ml/datasets/synthetic/test');p.add_argument('--output',default='ml/outputs/labeled');a=p.parse_args()
 import torch
 from torchvision import transforms,models
 from torch import nn
 chk=torch.load(a.model,map_location='cpu',weights_only=True)
 net=models.mobilenet_v3_small(weights=None);net.classifier[-1]=nn.Linear(net.classifier[-1].in_features,2);net.load_state_dict(chk['state_dict']);net.eval()
 tf=transforms.Compose([transforms.Resize((224,224)),transforms.ToTensor(),transforms.Normalize([.485,.456,.406],[.229,.224,.225])])
 paths=sorted([x for x in Path(a.input).rglob('*') if x.suffix.lower() in ('.jpg','.png','.jpeg','.webp')])
 out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
 rows=[];tiles=[]
 for path in paths:
  im=Image.open(path).convert('RGB');x=tf(im).unsqueeze(0)
  with torch.no_grad():pr=torch.softmax(net(x),1)[0].tolist()
  cls=chk['classes'][int(pr[1]>pr[0])];conf=max(pr)
  gold=path.parent.name if path.parent.name in chk['classes'] else ''
  rows.append({'file':str(path),'gold_label':gold,'predicted_label':cls,'confidence':round(conf,4),'correct':(cls==gold) if gold else ''})
  tile=Image.new('RGB',(265,280),'white');pic=im.resize((224,224));tile.paste(pic,(20,5));draw=ImageDraw.Draw(tile)
  draw.text((8,235),f'prediction: {cls} ({conf:.2f})',fill='black');draw.text((8,253),f'ground truth: {gold or "UNKNOWN"}',fill=('green' if cls==gold else 'red') if gold else 'gray');tiles.append(tile)
 with (out/'predictions.csv').open('w',newline='',encoding='utf-8') as f:
  writer=csv.DictWriter(f,fieldnames=['file','gold_label','predicted_label','confidence','correct']);writer.writeheader();writer.writerows(rows)
 if tiles:
  cols=min(4,len(tiles));rows_n=(len(tiles)+cols-1)//cols;sheet=Image.new('RGB',(cols*265,rows_n*280),'#dddddd')
  for i,t in enumerate(tiles):sheet.paste(t,((i%cols)*265,(i//cols)*280))
  sheet.save(out/'contact_sheet.jpg',quality=90)
 summary={'images':len(rows),'with_gold':sum(bool(r['gold_label']) for r in rows),'accuracy_where_gold':round(sum(r['correct'] is True for r in rows)/sum(bool(r['gold_label']) for r in rows),4) if any(r['gold_label'] for r in rows) else None,'warnings':['Ne pas considérer les prédictions comme de nouvelles vérités terrain','Données synthétiques si input contient synthetic']}
 (out/'summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False));print(json.dumps(summary,indent=2,ensure_ascii=False));print('CSV:',out/'predictions.csv','Sheet:',out/'contact_sheet.jpg')
if __name__=='__main__':main()
