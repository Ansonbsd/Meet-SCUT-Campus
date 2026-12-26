"""Export 3-D portrait volume and the neural weights in WebGL texture order."""
from pathlib import Path
import torch,sys,struct,numpy as np
home=Path(__file__).resolve().parents[1]
d=torch.load(sys.argv[1],map_location="cpu",weights_only=True)
r=int(np.sqrt(d["maps"].shape[1]/6))
with (home/"web/actor.bin").open("wb") as f:
    f.write(struct.pack("<4I",2,r,d["vol"].shape[2],512))
    for k in ("norm","a.weight","a.bias","b.weight","b.bias"):
        f.write(d[k].numpy().astype("<f").tobytes())
    fields=d["maps"].reshape(64,r,r,6).numpy()
    rgba=np.zeros((64,r,2,r,4),np.float16)
    rgba[:,:,0]=fields[:,:,:,:4]
    rgba[:,:,1,:,:2]=fields[:,:,:,4:]
    f.write(rgba.tobytes())
    f.write((d["vol"][0].permute(1,2,3,0).clamp(0,1)*255).round().byte().numpy().tobytes())
print(r, f.name)
