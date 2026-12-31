"""Stdio MCP adapter. Only approved text crosses the one-run local pipe."""
import json
import os
import sys
from multiprocessing.connection import Client

TOOL = dict(name='consult_local', description=(
    'Ask one local specialist a question about the private material held by the user. '
    'The user reviews each answer. Declined results are unavailable.'),
    inputSchema=dict(type='object', properties=dict(role=dict(type='string',
        enum=['Analyst','Developer','Reviewer']), question=dict(type='string', maxLength=3000)),
        required=['role','question'], additionalProperties=False))


def consult(args):
    with Client(('127.0.0.1',int(os.environ['EPHEMERA_PORT'])), family='AF_INET',
                authkey=bytes.fromhex(os.environ['EPHEMERA_KEY'])) as client:
        client.send_bytes(json.dumps(args).encode())
        return client.recv_bytes(100000).decode()


def dispatch(req, call=consult):
    if 'id' not in req:
        return
    reply = dict(jsonrpc='2.0',id=req['id'])
    method = req.get('method')
    p = req.get('params') or {}
    if method == 'initialize':
        result = dict(protocolVersion=p.get('protocolVersion','2025-06-18'),
            capabilities=dict(tools={}),serverInfo=dict(name='ephemera',version='0.5.0'))
    elif method == 'ping':
        result = {}
    elif method == 'tools/list':
        result = dict(tools=[TOOL])
    elif method == 'tools/call' and p.get('name') == TOOL['name']:
        try:
            text = call(p['arguments'])
        except Exception:
            text = ''
        result = dict(content=[dict(type='text',text=text or 'No result shared.')],isError=not bool(text))
    else:
        return dict(reply,error=dict(code=-32601,message='Unknown method'))
    return dict(reply,result=result)


if __name__ == '__main__':
    for line in sys.stdin.buffer:
        try:
            answer = dispatch(json.loads(line))
        except (ValueError,TypeError,AttributeError):
            continue
        if answer:
            print(json.dumps(answer),flush=True)

