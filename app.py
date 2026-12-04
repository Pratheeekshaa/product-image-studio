from __future__ import annotations
import json
import shutil
from PIL import Image
import streamlit as st
from src import core, render, jobs, space_api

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
assets,lifestyle,design,gallery=st.tabs(['1 · Product & assets','2 · Lifestyle generation','3 · Infographics','4 · Review & download'])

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
            st.write('Enter actual measurements below. Leave an unused measurement at zero; it will not appear.')
            defaults=[dict(label='Height',value=0.0,unit='cm',x1=.87,y1=.25,x2=.87,y2=.78),
                      dict(label='Width',value=0.0,unit='cm',x1=.2,y1=.87,x2=.8,y2=.87),
                      dict(label='Depth',value=0.0,unit='cm',x1=.12,y1=.68,x2=.26,y2=.79)]
            previous=p['dimensions']
            with st.form(f'dimension_form_{pid}'):
                rows=[]
                for i in range(3):
                    r=previous[i] if i<len(previous) else defaults[i]
                    cols=st.columns([2,2,1])
                    label=cols[0].text_input(f'Measurement {i+1}',r['label'],key=f'dim_label_{pid}_{i}',max_chars=60)
                    value=cols[1].number_input(f'Value {i+1}',min_value=0.0,max_value=999999.0,value=float(r['value']),step=.1,format='%.2f',key=f'dim_value_{pid}_{i}')
                    unit=cols[2].selectbox(f'Unit {i+1}',['cm','mm','in'],index=['cm','mm','in'].index(r['unit']),key=f'dim_unit_{pid}_{i}')
                    coords={}
                    with st.expander(f'Adjust arrow for measurement {i+1} (optional)'):
                        st.caption('Positions are fractions of image width/height. Review arrow attachment in the preview.')
                        cs=st.columns(4)
                        for j,k in enumerate(('x1','y1','x2','y2')):
                            coords[k]=cs[j].number_input(k,.02,.98,float(r[k]),.01,key=f'dim_{pid}_{i}_{k}')
                    if value>0:
                        rows.append(dict(label=label,value=value,unit=unit,**coords))
                verified=st.checkbox('I verified these values and their component association',key=f'dim_verified_{pid}')
                submitted=st.form_submit_button('Create dimensions image',type='primary')
            if submitted:
                try:
                    if not rows:raise ValueError('Enter at least one measurement greater than zero.')
                    if not verified:raise ValueError('Tick the measurement verification checkbox, then click Create dimensions image.')
                    valid=core.validate_dimensions(rows)
                    im,report=render.dimensions(p,aid,valid)
                    p['dimensions']=valid;core.save(p)
                    core.add_output(p,im,'dimensions',report,dict(asset_id=aid,measurements=valid))
                    st.success('Dimensions image created. Preview and download it below.')
                except Exception as e:st.error(f'Dimensions image could not be created: {e}')
            output_kind='dimensions'
        else:
            detail_assets={a['id']:a['name'] for a in p['assets'] if a['role'] in ('detail','component')}
            feature_options=['none']+list(detail_assets)
            st.write('Enter one to three approved features. Additional photographs are optional.')
            with st.form(f'feature_form_{pid}'):
                rows=[]
                for i in range(3):
                    r=p['features'][i] if i<len(p['features']) else dict(text='',asset_id='none')
                    text=st.text_area(f'Feature {i+1}',r['text'],key=f'feature_text_{pid}_{i}',max_chars=240,placeholder='For example: Three removable baskets (only if verified).')
                    old=r.get('asset_id') or 'none'
                    detail=st.selectbox(f'Optional detail photo {i+1}',feature_options,index=feature_options.index(old) if old in feature_options else 0,format_func=lambda x:'No detail photograph' if x=='none' else detail_assets[x],key=f'feature_photo_{pid}_{i}')
                    if text.strip():rows.append(dict(text=text.strip(),asset_id=detail))
                approved=st.checkbox('These feature descriptions are accurate and approved',key=f'feature_approved_{pid}')
                submitted=st.form_submit_button('Create feature image',type='primary')
            if submitted:
                try:
                    if not rows:raise ValueError('Enter at least one feature in the text boxes above.')
                    if not approved:raise ValueError('Tick the feature approval checkbox, then click Create feature image.')
                    im,report=render.features(p,aid,rows)
                    p['features']=rows;core.save(p)
                    core.add_output(p,im,'features',report,dict(asset_id=aid,features=rows))
                    st.success('Feature image created. Preview and download it below.')
                except Exception as e:st.error(f'Feature image could not be created: {e}')
            output_kind='features'
        latest=next((o for o in reversed(p['outputs']) if o['kind']==output_kind),None)
        if latest:
            st.markdown('**Latest saved image**')
            st.caption('This preview remains visible after other clicks. Create a new image to apply changed inputs.')
            st.image(str(core.path(p,latest['file'])),width=500)
            st.download_button('Download this infographic',core.path(p,latest['file']).read_bytes(),latest['file'].split('/')[-1],'image/png',key=f'inline_download_{pid}_{output_kind}')

