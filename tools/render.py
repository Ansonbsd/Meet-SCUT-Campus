"""Bake learned 3-D feature volumes into synchronized pose/viseme atlases.
Usage: python tools/render.py Path/to/LivePortrait Path/to/base_models [preview]
Requires torch, numpy, Pillow and PyYAML. No face detector or tracking footage.
"""
import math, sys
from pathlib import Path
import numpy as np
from PIL import Image
import torch, yaml
lp,weights=map(lambda s: Path(s).resolve(),sys.argv[1:3])
sys.path.insert(0,str(lp))
from src.modules.appearance_feature_extractor import AppearanceFeatureExtractor
from src.modules.motion_extractor import MotionExtractor
from src.modules.warping_network import WarpingNetwork
from src.modules.spade_generator import SPADEDecoder
from src.utils.camera import get_rotation_matrix, headpose_pred_to_degree
root=Path(__file__).resolve().parents[1]/'web'
dest=root/'frames'
dest.mkdir(exist_ok=True)
cfg=yaml.safe_load((lp/'src/config/models.yaml').read_text(encoding='utf8'))['model_params']
device='cuda' if torch.cuda.is_available() else 'cpu'
def load(k,cls):
    model=cls(**cfg[k+'_params'])
    model.load_state_dict(torch.load(weights/(k+'.pth'),map_location='cpu',weights_only=True))
    return model.eval().to(device)
torch.set_grad_enabled(False)
appearance=load('appearance_feature_extractor',AppearanceFeatureExtractor)
motion=load('motion_extractor',MotionExtractor)
warp=load('warping_module',WarpingNetwork)
decode=load('spade_generator',SPADEDecoder)
photo=Image.open(root/'xiaohua.png').convert('RGB').resize((256,256),Image.Resampling.LANCZOS)
x=torch.tensor(np.array(photo),device=device).permute(2,0,1)[None].float()/255
vol=appearance(x)
data=motion(x)
angles=[headpose_pred_to_degree(data[k]) for k in ('pitch','yaw','roll')]
# Independently tuned offsets in LivePortrait's implicit landmark space.
def points(pitch=0,yaw=0,roll=0,blink=0,smile=0,jaw=0,rounding=0,gaze=0):
    rot=get_rotation_matrix(*(a+b for a,b in zip(angles,[pitch,yaw,roll])))
    p=data['kp'].reshape(1,21,3)@rot+data['exp'].reshape(1,21,3)
    p[:,19,1]+=jaw*.027
    p[:,19,2]+=jaw*.003
    p[:,17,1]-=jaw*.003
    p[:,14,1]+=rounding*.009-smile*.014
    p[:,20,1]+=rounding*.004-smile*.009
    p[:,17,2]-=rounding*.006
    p[:,[11,15],0]+=gaze*.002
    p[:,[11,15],1]+=blink*.017
    p[:,[13,16],1]-=blink*.005+smile*.002
    p[:,[3,7],1]-=smile*.002
    p*=data['scale'][...,None]
    p[:,:,:2]+=data['t'][:,None,:2]
    return p
source=points()
def render(*args):
    y=decode(warp(vol,kp_source=source,kp_driving=points(*args))['out'])
    return Image.fromarray((y[0].permute(1,2,0).clamp(0,1)*255).byte().cpu().numpy())
if 'preview' in sys.argv:
    for i,args in enumerate([(),(0,0,0,1),(1,3,-2,0,.1,.65),(0,0,0,0,0,1,1),(0,0,0,0,.5,.3)]):
        render(*args).save('sample%d.png'%i)
    quit()
sin=math.sin
# Each strip contains a full base and six separately synthesized articulation frames.
for mode in range(3):
    for i in range(144 if mode==0 else 48):
        t=i*math.tau/(144 if mode==0 else 48)
        blink=max(0,1-min(abs(i-b) for b in ([31,111] if not mode else [16]))/3)
        if mode==0:
            pose=(1.25*sin(3*t)+.65*sin(6*t),2.8*sin(t)+.8*sin(4*t),1.6*sin(2*t),blink,.1*sin(t*2),)
        else:
            a=sin(t/2)**2
            pose=((4*sin(2*t) if mode==1 else -3)*a,(-3 if mode==1 else 5)*a,(-3 if mode==1 else 4)*a,blink,(.45 if mode==1 else -.19)*a)
        atlas=Image.new('RGB',(1024,512))
        for j,(amount,rounded) in enumerate([(0,0),(.22,0),(.42,0),(.68,0),(.95,0),(.56,1),(.32,-.55)]):
            im=render(*pose,amount,rounded,pose[1]*.22)
            if j==0: atlas.paste(im)
            else: atlas.paste(im.crop((128,174,384,344)),(512+(j-1)%2*256,(j-1)//2*170))
        atlas.save(dest/f'{mode}-{i}.webp',quality=90,method=3)
        if i%12==0:print(mode,i,flush=True)

