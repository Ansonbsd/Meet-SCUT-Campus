"""Convert upstream weights and cache the source feature tensor (development only)."""
import torch, yaml,sys,json
from pathlib import Path
import numpy as np
from PIL import Image
from src.modules.appearance_feature_extractor import AppearanceFeatureExtractor
from src.modules.motion_extractor import MotionExtractor
from src.utils.camera import headpose_pred_to_degree
here=Path(__file__).resolve().parent
cfg=yaml.safe_load((here/'models.yaml').read_text())['model_params']
dst=here/'weights'
def read(k):
    return torch.load(Path(sys.argv[1])/(k+'.pth'),map_location='cpu',weights_only=True)
def load(k,cls):
    m=cls(**cfg[k+'_params'])
    m.load_state_dict(read(k))
    return m.eval()
with torch.no_grad():
    photo=Image.open(here.parent/'web/xiaohua.png').convert('RGB').resize((256,256),Image.Resampling.LANCZOS)
    x=torch.tensor(np.array(photo)).permute(2,0,1)[None].float()/255
    vol=load('appearance_feature_extractor',AppearanceFeatureExtractor)(x)
    data=load('motion_extractor',MotionExtractor)(x)
    for k in ['pitch','yaw','roll']:data[k]=headpose_pred_to_degree(data[k])
    torch.save(dict(data,vol=vol.half()),dst/'reference.pt')
    for k in ['warping_module','spade_generator']:
        torch.save({a:v.half() if v.dtype==torch.float32 else v for a,v in read(k).items()},dst/(k+'.pt'))
    (dst/'params.json').write_text(json.dumps(cfg))
