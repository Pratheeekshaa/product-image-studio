"""Small persistent store. No model downloads or network activity on the laptop."""
from __future__ import annotations
import hashlib
import io
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from PIL import Image, ImageOps

ROOT = Path(os.environ.get('PRODUCT_STUDIO_DATA', 'data'))
Image.MAX_IMAGE_PIXELS = 25_000_000

def uid():
    return uuid.uuid4().hex

def now():
    return datetime.now(timezone.utc).isoformat()

def slug(value):
    return re.sub(r'[^a-zA-Z0-9_-]+', '_', value).strip('_')[:70] or 'product'

def project_dir(pid):
    if not re.fullmatch(r'[a-f0-9]{32}', pid):
        raise ValueError('Invalid project ID')
    return ROOT / pid

def save(p):
    directory = project_dir(p['id'])
    directory.mkdir(parents=True, exist_ok=True)
    p['updated'] = now()
    temp = directory / 'project.tmp'
    temp.write_text(json.dumps(p, indent=2), encoding='utf-8')
    temp.replace(directory / 'project.json')

def create(name):
    if not name.strip():
        raise ValueError('Enter a product name')
    p = dict(id=uid(), name=name.strip(), created=now(), assets=[], outputs=[], jobs={},
             dimensions=[], features=[], accent='#127C74', prompt='', preservation='',
             size=[1024,1024], placement=[0.5,0.52,0.65])
    save(p)
    return p

def list_projects():
    ROOT.mkdir(parents=True, exist_ok=True)
    values=[]
    for f in ROOT.glob('*/project.json'):
        try:
            values.append(json.loads(f.read_text(encoding='utf-8')))
        except (ValueError, OSError):
            continue
    return sorted(values, key=lambda x:x.get('updated',''), reverse=True)

def load(pid):
    return json.loads((project_dir(pid)/'project.json').read_text(encoding='utf-8'))

def path(p, relative):
    base=project_dir(p['id']).resolve()
    target=(base/relative).resolve()
    if not target.is_relative_to(base):
        raise ValueError('Invalid asset path')
    return target

def open_image(raw):
    if len(raw)>25*1024*1024:
        raise ValueError('Maximum image upload is 25 MB')
    im=Image.open(io.BytesIO(raw))
    im.load()
    return ImageOps.exif_transpose(im).convert('RGBA')

def png(im):
    b=io.BytesIO(); im.save(b,format='PNG'); return b.getvalue()

def add_asset(p,raw,name,role):
    im=open_image(raw)
    if role not in ('main','cutout','detail','component','logo'):
        raise ValueError('Unknown asset role')
    asset=dict(id=uid(),name=name,role=role)
    asset['file']='assets/'+asset['id']+'.png'
    target=path(p,asset['file']); target.parent.mkdir(exist_ok=True)
    target.write_bytes(png(im))
    p['assets'].append(asset); save(p); return asset

def asset_by_id(p,aid):
    return next(a for a in p['assets'] if a['id']==aid)

def fingerprint(p):
    fields={k:p.get(k) for k in ('name','assets','dimensions','features','accent','prompt','preservation','size','placement')}
    return hashlib.sha256(json.dumps(fields,sort_keys=True).encode()).hexdigest()

def add_output(p,im,kind,report,metadata=None):
    oid=uid(); version=1+sum(x['kind']==kind for x in p['outputs'])
    rel=f'outputs/{slug(p["name"])}_{kind}_v{version}_{oid[:6]}.png'
    dest=path(p,rel); dest.parent.mkdir(exist_ok=True); dest.write_bytes(png(im))
    out=dict(id=oid,kind=kind,version=version,file=rel,created=now(),report=report,
             metadata=metadata or {},source_fingerprint=fingerprint(p),designer_status='unreviewed')
    p['outputs'].append(out); save(p); return out

def validate_dimensions(rows):
    clean=[]
    for r in rows:
        if not str(r.get('label','')).strip():
            continue
        value=float(r.get('value',0))
        if not 0<value<1_000_000:
            raise ValueError('Each measurement must be positive and finite')
        if r.get('unit') not in ('cm','mm','in'):
            raise ValueError('Unit must be cm, mm or in')
        r=dict(r,value=value,label=str(r['label']).strip())
        for k in ('x1','y1','x2','y2'):
            v=float(r.get(k,0.5))
            if not 0.02<=v<=0.98:
                raise ValueError('Arrow coordinates must be between 0.02 and 0.98')
            r[k]=v
        if abs(r['x1']-r['x2'])+abs(r['y1']-r['y2'])<0.03:
            raise ValueError('Arrow endpoints are too close together')
        clean.append(r)
    return clean
