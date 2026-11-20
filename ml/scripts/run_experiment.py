"""One-command local experiment: (optional) generate synthetic images, train, then label test images."""
import argparse, subprocess,sys
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--data',default='ml/datasets/synthetic');p.add_argument('--epochs',type=int,default=2);p.add_argument('--generate-demo',action='store_true');a=p.parse_args()
root=Path(__file__).resolve().parents[2]
def run(*args):
 print('>>',sys.executable,*args,flush=True)
 subprocess.run([sys.executable,*args],cwd=root,check=True)
if a.generate_demo:run('ml/scripts/generate_demo.py','--count','20')
run('ml/scripts/train_mobilenet.py','--data',a.data,'--epochs',str(a.epochs))
run('ml/scripts/label_after_training.py','--input',str(Path(a.data)/'test'))
print('Terminé. Voir ml/outputs/mobile_mobilenet.metrics.json et ml/outputs/labeled/')
