"""GPU portrait renderer. Inference only. Input = continuous motion parameters."""
from pathlib import Path
import math, json, time,sys,io,statistics
import torch
from torch.nn import functional as F
from PIL import Image
from src.modules.warping_network import WarpingNetwork
from src.modules.spade_generator import SPADEDecoder
from src.utils.camera import get_rotation_matrix
from src.modules.util import make_coordinate_grid

HOME=Path(__file__).resolve().parent/'weights'
PARAMS=json.loads((HOME/'params.json').read_text())
def load(name,cls):
    m=cls(**PARAMS[name+'_params'])
    m.load_state_dict(torch.load(HOME/(name+'.pt'),map_location='cpu',weights_only=True))
    m.eval()
    for layer in m.modules():
        if hasattr(layer,'weight_orig'):
            torch.nn.utils.remove_spectral_norm(layer)
        if isinstance(layer,torch.nn.Conv3d):
            layer.to(memory_format=torch.channels_last_3d)
        if isinstance(layer,torch.nn.Conv2d):
            layer.to(memory_format=torch.channels_last)
    return m.cuda().half()

class Portrait:
    def __init__(self,size=64):
        torch.set_grad_enabled(False)
        torch.set_num_threads(2)
        self.size=size
        self.w=load('warping_module',WarpingNetwork)
        self.decoder=load('spade_generator',SPADEDecoder)
        self.d=torch.load(HOME/'reference.pt',map_location='cuda',weights_only=True)
        self.signal=torch.zeros(10,device='cuda')
        self.origin=self.points()
        v=self.d['vol']
        m=self.w.dense_motion_network
        self.grid=make_coordinate_grid((16,size,size),self.origin).unsqueeze(0)
        compressed=m.norm(m.compress(v)).relu()
        self.features=compressed.repeat(22,1,1,1,1)
        self.source_heat=self.heatmap(self.origin)
        self.stream=torch.cuda.Stream()
        self.stream.wait_stream(torch.cuda.current_stream())
        self.graph=None
        with torch.cuda.stream(self.stream):
            for _ in range(4):self.result=self.forward()
            self.stream.synchronize()
            g=torch.cuda.CUDAGraph()
            with torch.cuda.graph(g,stream=self.stream):
                self.result=self.forward()
            self.graph=g
        self.stream.synchronize()

    def points(self):
        d=self.d
        pitch,yaw,roll,blink,smile,jaw,rounding,gaze,eye_y,brow=self.signal.unbind()
        rot=get_rotation_matrix(d['pitch']+pitch,d['yaw']+yaw,d['roll']+roll)
        p=d['kp'].reshape(1,21,3)@rot+d['exp'].reshape(1,21,3)
        p[:,19,1]+=jaw*.030
        p[:,19,2]+=jaw*.003
        p[:,17,1]-=jaw*.003
        p[:,14,1]+=rounding*.009-smile*.014
        p[:,20,1]+=rounding*.004-smile*.009
        p[:,17,2]-=rounding*.006
        for i in (11,15):
            p[:,i,0]+=gaze*.002
            p[:,i,1]+=blink*.018+eye_y*.002
        for i in (13,16):p[:,i,1]-=blink*.005+smile*.002
        for i in (3,7):p[:,i,1]-=smile*.002
        p[:,1,1]+=brow*.003
        p[:,2,1]-=brow*.003
        p*=d['scale'][...,None]
        p[:,:,:2]+=d['t'][:,None,:2]
        return p

    def heatmap(self,kp):
        return ((self.grid-kp.reshape(21,1,1,1,3)).square().sum(-1)*-50).exp().half()

    def forward(self):
        # Exact sparse motion has a single translation per keypoint. Redistribute
        # the weighted sum over offsets to avoid a repeated identity grid.
        target=self.points()
        shifts=F.pad((self.origin-target)[0],(0,0,1,0))
        coords=self.grid+shifts[:,None,None,None,:]
        feat=F.grid_sample(self.features,coords.half(),align_corners=False)
        heat=F.pad(self.heatmap(target)-self.source_heat,(0,0,0,0,0,0,1,0))
        x=torch.cat([heat[:,None],feat],dim=1).reshape(1,110,16,self.size,self.size)
        m=self.w.dense_motion_network
        pred=m.hourglass(x.contiguous(memory_format=torch.channels_last_3d))
        mask=m.mask(pred).softmax(dim=1)
        delta=mask.permute(0,2,3,4,1).reshape(-1,22)@shifts.half()
        grid=self.grid+delta.view(self.grid.shape)
        if self.size!=64:
            grid=F.interpolate(grid.permute(0,4,1,2,3),size=(16,64,64),mode='trilinear',align_corners=True).permute(0,2,3,4,1)
        y=F.grid_sample(self.d['vol'],grid.half(),align_corners=False).reshape(1,512,64,64)
        occ=m.occlusion(pred.reshape(1,-1,self.size,self.size)).sigmoid()
        if self.size!=64:occ=F.interpolate(occ,size=(64,64),mode='bilinear')
        y=self.w.fourth(self.w.third(y.contiguous(memory_format=torch.channels_last)))*occ
        image=self.decoder(y)
        return (image[0].permute(1,2,0)*255).clamp(0,255).byte().contiguous()

    def frame(self,signal):
        with torch.cuda.stream(self.stream):
            self.signal.copy_(torch.tensor(signal,dtype=torch.float32))
            self.graph.replay()
            return self.result.cpu().numpy()

def jpeg(pix):
    out=io.BytesIO()
    Image.fromarray(pix).save(out,'JPEG',quality=93,subsampling=0)
    return out.getvalue()

if __name__=='__main__':
    t=time.perf_counter()
    model=Portrait(int(sys.argv[1]) if len(sys.argv)>1 else 64)
    print('warm',time.perf_counter()-t,flush=True)
    times=[]
    for i in range(100):
        s=math.sin(i/15)
        t=time.perf_counter()
        a=model.frame([2*s,6*s,3*s,1 if i==55 else 0,.1,(s+1)*.55,-s,s,0,s])
        b=jpeg(a)
        times.append(time.perf_counter()-t)
        if i in (3,23,55,74):Path(f'live{i}.jpg').write_bytes(b)
    print('FPS, median (ms), memory reserved (MB)',100/sum(times),statistics.median(times)*1000,torch.cuda.max_memory_reserved()/1e6)
