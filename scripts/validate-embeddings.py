#!/usr/bin/env python3
"""Exercise pooled HTTP rejection, Unicode indexing batches and dense retrieval."""
import concurrent.futures
import http.client
import json
import math
from pathlib import Path
import time

ROOT=Path(__file__).resolve().parents[1]
key=(ROOT/'.oracle/secrets/oracle-api-key').read_text().strip()
headers={'Content-Type':'application/json','Authorization':'Bearer '+key}
connection=http.client.HTTPConnection('127.0.0.1',10110,timeout=180)
# An unread rejected POST must never corrupt the following pooled request.
connection.request('POST','/v1/embeddings',body=json.dumps({'input':['rejected body '*1000],'model':'oracle-embedding'}),headers={'Content-Type':'application/json','Authorization':'Bearer invalid'})
response=connection.getresponse();assert response.status==401;response.read()
connection.request('POST','/unsupported',body='{"not":"a route"}',headers=headers)
response=connection.getresponse();assert response.status==404;response.read()
texts=['How can I save my document?','Use the editor Save command to write the document to disk.','The Moon orbits the Earth.','Jak uložím dokument?']
start=time.monotonic()
connection.request('POST','/v1/embeddings',body=json.dumps({'model':'oracle-embedding','input':texts}),headers=headers)
response=connection.getresponse();assert response.status==200,response.status
data=json.loads(response.read());connection.close()
vectors=[x['embedding'] for x in data['data']]
assert len(vectors)==4 and all(len(v)==1024 and all(math.isfinite(x) for x in v) for v in vectors)
def cosine(a,b):return sum(x*y for x,y in zip(a,b))/math.sqrt(sum(x*x for x in a)*sum(y*y for y in b))
scores={'relevant':cosine(vectors[0],vectors[1]),'irrelevant':cosine(vectors[0],vectors[2]),'czech_relevant':cosine(vectors[3],vectors[1]),'czech_irrelevant':cosine(vectors[3],vectors[2])}
assert scores['relevant']>scores['irrelevant'] and scores['czech_relevant']>scores['czech_irrelevant']
def chunk(index):
    text=f'# Document {index}\n\nPeter’s red hair contrasted with the moss-green landscape.\n\n„Ulož dokument,“ řekla Petra.\n'+('Ordinary Markdown document text. '*20)
    conn=http.client.HTTPConnection('127.0.0.1',10110,timeout=180)
    conn.request('POST','/v1/embeddings',body=json.dumps({'model':'oracle-embedding','input':[text]}),headers=headers)
    response=conn.getresponse();assert response.status==200,response.status
    result=json.loads(response.read());conn.close();assert len(result['data'][0]['embedding'])==1024
    return True
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:assert all(pool.map(chunk,range(20)))
result={'passed':True,'model':'bge-m3-q8','dimensions':1024,'rejected_pooled_requests_recovered':True,'unicode_markdown_chunks':20,'concurrent_requests':2,'seconds':time.monotonic()-start,'cosine_scores':scores,'scope':'Authenticated gateway indexing path; owner WebUI upload confirmation tracked separately'}
(ROOT/'.oracle/benchmarks/embeddings-functional.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
