#!/usr/bin/env python3
"""Verify actual public search results from the locally hosted SearXNG API."""
import json
from pathlib import Path
import time
import urllib.parse
import urllib.request
root=Path(__file__).resolve().parents[1]
query=urllib.parse.urlencode({'q':'SearXNG official GitHub repository','format':'json'})
start=time.monotonic()
with urllib.request.urlopen('http://127.0.0.1:8888/search?'+query,timeout=60) as response:data=json.load(response)
results=data.get('results',[])
assert results,'SearXNG returned no results; inspect upstream engine failures before enabling chat search'
assert any(r.get('url','').startswith('https://') for r in results)
report={'passed':True,'query':'SearXNG official GitHub repository','result_count':len(results),'seconds':time.monotonic()-start,'top_urls':[r['url'] for r in results[:5]],'unresponsive_engines':data.get('unresponsive_engines',[]),'scope':'Actual search API; WebUI tool discovery/execution must also be verified'}
(root/'.oracle/benchmarks/search-functional.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
