"""Create synthetic, clearly labelled sample data. Not an actual product or AI result."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image,ImageDraw
from src import core,render
p=core.create('DEMO storage bottle')
im=Image.new('RGBA',(500,700));d=ImageDraw.Draw(im)
d.rounded_rectangle((160,30,340,130),20,fill='#203d45')
d.rounded_rectangle((100,120,400,650),70,fill='#2f8d84')
d.rectangle((120,310,380,450),fill='#fff5dc')
d.text((165,350),'DEMO',font=render.font(46),fill='#203d45')
a=core.add_asset(p,core.png(im),'Synthetic demo bottle','cutout')
p['dimensions']=[dict(label='Height',value=20,unit='cm',x1=.86,y1=.25,x2=.86,y2=.78),dict(label='Width',value=8,unit='cm',x1=.25,y1=.88,x2=.75,y2=.88)]
p['features']=[dict(text='Synthetic demonstration product',asset_id='none'),dict(text='Illustrative dimensions only — not a real product',asset_id='none')]
p['prompt']='A clean kitchen counter with softly blurred cabinets and daylight from the left.'
p['preservation']='Preserve the teal body, dark cap and DEMO label.'
core.save(p)
for kind,fn,rows in [('dimensions',render.dimensions,p['dimensions']),('features',render.features,p['features'])]:
    image,report=fn(p,a['id'],rows);core.add_output(p,image,kind,report,dict(synthetic_demo=True))
print('Demo created. Run python -m streamlit run app.py and select DEMO storage bottle.')
