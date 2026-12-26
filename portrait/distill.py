"""Fit a person-specific neural texture volume to LivePortrait feature renders.
Usage: python distill.py sample_directory [training_steps] [checkpoint]
Leave the last 64 poses for validation. No runtime video or camera needed.
"""
import torch, sys, math, time, json
import numpy as np
import torch.nn.functional as F
from torch import nn
from pathlib import Path
from PIL import Image
home=Path(__file__).resolve().parent
folder=Path(sys.argv[1])
steps=int(sys.argv[2]) if len(sys.argv)>2 else 12500
torch.set_num_threads(3)
torch.manual_seed(721)
device='cuda'
torch.backends.cuda.matmul.allow_tf32=True
def xy(side):
    s=(torch.arange(side,device=device)+.5)*2/side-1
    y,x=torch.meshgrid(s,s,indexing='ij')
    return torch.stack([x,y],-1)
R=72
D=6
norm=[5.5,7.,4.5,1,.55,1.4,1.25,1.6,1,1]
def read(i):
    return torch.tensor(np.load(folder/f'{i}.npy'),device=device)
class Field(nn.Module):
    def __init__(self):
        super().__init__()
        self.a=nn.Linear(10,96)
        self.b=nn.Linear(96,53)
        self.maps=nn.Parameter(torch.zeros(64,R*R*6))
        self.vol=nn.Parameter(read(0).float().permute(2,0,1)[None,:,None].repeat(1,1,D,1,1)/255)
        self.register_buffer('norm',torch.tensor(norm))
    def forward(self,s,coords):
        n=s/self.norm
        latent=torch.cat([n,n.new_ones((len(n),1)),torch.tanh(self.b(F.silu(self.a(n))))],dim=-1)
        grid=(latent@self.maps).reshape(-1,R,R,6).permute(0,3,1,2)
        k=F.grid_sample(grid,coords,padding_mode='border',align_corners=False).permute(0,2,3,1)
        # X,Y and depth form a continuous sampling field in the learned RGB volume.
        z=(k[...,2:3]+(n[:,5,None,None,None]-.4)*1.5).tanh()
        p=torch.cat([coords+k[:,:,:,:2]*(10/256),z],-1)
        view=F.grid_sample(self.vol,p[None],padding_mode='border',align_corners=False)[0].permute(1,2,3,0)
        return view+.24*k[...,3:],grid
def save_image(path,img):
    Image.fromarray((img.clamp(0,1)*255).byte().cpu().numpy()).save(path)

s=torch.tensor(np.load(folder/'signals.npy'),device=device)
N=len(s)-64
print('loading',N,flush=True)
images=torch.empty(len(s),512,512,3,device=device,dtype=torch.uint8)
for i in range(len(s)):images[i].copy_(read(i))
m=Field().cuda()
if len(sys.argv)>3:m.load_state_dict(torch.load(sys.argv[3],weights_only=True))
opt=torch.optim.Adam([{'params':[m.maps],'lr':.003},{'params':m.a.parameters(),'lr':.003},{'params':m.b.parameters(),'lr':.003},{'params':[m.vol],'lr':.002}],fused=True)
all_c=xy(512)
batch=12
t=time.perf_counter()
samples=[]
for step in range(steps):
    ratio=step/steps
    rate=(.07+.93*math.cos(math.pi/2*ratio)**2)
    for group,lr in zip(opt.param_groups,[.002,.002,.002,.003]):group['lr']=lr*rate
    idx=torch.randint(N,(batch,),device=device)
    # Stratified samples with extra observations of speech, blinks and eye gaze.
    x=torch.randint(512,(batch,80,80,2),device=device)
    x[:,:32,:,0]=x[:,:32,:,0]%210+150
    x[:,:32,:,1]=x[:,:32,:,1]%150+132
    x[:,32:48,:,0]=x[:,32:48,:,0]%124+194
    x[:,32:48,:,1]=x[:,32:48,:,1]%68+202
    target=images[idx[:,None,None],x[...,1],x[...,0]].float()/255
    opt.zero_grad(set_to_none=True)
    pred,grid=m(s[idx],(x.float()+.5)/256-1)
    diff=pred-target
    reg=((grid[:,:,1:]-grid[:,:,:-1]).square().mean()+(grid[:,:,:,1:]-grid[:,:,:,:-1]).square().mean())
    loss=diff.abs().mean()+.1*diff.square().mean()+.009*reg
    loss.backward()
    opt.step()
    if step%500==0 or step==steps-1:
        with torch.no_grad():
            pos=torch.cat([s[-4:],s[:1]],0)
            est,_=m(pos,all_c[None].expand(len(pos),-1,-1,-1))
            truth=images[-4:].float()/255
            psnr=-10*math.log10((truth-est[:4]).square().mean().item())
            print(step,round(time.perf_counter()-t,2),round(loss.item(),5),round(psnr,2),flush=True)
            for i in range(5):save_image(folder/f'preview{i}.png',est[i])
            if step==0:save_image(folder/'target.png',truth[0])
            if step%2000==0 or step==steps-1:torch.save(m.state_dict(),folder/'checkpoint.pt')
            samples.append([step,psnr])
            (folder/'fit.json').write_text(json.dumps(samples))
with torch.no_grad():
    errors=[]
    for i in range(N,N+64,4):
        out,_=m(s[i:i+4],all_c[None].expand(4,-1,-1,-1))
        errors.extend((-10*(out-images[i:i+4].float()/255).square().mean((1,2,3)).log10()).tolist())
    print('mean/min PSNR, holdout',np.mean(errors),min(errors),flush=True)
    (folder/'metrics.json').write_text(json.dumps(dict(poses=N,steps=steps,psnr=errors)))