with lifestyle:
    st.subheader('Generate a lifestyle image from your product photograph')
    mode=st.radio('Generation method',['Public image-editing API','GPU notebook fallback'],horizontal=True,key=f'backend_{pid}')
    if mode=='Public image-editing API':
        st.caption('Official Qwen Image Edit Space · limited shared GPU access · no paid API fallback')
        st.link_button('Open the provider Space','https://huggingface.co/spaces/Qwen/Qwen-Image-Edit')
        token=st.text_input('Hugging Face token (optional; may be needed for account quota)',type='password',key='hf_session_token',help='Use your own account token. It is not saved to project files or exported. Never paste it in chat or GitHub.')
        if st.button('Check API connection'):
            try:
                with st.spinner('Checking public endpoint…'):message=space_api.check_endpoint(token.strip())
                st.success(message)
            except space_api.SpaceError as e:st.error(str(e))
        aid=choose_asset('Product photograph','api_source',('main','cutout'))
        style=st.selectbox('Lifestyle image type',list(space_api.STYLES),key=f'style_{pid}')
        scene=st.text_area('Describe the setting and activity',p['prompt'],placeholder='A kitchen basket holding fruit on a marble counter beside a sunlit window.',key=f'api_scene_{pid}')
        seed=st.number_input('Generation seed',0,2**31-1,42,key=f'api_seed_{pid}')
        consent=st.checkbox('Send this product photo and prompt to the public Hugging Face Space',key=f'api_consent_{pid}')
        st.caption('This model edits the image; it may change product details. Review the result. Output size is controlled by the provider, not the infographic settings.')
        if st.button('Generate lifestyle image',type='primary',disabled=not aid):
            try:
                if not consent:raise ValueError('Confirm sending the photograph to the provider before generating.')
                prompt=space_api.build_prompt(style,scene,p['preservation'])
                p['prompt']=scene;core.save(p)
                source=core.path(p,core.asset_by_id(p,aid)['file'])
                with st.spinner('Waiting for the shared GPU and generating (up to four minutes)…'):
                    image,metadata=space_api.generate(source,prompt,int(seed),token.strip())
                report=[dict(rule='visual_quality',status='not_evaluated',reason='Image generation succeeded; automated judging was not run. Check product identity and realism before use.')]
                metadata.update(asset_id=aid,style=style)
                core.add_output(p,image,'lifestyle',report,metadata)
                st.success('Lifestyle image saved. Download below or in Review & download.')
            except (ValueError,space_api.SpaceError) as e:st.error(str(e))
        latest=next((o for o in reversed(p['outputs']) if o['kind']=='lifestyle'),None)
        if latest:
            st.image(str(core.path(p,latest['file'])),width=550,caption='Latest saved lifestyle output — inspect product fidelity')
            st.download_button('Download lifestyle PNG',core.path(p,latest['file']).read_bytes(),latest['file'].split('/')[-1],'image/png',key=f'api_download_{pid}')
    else:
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
