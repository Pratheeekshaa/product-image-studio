import io,json,zipfile
import pytest
from PIL import Image
from src import core,jobs,render

@pytest.fixture
def project(tmp_path,monkeypatch):
    monkeypatch.setattr(core,'ROOT',tmp_path)
    p=core.create('Demo container')
    image=Image.new('RGBA',(200,300),(20,130,120,255))
    a=core.add_asset(p,core.png(image),'demo.png','main')
    return p,a

def test_persistence_and_revisions(project):
    p,a=project
    rows=core.validate_dimensions([dict(label='Height',value=20,unit='cm',x1=.87,y1=.25,x2=.87,y2=.78)])
    im,report=render.dimensions(p,a['id'],rows)
    o=core.add_output(p,im,'dimensions',report)
    o2=core.add_output(p,im,'dimensions',report)
    assert o2['version']==2 and core.path(p,o['file']).exists()
    assert len(core.load(p['id'])['outputs'])==2
    files=jobs.read_zip(jobs.export_outputs(p,[o['id']]))
    assert len(files)==2 and len(json.loads(files['manifest.json'])['outputs'])==1

def test_features_require_real_source(project):
    p,a=project
    im,report=render.features(p,a['id'],[dict(text='Approved feature',asset_id='none')])
    assert im.size==(1024,1024) and report[0]['reason']=='Approved feature'
    with pytest.raises(StopIteration):render.features(p,a['id'],[dict(text='Detail',asset_id='invented')])

@pytest.mark.parametrize('name',['../escape','/absolute','C:\\escape','a/../../escape'])
def test_unsafe_zip(name):
    with pytest.raises(ValueError):jobs.read_zip(jobs.make_zip({name:b'bad'}))

def test_duplicate_zip():
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:
        z.writestr('x','1');z.writestr('x','2')
    with pytest.raises(ValueError):jobs.read_zip(b.getvalue())

def test_invalid_dimensions():
    for val in (-1,float('nan'),float('inf'),0):
        with pytest.raises(ValueError):core.validate_dimensions([dict(label='Height',value=val,unit='cm')])

def test_clipping():
    with pytest.raises(ValueError):render.lifestyle_canvas(Image.new('RGBA',(100,100)),[1024,1024],[.05,.05,.8])

def test_job_roundtrip_and_duplicate(project):
    p,a=project;p['prompt']='Kitchen counter'
    jid,raw=jobs.export_job(p,a['id'])
    j=json.loads(jobs.read_zip(raw)['job.json'])
    r=dict(schema_version=1,job_id=jid,project_id=p['id'],source_fingerprint=j['source_fingerprint'],outputs=[dict(file='result.png',kind='lifestyle')])
    blob=jobs.make_zip({'result.json':json.dumps(r).encode(),'result.png':core.png(Image.new('RGB',(1024,1024)))})
    assert jobs.import_results(p,blob)==1
    assert p['outputs'][0]['report'][0]['status']=='not_evaluated'
    with pytest.raises(ValueError):jobs.import_results(p,blob)

def test_wrong_project_no_mutation(project):
    p,a=project;p['prompt']='Kitchen';jid,_=jobs.export_job(p,a['id'])
    r=dict(schema_version=1,project_id='wrong',job_id=jid)
    with pytest.raises(ValueError):jobs.import_results(p,jobs.make_zip({'result.json':json.dumps(r).encode()}))
    assert not p['outputs']

def test_empty_export(project):
    with pytest.raises(ValueError):jobs.export_outputs(project[0],[])

@pytest.mark.parametrize('size',[[1024,1024],[1024,1280],[1280,1024]])
def test_long_dimension_labels_fit_canvas(project,size):
    p,a=project;p['size']=size
    rows=core.validate_dimensions([dict(label='Overall assembled product height',value=49.8,unit='cm',x1=.87,y1=.25,x2=.87,y2=.78)])
    im,report=render.dimensions(p,a['id'],rows)
    assert im.size==tuple(size)
    assert report[0]['reason']=='Overall assembled product height: 49.8 cm'
