"""Optional local photo cache for this checkout. Uses the SCUT URLs in landmarks.json."""
from pathlib import Path
import json
import re
from urllib.parse import urlsplit
from urllib.request import urlopen

WEB=Path(__file__).resolve().parents[1]/'web'


def cache():
    folder=WEB/'photos'
    folder.mkdir(exist_ok=True)
    points=json.loads((WEB/'landmarks.json').read_text('utf-8'))
    for key,point in points.items():
        src=point['image']
        parts=urlsplit(src)
        if not (re.fullmatch('[a-z_]+',key) and parts.scheme=='https'
                and parts.hostname in ('www2.scut.edu.cn','www.lib.scut.edu.cn')):
            raise ValueError(key)
        path=folder/(key+'.jpg')
        if path.exists():
            print('Present:',key)
            continue
        try:
            with urlopen(src,timeout=12) as response:
                data=response.read(16*1024*1024)
            if not (data.startswith(b'\xff\xd8\xff') and data.rstrip().endswith(b'\xff\xd9')):
                raise ValueError('Not a complete JPEG')
            with path.open('xb') as dest:
                dest.write(data)
            print('Saved:',key,len(data))
        except (OSError,ValueError) as e:
            print('Not cached:',key,e)


if __name__=='__main__':
    cache()
