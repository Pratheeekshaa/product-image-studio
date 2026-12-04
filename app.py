from __future__ import annotations
import json
import shutil
from PIL import Image
import streamlit as st
from src import core, render, jobs

st.set_page_config(page_title='Product Image Studio',page_icon='◈',layout='wide')
st.title('Product Image Studio')
st.caption('Create a coordinated listing: lifestyle · dimensions · product details')

with st.sidebar:
    st.header('Your products')
    with st.form('new_product',clear_on_submit=True):
        name=st.text_input('New product name')
        if st.form_submit_button('Create project'):
            try:
                p=core.create(name);st.session_state['project_select']=p['id'];st.rerun()
            except ValueError as e:st.error(str(e))
    products=core.list_projects()
    if not products:
        st.info('Create your first project to begin.')
        st.stop()
    names={p['id']:p['name'] for p in products}
    pid=st.selectbox('Open project',list(names),format_func=lambda x:names[x],key='project_select')
    st.caption('Your photographs and generated files remain in the local data folder. No paid APIs.')
    if st.checkbox('I want to delete this project',key=f'delcheck_{pid}'):
        if st.button('Permanently delete project',key=f'delete_{pid}'):
            shutil.rmtree(core.project_dir(pid));st.session_state.pop('project_select',None);st.rerun()
p=core.load(pid)
assets,design,lifestyle,gallery=st.tabs(['1 · Product & assets','2 · Infographics','3 · Lifestyle notebook','4 · Review & download'])

def choose_asset(label,key,roles=None):
    available=[a for a in p['assets'] if roles is None or a['role'] in roles]
    if not available:return None
    return st.selectbox(label,[a['id'] for a in available],format_func=lambda x:next(a['name']+' ('+a['role']+')' for a in available if a['id']==x),key=f'{pid}_{key}')

with assets:
    st.subheader('A single source of truth for your product')
    st.write('Upload real photographs and verified specifications. We never infer physical measurements.')
    col1,col2=st.columns(2)
    with col1:
        role=st.selectbox('Photo purpose',['main','cutout','detail','component','logo'],key=f'role_{pid}')
        uploads=st.file_uploader('Product photographs',type=['png','jpg','jpeg','webp'],accept_multiple_files=True,key=f'upload_{pid}')
        if st.button('Save uploaded photographs',disabled=not uploads):
            try:
                for f in uploads:core.add_asset(p,f.getvalue(),f.name,role)
                st.rerun()
            except Exception as e:st.error(f'Cannot read image: {e}')
        st.caption('For clean infographics, use a transparent PNG cutout. Automatic extraction is available in the notebook. Inspect thin wires and transparent gaps.')
    with col2:
        aid=choose_asset('Preview asset','preview')
        if aid:
            st.image(str(core.path(p,core.asset_by_id(p,aid)['file'])),width=300)
    with st.form(f'settings_{pid}'):
        name=st.text_input('Product name',p['name'],max_chars=100)
        accent=st.color_picker('Brand accent',p['accent'])
        ratio=st.selectbox('Output format',['Square · 1024 × 1024','Portrait · 1024 × 1280','Landscape · 1280 × 1024'],index=[[1024,1024],[1024,1280],[1280,1024]].index(p['size']))
        preservation=st.text_area('Details that must stay unchanged',p['preservation'],placeholder='Three tiers, black frame, wooden handle; preserve the fruit.')
        if st.form_submit_button('Save product settings'):
            if not name.strip():st.error('Enter a name')
            else:
                p.update(name=name.strip(),accent=accent,preservation=preservation,size=[[1024,1024],[1024,1280],[1280,1024]][['Square · 1024 × 1024','Portrait · 1024 × 1280','Landscape · 1280 × 1024'].index(ratio)])
                core.save(p);st.rerun()

with design:
    st.subheader('Exact content, editable layouts')
    aid=choose_asset('Product or component to illustrate','render',('main','cutout','component'))
    if not aid:st.info('Upload a product photo first.')
    else:
        dtype=st.radio('Template',['Dimensions','Features / details'],horizontal=True)
        st.caption('Each render creates a new version. Earlier outputs remain available in the gallery.')
        if dtype=='Dimensions':
            st.write('Use measured values. Arrow coordinates are fractions of canvas size (0–1); adjust them to the intended edges.')
            default=[dict(label='Height',value=1.0,unit='cm',x1=.87,y1=.25,x2=.87,y2=.78),dict(label='Width',value=1.0,unit='cm',x1=.2,y1=.87,x2=.8,y2=.87)]
            rows=st.data_editor(p['dimensions'] or default,num_rows='dynamic',hide_index=True,key=f'dim_{pid}',column_config={'unit':st.column_config.SelectboxColumn(options=['cm','mm','in'])})
            verified=st.checkbox('I verified these values and their component association',key=f'dim_verified_{pid}')
            if st.button('Create dimensions image'):
                try:
                    if not verified:raise ValueError('Confirm the measurements before rendering. The initial 1.0 values are placeholders.')
                    valid=core.validate_dimensions(rows)
                    im,report=render.dimensions(p,aid,valid)
                    p['dimensions']=valid;core.save(p)
                    core.add_output(p,im,'dimensions',report,dict(asset_id=aid,measurements=valid))
                    st.success('Dimensions image saved. Open Review & download.');st.image(im,width=500)
                except Exception as e:st.error(str(e))
        else:
            feature_options=['none']+[a['id'] for a in p['assets'] if a['role'] in ('detail','component')]
            st.caption('Optional asset_id associates a real detail/component photograph with a feature. Asset IDs are listed below.')
            for a in p['assets']:
                if a['role'] in ('detail','component'):st.caption(f"{a['name']} → {a['id']}")
            rows=st.data_editor(p['features'] or [dict(text='',asset_id='none')],num_rows='dynamic',hide_index=True,key=f'feat_{pid}',column_config={'asset_id':st.column_config.SelectboxColumn(options=feature_options)})
            approved=st.checkbox('These feature descriptions are accurate and approved',key=f'feature_approved_{pid}')
            if st.button('Create feature image'):
                try:
                    if not approved:raise ValueError('Confirm the feature claims first')
                    valid=[dict(text=str(r.get('text','')).strip(),asset_id=r.get('asset_id') or 'none') for r in rows if str(r.get('text','')).strip()]
                    im,report=render.features(p,aid,valid)
                    p['features']=valid;core.save(p);core.add_output(p,im,'features',report,dict(asset_id=aid,features=valid))
                    st.success('Feature image saved. Open Review & download.');st.image(im,width=500)
                except Exception as e:st.error(str(e))

