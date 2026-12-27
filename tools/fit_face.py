"""Estimate the portrait's front-surface geometry once. No image leaves this machine.
python tools/fit_face.py path/to/face_landmarker.task   (mediapipe, numpy, scipy)
"""
import json
import sys
from pathlib import Path

import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import vision
from scipy.spatial import Delaunay

root=Path(__file__).resolve().parents[1]
opt=vision.FaceLandmarkerOptions(base_options=mp.tasks.BaseOptions(
    model_asset_buffer=Path(sys.argv[1]).read_bytes()),num_faces=1)
with vision.FaceLandmarker.create_from_options(opt) as detector:
    points=detector.detect(mp.Image.create_from_file('web/xiaohua.png')).face_landmarks[0]
face=np.asarray([(p.x,p.y,p.z) for p in points[:468]])*512
# Extra control points at the fringe and behind the cheekbones.
forehead=[[177,144,38],[178,124,27],[187,103,12],[200,84,-2],[216,70,-9],
          [233,63,-14],[252,62,-16],[269,65,-15],[283,74,-11],[296,88,-4],
          [314,110,8],[329,132,30],[336,151,45],[340,176,65],[174,169,65]]
face=np.vstack([face,forehead])
# Unroll the temples for triangulation. Points in front of the ear share
# nearly the same projected pixel but are centimetres apart in depth.
chart=face[:,:2].copy()
chart[:,0]+=np.sign(chart[:,0]-257)*np.maximum(0,face[:,2]-20)*.49
mesh=Delaunay(chart)
out={'points':face.round(2).tolist(),'indices':mesh.simplices[:,::-1].tolist()}
Path(__file__).with_name('xiaohua_face.json').write_text(json.dumps(out,separators=(',',':')))
print(len(face),len(mesh.simplices))
