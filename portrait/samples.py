"""Create a numerical supervised set from LivePortrait, no user recordings."""
from neural import *
import numpy as np
folder=Path(sys.argv[1])
folder.mkdir(parents=True,exist_ok=True)
count=int(sys.argv[2]) if len(sys.argv)>2 else 2048
seq=torch.quasirandom.SobolEngine(10,scramble=True,seed=41).draw(count).numpy()
controls=(seq*2-1)*np.array([5.5,7.,4.5,1,.55,1,1.25,1.6,1,1],np.float32)
controls[:,3]=np.clip((seq[:,3]-.62)*3,0,1)
controls[:,5]=np.maximum(0,seq[:,5]*1.75-.35)
controls[:,6]=controls[:,6]*np.minimum(1,controls[:,5]*2.6)
controls[0]=0
np.save(folder/'signals.npy',controls)
model=Portrait()
start=time.perf_counter()
for i,params in enumerate(controls):
    path=folder/f'{i}.npy'
    if not path.exists():np.save(path,model.frame(params))
    if i%100==0:print(i,round(time.perf_counter()-start,2),flush=True)
