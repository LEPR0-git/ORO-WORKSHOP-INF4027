"""Optional export of PyTorch checkpoint for a native React Native ONNX runtime. Requires pip install onnx."""
import argparse
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--model',default='ml/outputs/mobile_mobilenet.pt');p.add_argument('--out',default='ml/outputs/mobile-filter.onnx');a=p.parse_args()
import torch
from torchvision import models
from torch import nn
chk=torch.load(a.model,map_location='cpu',weights_only=True)
net=models.mobilenet_v3_small(weights=None);net.classifier[-1]=nn.Linear(net.classifier[-1].in_features,2)
net.load_state_dict(chk['state_dict']);net.eval();Path(a.out).parent.mkdir(parents=True,exist_ok=True)
torch.onnx.export(net,torch.randn(1,3,224,224),a.out,input_names=['input'],output_names=['logits'],opset_version=17,dynamic_axes={'input':{0:'batch'},'logits':{0:'batch'}})
print('ONNX exported:',a.out, 'NOTE: validate parity and model distribution before mobile deployment')
