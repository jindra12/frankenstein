"""Run inside the pinned WebUI container; never reads an owner's document."""
import asyncio
import inspect
import json
from types import SimpleNamespace
from open_webui.tools.builtin import _view_file_content, view_file

async def main():
    default=inspect.signature(view_file).parameters['max_chars'].default
    assert default==50000,default
    text='BEGIN_CANARY\n'+('Ordinary chapter text.\n'*1400)+'END_CANARY'
    assert 26000<len(text)<50000
    file=SimpleNamespace(id='oracle-synthetic-integrity-check',filename='synthetic.md',data={'content':text},created_at=0,updated_at=0)
    result=json.loads(await _view_file_content(file,0,default,False,None,None))
    assert result['content']==text and not result.get('truncated',False)
    file.data['content']=text*4
    paged=json.loads(await _view_file_content(file,0,default,False,None,None))
    assert paged['truncated'] and paged['next_offset']==default
    assert paged['total_chars']==len(text)*4
    print(json.dumps({'passed':True,'whole_document_characters':len(text),'default_page_characters':default,'oversize_document_pagination_verified':True}))
asyncio.run(main())
