"""Real train loop for MobileNetV3-Small using ImageFolder.
For demonstration works on symbolic data; for production supply licensed field photos.
"""
import argparse, json, random, time
from pathlib import Path

def main():
 p=argparse.ArgumentParser()
 p.add_argument('--data',default='ml/datasets/synthetic')
 p.add_argument('--epochs',type=int,default=2)
 p.add_argument('--batch-size',type=int,default=8)
 p.add_argument('--lr',type=float,default=.0005)
 p.add_argument('--pretrained',action='store_true',help='Downloads ImageNet weights if not cached')
 p.add_argument('--out',default='ml/outputs/mobile_mobilenet.pt')
 a=p.parse_args()
 import torch
 from torch import nn
 from torchvision import datasets,transforms,models
 from torch.utils.data import DataLoader
 torch.manual_seed(42);random.seed(42)
 tf=transforms.Compose([transforms.Resize((224,224)),transforms.ToTensor(),transforms.Normalize([.485,.456,.406],[.229,.224,.225])])
 root=Path(a.data)
 dsets={s:datasets.ImageFolder(root/s,transform=tf) for s in ('train','val','test')}
 classes=dsets['train'].classes
 if classes!=['irrelevant','relevant']:raise RuntimeError('Classes attendues: irrelevant, relevant ; obtenu '+str(classes))
 for s in dsets:
  if dsets[s].classes!=classes:raise RuntimeError('Classes différentes dans '+s)
 dl={s:DataLoader(dsets[s],batch_size=a.batch_size,shuffle=(s=='train'),num_workers=0) for s in dsets}
 w=models.MobileNet_V3_Small_Weights.DEFAULT if a.pretrained else None
 m=models.mobilenet_v3_small(weights=w)
 m.classifier[-1]=nn.Linear(m.classifier[-1].in_features,len(classes))
 # In offline demo, no pretrained weights: all trainable. In pretrained mode, train head + last backbone block.
 if a.pretrained:
  for p in m.features.parameters():p.requires_grad=False
  for p in m.features[-1].parameters():p.requires_grad=True
 opt=torch.optim.AdamW(filter(lambda p:p.requires_grad,m.parameters()),lr=a.lr)
 criterion=nn.CrossEntropyLoss()
 def evaluate(split):
  m.eval();correct=total=0; loss=0;tp=fn=fp=0
  with torch.no_grad():
   for xx,yy in dl[split]:
    outputs=m(xx);loss+=criterion(outputs,yy).item()*len(yy);pred=outputs.argmax(1)
    total+=len(yy);correct+=(pred==yy).sum().item();tp+=((pred==1)&(yy==1)).sum().item();fn+=((pred==0)&(yy==1)).sum().item();fp+=((pred==1)&(yy==0)).sum().item()
  return {'loss':round(loss/max(total,1),4),'accuracy':round(correct/max(total,1),4),'relevant_recall':round(tp/max(tp+fn,1),4),'false_accepts':fp,'false_rejections':fn,'samples':total}
 history=[];best=-1;out=Path(a.out);out.parent.mkdir(parents=True,exist_ok=True)
 for epoch in range(1,a.epochs+1):
  m.train()
  for x,y in dl['train']:
   opt.zero_grad();loss=criterion(m(x),y);loss.backward();opt.step()
  val=evaluate('val');history.append({'epoch':epoch,'val':val});print('epoch',epoch,val,flush=True)
  if val['relevant_recall']+val['accuracy']>best:
   best=val['relevant_recall']+val['accuracy'];torch.save({'state_dict':m.state_dict(),'classes':classes,'architecture':'mobilenet_v3_small','preprocessing':'imagenet_norm_224'},out)
 checkpoint=torch.load(out,map_location='cpu',weights_only=True);m.load_state_dict(checkpoint['state_dict'])
 results={'data':str(root),'pretrained':a.pretrained,'epochs':a.epochs,'history':history,'test':evaluate('test'),'warning':'Évaluation sur images synthétiques non représentative du terrain' if 'synthetic' in str(root) else 'Vérifier indépendance et représentativité du test.'}
 out.with_suffix('.metrics.json').write_text(json.dumps(results,indent=2,ensure_ascii=False),encoding='utf-8')
 print('Saved',out,'metrics',out.with_suffix('.metrics.json'))
if __name__=='__main__':main()
