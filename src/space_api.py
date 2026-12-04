"""Optional reference-image editing through the official public Qwen Space.

No paid provider fallback. Quotas and service availability are controlled by HF.
"""
import inspect
import tempfile
from pathlib import Path
from concurrent.futures import TimeoutError
from .core import open_image

SPACE='Qwen/Qwen-Image-Edit'
API='/infer'
STYLES={
    'Product in its environment':'Place the supplied product in a realistic everyday setting appropriate to its use.',
    'Product in use':'Show the supplied product being used with suitable props. Preserve its structure.',
    'Styled editorial scene':'Create a styled product photograph with coordinated props and a clean composition.',
    'Seasonal scene':'Create a seasonal lifestyle setting around the supplied product.',
}

class SpaceError(RuntimeError):pass

def build_prompt(style,scene,preservation):
    if style not in STYLES:raise ValueError('Choose a supported lifestyle type')
    if not scene.strip():raise ValueError('Describe the setting or activity you want.')
    return (STYLES[style]+' '+scene.strip()+
            ' Preserve the identity, shape, colour, proportions, logos and visible construction of the supplied product. '
            'Create believable scale, support, contact shadows and lighting. Do not add duplicate products or text overlays. '
            +'Required unchanged details: '+(preservation.strip() or 'All visible product details.') )

def connect(token=None,download_files=False):
    from gradio_client import Client
    options=dict(verbose=False,download_files=download_files,httpx_kwargs={'timeout':30.0},analytics_enabled=False)
    # Supports the renamed auth parameter across gradio_client releases.
    key='token' if 'token' in inspect.signature(Client).parameters else 'hf_token'
    options[key]=token or None
    return Client(SPACE,**options)

def friendly_error(error):
    message=str(error).lower()
    if any(word in message for word in ('quota','exceeded','429','zerogpu','zero gpu','daily limit','gpu duration','maximum allowed')):
        return 'Hugging Face declined the GPU request because of quota or access limits. Sign in with your own HF token if needed, check the Space in your browser, and wait for quota reset. No paid service was used.'
    if any(word in message for word in ('401','403','unauthorized','forbidden','authentication')):
        return 'The Space requires authentication or declined access. Use your own Hugging Face token locally and check access to the Space. Do not share the token in chat or GitHub.'
    if 'timeout' in message or 'timed out' in message:
        return 'The Space did not respond within the time limit. It may be queued or busy. Check its browser page before retrying; the remote job may have used quota.'
    return 'The public Space could not complete the request. It may be unavailable or its API may have changed. Check the Space in your browser. Your inputs are saved; no image was fabricated.'

def check_endpoint(token=None):
    try:
        client=connect(token)
        info=client.view_api(return_format='dict',print_info=False)
        endpoint=info.get('named_endpoints',{}).get(API)
        required={'image','prompt','seed','randomize_seed','true_guidance_scale','num_inference_steps','rewrite_prompt'}
        if not endpoint or not required.issubset({p.get('parameter_name') for p in endpoint['parameters']}):
            raise SpaceError('The Space API has changed. Do not submit until the integration is updated.')
        return 'Connected: reference image and prompt endpoint found. This does not verify remaining GPU quota or successful generation.'
    except SpaceError:raise
    except Exception as e:raise SpaceError(friendly_error(e)) from None

def generate(source,prompt,seed=42,token=None,timeout=240):
    from gradio_client import handle_file
    with tempfile.TemporaryDirectory(prefix='product_studio_') as folder:
        client=None;job=None
        try:
            client=connect(token,download_files=folder)
            job=client.submit(image=handle_file(str(Path(source).resolve())),prompt=prompt,seed=int(seed),
                              randomize_seed=False,true_guidance_scale=4.0,num_inference_steps=30,
                              rewrite_prompt=False,api_name=API)
            result=job.result(timeout=timeout)
            value=result[0] if isinstance(result,(list,tuple)) else result
            file=value.get('path') if isinstance(value,dict) else value
            if not isinstance(file,str):raise SpaceError('The Space returned no downloadable image.')
            target=Path(file).resolve()
            if not target.is_relative_to(Path(folder).resolve()) or not target.is_file():
                raise SpaceError('The Space did not return a locally downloaded image.')
            image=open_image(target.read_bytes())
            return image,dict(provider=SPACE,api=API,seed=int(seed),prompt=prompt,steps=30,product_restored=False)
        except TimeoutError:
            if job:
                try:job.cancel()
                except Exception:pass
            raise SpaceError(friendly_error(RuntimeError('timed out'))) from None
        except SpaceError:raise
        except Exception as e:raise SpaceError(friendly_error(e)) from None
