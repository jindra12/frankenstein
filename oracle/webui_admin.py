"""Local installation/test client for Open WebUI's supported admin APIs."""
import json
from pathlib import Path
import sqlite3
import time
import urllib.request
import uuid

import jwt


def owner_token(root: Path) -> str:
    # Local owner-authorized setup, short expiry, never print or persist the token.
    with sqlite3.connect('file:' + str(root / '.oracle/webui-data/webui.db') + '?mode=ro', uri=True) as db:
        owners = db.execute("select u.id,a.session_stamp,a.active from user u join auth a on a.id=u.id where u.role='admin'").fetchall()
    assert len(owners) == 1, 'Select an owner explicitly before configuring a multi-admin instance'
    assert owners[0][2], 'Owner authentication is disabled'
    now = int(time.time())
    return jwt.encode({'id': owners[0][0], 'session_stamp': owners[0][1],
                       'typ': 'session', 'auth_method': 'password',
                       'iat': now, 'exp': now + 600, 'jti': str(uuid.uuid4())},
                      (root / '.oracle/secrets/webui-secret').read_text().strip(), algorithm='HS256')


def request(root: Path, path: str, data=None):
    assert path.startswith('/api/'), 'Only local WebUI API routes are allowed'
    req = urllib.request.Request('http://127.0.0.1:3000' + path,
                                 data=None if data is None else json.dumps(data).encode(),
                                 headers={'Authorization': 'Bearer ' + owner_token(root),
                                          'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=120) as response:
        return json.load(response)