with lifestyle:
    st.subheader('GPU processing without paid APIs')
    st.info('Your laptop prepares a job ZIP. Run the repository notebook in a GPU runtime, then import its result ZIP here. No generation runs secretly on your laptop.')
    st.link_button('Open Colab notebook','https://colab.research.google.com/github/Pratheeekshaa/product-image-studio/blob/main/notebooks/lifestyle_gpu.ipynb')
    aid=choose_asset('Source photograph or corrected cutout','job',('main','cutout'))
    prompt=st.text_area('Lifestyle scene',p['prompt'],placeholder='A modern kitchen countertop with soft daylight from the left.',key=f'prompt_{pid}')
    a,b,c=st.columns(3)
    cx=a.slider('Horizontal centre',.05,.95,float(p['placement'][0]),.01,key=f'cx_{pid}')
    cy=b.slider('Vertical centre',.05,.95,float(p['placement'][1]),.01,key=f'cy_{pid}')
    scale=c.slider('Maximum product size fraction',.1,.9,float(p['placement'][2]),.01,key=f'scale_{pid}')
    seed=st.number_input('Seed',0,2**31-1,42,key=f'seed_{pid}')
    count=st.selectbox('Lifestyle candidates',[1,2,3],key=f'count_{pid}')
    if aid and core.asset_by_id(p,aid)['role']=='cutout':
        try:
            preview,_=render.lifestyle_canvas(render.selected_image(p,aid),p['size'],[cx,cy,scale]);st.image(preview,width=320,caption='Placement preview, not generated content')
        except ValueError as e:st.warning(str(e))
    if st.button('Prepare GPU job',disabled=not aid):
        try:
            p.update(prompt=prompt,placement=[cx,cy,scale]);core.save(p)
            jid,raw=jobs.export_job(p,aid,int(seed),count)
            st.session_state[f'jobzip_{pid}']=(jid,raw)
        except Exception as e:st.error(str(e))
    if f'jobzip_{pid}' in st.session_state:
        jid,raw=st.session_state[f'jobzip_{pid}'];st.download_button('Download job ZIP',raw,f'job_{jid}.zip','application/zip')
    st.caption('In Colab: run setup → upload job → inspect/correct mask → generate → optional judge → download result. No free GPU is guaranteed.')
    uploaded=st.file_uploader('Import notebook result ZIP',type='zip',key=f'result_{pid}')
    if st.button('Import results',disabled=uploaded is None):
        try:
            n=jobs.import_results(p,uploaded.getvalue());st.success(f'Imported {n} images.');st.rerun()
        except Exception as e:st.error(f'Import rejected: {e}')

with gallery:
    st.subheader('Your complete listing image set')
    st.caption('Downloading never implies approval. Raw generation outputs are retained for research comparison. Checks are advisory, not a publication guarantee.')
    if not p['outputs']:st.info('Create an infographic or import a lifestyle result to populate this gallery.')
    else:
        selected=[]
        for o in reversed(p['outputs']):
            with st.expander(f"{o['kind'].replace('_',' ').title()} · version {o['version']} · {o['designer_status']}",expanded=True):
                left,right=st.columns([1,1])
                left.image(str(core.path(p,o['file'])),width=350)
                with right:
                    st.dataframe(o['report'],hide_index=True)
                    st.caption('Created: '+o['created'])
                    state=st.selectbox('Designer decision',['unreviewed','approved','needs_changes'],index=['unreviewed','approved','needs_changes'].index(o['designer_status']),key=f'status_{o["id"]}')
                    if st.button('Save decision',key=f'save_{o["id"]}'):
                        o['designer_status']=state;o['reviewed_at']=core.now();core.save(p);st.rerun()
                    if st.checkbox('Include in selected download',key=f'select_{o["id"]}'):selected.append(o['id'])
                    st.download_button('Download PNG',core.path(p,o['file']).read_bytes(),o['file'].split('/')[-1],'image/png',key=f'download_{o["id"]}')
        c1,c2=st.columns(2)
        c1.download_button('Download ALL images + manifest',jobs.export_outputs(p,[o['id'] for o in p['outputs']]),f'{core.slug(p["name"])}_all.zip','application/zip')
        if selected:c2.download_button('Download SELECTED images + manifest',jobs.export_outputs(p,selected),f'{core.slug(p["name"])}_selected.zip','application/zip')
        st.download_button('Download project metadata',json.dumps(p,indent=2),f'{core.slug(p["name"])}_metadata.json','application/json')
