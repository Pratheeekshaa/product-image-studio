from src import space_api
import pytest

def test_prompt_preserves_product_and_scene():
    s=space_api.build_prompt('Product in use','Kitchen counter with fruit','Three tiers')
    assert 'Kitchen counter with fruit' in s and 'Three tiers' in s and 'identity' in s

def test_empty_prompt_rejected():
    with pytest.raises(ValueError):space_api.build_prompt('Product in use','  ','')

def test_remote_errors_do_not_leak_token():
    for text in ('GPU duration 240s larger than maximum allowed hf_SECRET','401 hf_SECRET','Unknown error hf_SECRET'):
        message=space_api.friendly_error(RuntimeError(text))
        assert 'hf_SECRET' not in message
    assert 'quota' in space_api.friendly_error(RuntimeError('GPU duration larger than maximum allowed'))
