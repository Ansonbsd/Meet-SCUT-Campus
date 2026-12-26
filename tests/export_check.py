"""Compare the shipped WebGL model with each held-out teacher rendering."""
from pathlib import Path
import sys, numpy as np, json, time, hashlib
from playwright.sync_api import sync_playwright
HERE=Path(__file__).resolve().parent
model=HERE.parent/'web'
poses=Path(sys.argv[1])
weights=(model/'actor.bin').read_bytes()
signals=np.load(poses/'signals.npy')
metrics=json.loads((HERE.parent/'notes'/'metrics.json').read_text('utf8'))
n=metrics['poses']
assert len(signals)==n+64==2304
truth=np.stack([np.load(poses/f'{i}.npy') for i in range(n,n+64)])
assert truth.shape==(64,512,512,3) and truth.dtype==np.uint8
print('Teacher',truth.shape, 'Torch mean, min PSNR (dB):',np.mean(metrics['psnr']),min(metrics['psnr']))
def serve(r):
    file=r.request.url.split('/')[-1]
    if file=='':r.fulfill(content_type='text/html',body='<canvas width="512" height="512"></canvas><script src="live.js"></script>')
    elif file=='live.js':r.fulfill(content_type='application/javascript',body=(model/file).read_bytes())
    elif file=='actor.bin':r.fulfill(content_type='application/octet-stream',body=weights)
    elif file=='target':r.fulfill(content_type='application/octet-stream',body=truth.tobytes())
    else:r.abort()
with sync_playwright() as w:
    b=w.chromium.launch(channel='chrome',headless=True)
    p=b.new_page()
    p.route('http://127.0.0.1:40105/**',serve)
    p.goto('http://127.0.0.1:40105/')
    print(b.version)
    scores=p.evaluate("""async signals=>{
        const model=await (await fetch('/actor.bin')).arrayBuffer()
        const truth=new Uint8Array(await (await fetch('/target')).arrayBuffer())
        const canvas=document.querySelector('canvas')
        const actor=new NeuralFace(canvas,model),g=actor.g
        const info=g.getExtension('WEBGL_debug_renderer_info')
        const data=new Uint8Array(512*512*4)
        const out={renderer:info?g.getParameter(info.UNMASKED_RENDERER_WEBGL):'unknown',psnr:[],mouth:[]}
        const psnr=mse=>10*Math.log10(255*255/mse)
        for(let i=0;i<signals.length;i++){
            actor.render(signals[i])
            g.readPixels(0,0,512,512,g.RGBA,g.UNSIGNED_BYTE,data)
            if(g.getError()!==g.NO_ERROR)throw Error('render readback failure')
            let sum=0,mouth=0
            for(let y=0;y<512;y++)for(let x=0;x<512;x++){
                const from=4*((511-y)*512+x),to=3*((512*i+y)*512+x)
                let diff=0
                for(let k=0;k<3;k++)diff+=(data[from+k]-truth[to+k])**2
                sum+=diff
                if(x>=194&&x<318&&y>=202&&y<270)mouth+=diff
            }
            out.psnr.push(psnr(sum/(3*512*512)))
            out.mouth.push(psnr(mouth/(3*124*68)))
        }
        return out
    }""",signals[n:].tolist())
    scores['chrome']=b.version
    scores['weights']=hashlib.sha256(weights).hexdigest()
    scores['bytes']=len(weights)
    b.close()
print('Renderer',scores['renderer'])
for key in ('psnr','mouth'):
    print(key,np.mean(scores[key]),min(scores[key]))
print('Difference in means',np.mean(metrics['psnr'])-np.mean(scores['psnr']))
(HERE/'browser.json').write_text(json.dumps(scores,indent=2))


