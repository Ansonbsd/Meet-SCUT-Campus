"""Run from the workspace with Python 3.12 to create the upload archive."""
from pathlib import Path
import zipfile,sys
root=Path(__file__).resolve().parents[1]
archive=root.parent/'MeetSCUT2.zip'
if archive.exists() and '--replace' not in sys.argv:
    raise SystemExit('MeetSCUT2.zip exists. Use --replace to rebuild.')
if not (root/'runtime/python.exe').is_file() or not (root/'brain/qwen.gguf').is_file():
    raise SystemExit('Restore the runtime and models first. See README.md.')
files=sorted(f for f in root.rglob('*') if f.is_file() and
             '__pycache__' not in f.parts and not any(p.startswith(('.', '~')) for p in f.relative_to(root).parts) and
             f.suffix.lower() not in ('.pyc','.tmp','.log'))
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=4) as z:
    for f in files:
        z.write(f,Path('MeetSCUT2')/f.relative_to(root),compress_type=zipfile.ZIP_STORED if f.suffix in ('.gguf','.mp4','.pt','.png','.webp') else zipfile.ZIP_DEFLATED)
with zipfile.ZipFile(archive) as z:
    if z.testzip() is not None:raise SystemExit('CRC mismatch')
    assert all('MeetSCUT2/'+s in z.namelist() for s in ['Start.bat','Report.docx','Results/Demo.mp4','runtime/python.exe','voice/asr/model.int8.onnx','voice/tts/model.onnx','web/actor.bin','brain/bge.gguf','brain/qwen.gguf'])
    print(len(z.namelist()),'files',archive.stat().st_size,'bytes')
