# Windows desktop launcher. Requires Python 3.10+ with Tk and the Codex desktop app.
# Temporary thread only. Commands, logs and service activity can outlive a session.
import os, sys, json, subprocess as sp, threading, queue, tempfile
from pathlib import Path


PS = os.environ["SystemRoot"] + r"\System32\WindowsPowerShell\v1.0\powershell.exe"
def shell(code, **env):
    return sp.check_output([PS,'-NoProfile','-NonInteractive','-Command',"$ErrorActionPreference='Stop';"+code],
        env=dict(os.environ,**env), creationflags=sp.CREATE_NO_WINDOW, text=True,stderr=sp.DEVNULL).strip()

def binary():
    candidates = []
    resources = os.environ.get("CODEX_ELECTRON_RESOURCES_PATH")
    if resources:
        candidates.append(Path(resources))
    try:
        folder=shell("(Get-AppxPackage OpenAI.Codex | Select-Object -First 1).InstallLocation")
        if folder: candidates.insert(0,Path(folder)/"app/resources")
    except sp.SubprocessError: pass
    for d in candidates:
        if d.is_absolute() and (d/"codex.exe").is_file(): return d/"codex.exe"
    raise RuntimeError("Cannot locate the Codex desktop installation. Check for updates.")

def toml_value(value):
    if isinstance(value, dict):
        return '{'+','.join(key+'='+toml_value(v) for key,v in value.items())+'}'
    return json.dumps(value,ensure_ascii=False)


