from streamlit.testing.v1 import AppTest
from PIL import Image
import pytest
from src import core

@pytest.fixture
def studio(tmp_path,monkeypatch):
    monkeypatch.setattr(core,'ROOT',tmp_path)
    p=core.create('Three tier kitchen storage basket')
    core.add_asset(p,core.png(Image.new('RGB',(281,369),'teal')),'basket.jpg','main')
    return p,AppTest.from_file('../app.py').run()

def click(app,label):
    next(b for b in app.button if b.label==label).click().run()
    assert not app.exception

def test_dimension_form_and_persistent_preview(studio):
    p,app=studio;pid=p['id']
    app.number_input(key=f'dim_value_{pid}_0').set_value(49.8)
    app.text_input(key=f'dim_label_{pid}_0').input('Overall assembled product height')
    app.number_input(key=f'dim_value_{pid}_1').set_value(39.9)
    app.checkbox(key=f'dim_verified_{pid}').check()
    click(app,'Create dimensions image')
    assert not app.error
    stored=core.load(pid)
    assert len(stored['outputs'])==1
    assert stored['dimensions'][0]['value']==49.8
    assert stored['outputs'][0]['report'][0]['reason']=='Overall assembled product height: 49.8 cm'
    app.run()
    assert not app.exception
    assert any(x.value=='**Latest saved image**' for x in app.markdown)

def test_feature_form_with_main_photo_only(studio):
    p,app=studio;pid=p['id']
    next(r for r in app.radio if r.label=='Template').set_value('Features / details').run()
    app.text_area(key=f'feature_text_{pid}_0').input('Three baskets for kitchen storage')
    app.text_area(key=f'feature_text_{pid}_1').input('Wooden carrying handle')
    app.checkbox(key=f'feature_approved_{pid}').check()
    click(app,'Create feature image')
    assert not app.error
    saved=core.load(pid)
    assert saved['outputs'][0]['kind']=='features'
    assert saved['features'][0]['text']=='Three baskets for kitchen storage'
    app.run()
    assert any(x.value=='**Latest saved image**' for x in app.markdown)
    assert not app.exception

def test_empty_fields_have_actionable_errors(studio):
    p,app=studio
    click(app,'Create dimensions image')
    assert 'greater than zero' in app.error[0].value
    assert not core.load(p['id'])['outputs']
    next(r for r in app.radio if r.label=='Template').set_value('Features / details').run()
    click(app,'Create feature image')
    assert 'at least one feature' in app.error[0].value
    assert not core.load(p['id'])['outputs']

def test_unapproved_features_are_not_rendered(studio):
    p,app=studio
    next(r for r in app.radio if r.label=='Template').set_value('Features / details').run()
    app.text_area(key=f'feature_text_{p["id"]}_0').input('Three tiers')
    click(app,'Create feature image')
    assert 'approval checkbox' in app.error[0].value
    assert not core.load(p['id'])['outputs']

def test_api_consent_required_before_network(studio,monkeypatch):
    from src import space_api
    def no_network(*args,**kwargs):raise AssertionError('Network should not be called')
    monkeypatch.setattr(space_api,'generate',no_network)
    p,app=studio
    app.text_area(key=f'api_scene_{p["id"]}').input('Kitchen counter')
    click(app,'Generate lifestyle image')
    assert 'Confirm sending' in app.error[0].value
    assert not core.load(p['id'])['outputs']
