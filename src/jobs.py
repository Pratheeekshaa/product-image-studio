"""Versioned ZIP exchange. Archives are validated and never extracted blindly."""
import io
import json
import zipfile
from pathlib import PurePosixPath
from .core import uid,now,png,path,save,asset_by_id,open_image,add_asset,add_output,fingerprint

MAX_TOTAL=150*1024*1024

def make_zip(files):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:
        for name,content in files.items():z.writestr(name,content)
    return b.getvalue()

def read_zip(raw):
    if len(raw)>MAX_TOTAL:raise ValueError('Archive too large')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        if len(infos)>100 or sum(x.file_size for x in infos)>MAX_TOTAL:raise ValueError('Archive exceeds limits')
        names=[x.filename for x in infos]
        if len(names)!=len(set(names)):raise ValueError('Duplicate archive paths')
        for name in names:
            p=PurePosixPath(name)
            if p.is_absolute() or '..' in p.parts or '\\' in name or ':' in name:
                raise ValueError('Unsafe archive path')
        return {x.filename:z.read(x) for x in infos if not x.is_dir()}

def export_job(p,aid,seed=42,count=1):
    if not p['prompt'].strip():raise ValueError('Enter a lifestyle scene prompt')
    if count not in (1,2,3):raise ValueError('Request 1–3 candidates')
    a=asset_by_id(p,aid);jid=uid()
    job=dict(schema_version=1,job_id=jid,project_id=p['id'],source_fingerprint=fingerprint(p),
             product_name=p['name'],asset_role=a['role'],source='source.png',prompt=p['prompt'],
             preservation=p['preservation'],size=p['size'],placement=p['placement'],
             seed=int(seed),count=count,steps=30,created=now())
    data=make_zip({'job.json':json.dumps(job,indent=2).encode(),'source.png':path(p,a['file']).read_bytes()})
    p['jobs'][jid]=dict(created=now(),fingerprint=job['source_fingerprint'],imported=False)
    save(p);return jid,data

def import_results(p,raw):
    files=read_zip(raw)
    if 'result.json' not in files:raise ValueError('Missing result.json')
    r=json.loads(files['result.json'])
    jid=r.get('job_id')
    if r.get('schema_version')!=1 or r.get('project_id')!=p['id'] or jid not in p['jobs']:
        raise ValueError('Results do not match a job exported from this project')
    if p['jobs'][jid]['imported']:raise ValueError('This job was already imported')
    if r.get('source_fingerprint')!=p['jobs'][jid]['fingerprint']:raise ValueError('Source fingerprint mismatch')
    entries=r.get('outputs',[])
    if not isinstance(entries,list) or not entries or len(entries)>6:raise ValueError('Expected 1–6 output images')
    # Validate every file before changing the project.
    checked=[]
    for e in entries:
        if e.get('kind') not in ('lifestyle','lifestyle_raw'):raise ValueError('Unexpected output kind')
        im=open_image(files[e['file']])
        report=e.get('report',[dict(rule='visual_quality',status='not_evaluated',reason='Judge was not run.')])
        if not isinstance(report,list) or any(not isinstance(c,dict) or c.get('status') not in ('pass','fail','needs_review','not_evaluated') or not isinstance(c.get('reason'),str) or not isinstance(c.get('rule'),str) for c in report):
            raise ValueError('Invalid assessment format')
        checked.append((e,im,report))
    cutout=open_image(files['cutout.png']) if 'cutout.png' in files else None
    if cutout:add_asset(p,png(cutout),'Notebook product cutout','cutout')
    for e,im,report in checked:
        out=add_output(p,im,e['kind'],report,dict(job_id=jid,generation=e.get('metadata',{}),job_source_fingerprint=r['source_fingerprint']))
        out['source_fingerprint']=r['source_fingerprint']
    p['jobs'][jid]['imported']=True;save(p)
    return len(checked)

def export_outputs(p,ids):
    selected=[o for o in p['outputs'] if o['id'] in ids]
    if not selected:raise ValueError('Select at least one output')
    files={o['file'].split('/')[-1]:path(p,o['file']).read_bytes() for o in selected}
    files['manifest.json']=json.dumps(dict(project_id=p['id'],product=p['name'],outputs=selected),indent=2).encode()
    return make_zip(files)