class Session:
    def __init__(self, folder, edit=False, overrides=None):
        self.edit=edit
        self.folder=str(Path(folder).resolve())
        args = [binary(), 'app-server', '-c', 'memories.use_memories=false',
                '-c', 'memories.generate_memories=false', '-c', 'history.persistence="none"']
        for key, value in (overrides or {}).items():
            args.extend(['-c', key+'='+toml_value(value)])
        if edit:
            # Prefer the desktop sandbox for this process only, subject to managed policy.
            args.extend(['-c', 'features.prefer_mxc=true'])
        self.p=sp.Popen(args,
            cwd=self.folder, stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.DEVNULL,
            creationflags=sp.CREATE_NO_WINDOW,encoding="utf-8")
        self.n=0
        self.q=queue.Queue()
        self.pending=[]
        self.writing=threading.Lock()
        self.cancel=threading.Event()
        self.active=None
        threading.Thread(target=self.reader,daemon=True).start()
    def reader(self):
        try:
            for line in self.p.stdout:
                self.q.put(json.loads(line))
        finally: self.q.put(None)
    def close(self):
        if self.p.poll() is None:
            try: self.p.stdin.close()
            except (ValueError, OSError): pass
            try: self.p.wait(0.75)
            except sp.TimeoutExpired: self.p.terminate()
            self.p.wait(4)
    def send(self,**msg):
        with self.writing:
            self.p.stdin.write(json.dumps(msg)+'\n')
            self.p.stdin.flush()
    def next(self,timeout=90):
        while True:
            m=self.q.get(timeout=timeout)
            if m is None: raise RuntimeError('Codex stopped. Check desktop sign-in and installation.')
            if 'method' in m and 'id' in m:
                self.send(id=m['id'],error=dict(code=-32601,message='Requests disabled'))
                continue
            return m
    def rpc(self,method,**params):
        self.n+=1
        self.send(method=method,id=self.n,params=params)
        while True:
            m=self.next()
            if m.get('id')==self.n:
                if 'error' in m: raise RuntimeError(m['error']['message'])
                return m['result']
            if method=='turn/start' and 'method' in m: self.pending.append(m)
    def initialize(self):
        self.rpc('initialize',clientInfo=dict(name='ephemera',version='0.5.0'))
        self.send(method='initialized')
    def start(self, initialized=False):
        if not initialized: self.initialize()
        r=self.rpc('thread/start',cwd=self.folder,ephemeral=True,approvalPolicy='never',
            sandbox='workspace-write' if self.edit else 'read-only')
        t=r['thread']
        if t.get('ephemeral') is not True or t.get('path'):
            raise RuntimeError('Temporary mode could not be verified. No prompt sent.')
        requested = 'workspaceWrite' if self.edit else 'readOnly'
        granted = r['sandbox']['type']
        if granted != requested:
            raise RuntimeError(
                f'Codex returned {granted} instead of {requested}. No prompt sent. '
                'Check Windows sandbox setup in Codex, then start a new session.')
        if r['approvalPolicy'] != 'never':
            raise RuntimeError('Unexpected approval policy. No prompt sent.')
        if (self.edit or self.review) and Path(r['cwd']).resolve() != Path(self.folder).resolve():
            raise RuntimeError('Codex selected a different working folder. No prompt sent.')
        self.id=t['id']
        return r['model']
    def models(self):
        result = {}
        cursor = None
        for _ in range(10):
            page = self.rpc('model/list', cursor=cursor, limit=100)
            for model in page['data']:
                if not model.get('hidden'):
                    result[model['model']] = [e['reasoningEffort'] for e in model['supportedReasoningEfforts']]
            cursor = page.get('nextCursor')
            if not cursor:
                break
        return result

    def interrupt(self):
        self.cancel.set()
        active = self.active
        if active:
            self.send(method='turn/interrupt', id='stop-'+active,
                      params=dict(threadId=self.id, turnId=active))

    schema = None
    review = False
    inputs = ()

    def turn(self, prompt, model=None, effort=None, emit=lambda *_: None):
        account = self.rpc('account/read', refreshToken=False)
        if account and account.get('requiresOpenaiAuth') and not account.get('account'):
            raise RuntimeError('Sign into Codex in the desktop app, then start a new session.')
        options = {}
        if model:
            options['model'] = model
        if effort:
            options['effort'] = effort
        if self.cancel.is_set():
            emit('stopped', None)
            return
        if self.schema:
            options['outputSchema'] = self.schema
        if self.review:
            from project import SCHEMA, REVIEW
            options['outputSchema'] = SCHEMA
            prompt += REVIEW
        result = self.rpc('turn/start', threadId=self.id,
                          input=[dict(type='text', text=prompt, text_elements=[]), *self.inputs], **options)
        self.active = result['turn']['id']
        try:
            if self.cancel.is_set():
                self.interrupt()
            while True:
                event = self.pending.pop(0) if self.pending else self.next(900)
                p = event.get('params', {})
                method = event.get('method')
                if method == 'account/rateLimits/updated':
                    emit('limits', p.get('rateLimits', {}))
                if p.get('threadId') != self.id or p.get('turnId', self.active) != self.active:
                    continue
                if method == 'item/agentMessage/delta':
                    if not self.review:
                        emit('delta', p['delta'])
                elif method in ('item/started', 'item/completed') and p['item']['type'] in (
                        'commandExecution', 'fileChange', 'mcpToolCall', 'webSearch', 'dynamicToolCall'):
                    emit('activity', (method, p['item']))
                elif method == 'turn/diff/updated':
                    emit('diff', p['diff'])
                elif method == 'thread/tokenUsage/updated':
                    usage = p['tokenUsage']
                    emit('tokens', usage['total']['totalTokens'])
                    window = usage.get('modelContextWindow')
                    last = (usage.get('last') or {}).get('totalTokens')
                    emit('context', (last, window))
                elif method == 'item/completed' and p['item']['type'] == 'agentMessage':
                    text = p['item']['text']
                    if self.review and p['item'].get('phase') != 'commentary':
                        try:
                            response = json.loads(text)
                            answer, edits = response['answer'], response['edits']
                        except (ValueError, TypeError, KeyError):
                            yield text
                            continue
                        if not (isinstance(answer, str) and isinstance(edits, list)
                                and all(isinstance(edit, dict) and all(isinstance(edit.get(k), str)
                                    for k in ("path", "before", "after")) for edit in edits)):
                            yield "Invalid review response. No edits proposed."
                            continue
                        yield answer
                        if edits:
                            emit('proposals', edits)
                    else:
                        yield text
                elif method == 'turn/completed' and p['turn']['id'] == self.active:
                    turn = p['turn']
                    if turn['status'] == 'interrupted':
                        emit('stopped', None)
                    elif turn['status'] != 'completed':
                        raise RuntimeError((turn.get('error') or {}).get('message', 'Turn failed'))
                    return
        finally:
            self.active = None
