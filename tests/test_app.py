from streamlit.testing.v1 import AppTest
from PIL import Image
from src import core

def test_application_with_assets_and_render(tmp_path,monkeypatch):
    monkeypatch.setattr(core,'ROOT',tmp_path)
    p=core.create('Sample vase')
    core.add_asset(p,core.png(Image.new('RGBA',(200,300),'teal')),'vase.png','cutout')
    app=AppTest.from_file('../app.py').run()
    assert not app.exception
    app.checkbox(key=f'dim_verified_{p["id"]}').check()
    next(b for b in app.button if b.label=='Create dimensions image').click().run()
    assert not app.exception
    assert not app.error
    assert len(core.load(p['id'])['outputs'])==1
    app.run()
    assert not app.exception
    next(b for b in app.button if b.label=='Save product settings').click().run()
    assert not app.exception
