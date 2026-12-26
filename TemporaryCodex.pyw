# Windows desktop launcher. Requires Python 3.10+ with Tk and the Codex desktop app.
# Temporary thread only. Commands, logs and service activity can outlive a session.
import os, sys, json, subprocess as sp, threading, queue, tempfile
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext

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

class Session:
    def __init__(self, folder, edit=False):
        self.edit=edit
        self.folder=str(Path(folder).resolve())
        self.p=sp.Popen([binary(),'app-server','-c','memories.use_memories=false',
            '-c','memories.generate_memories=false','-c','history.persistence="none"'],
            cwd=self.folder, stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.DEVNULL,
            creationflags=sp.CREATE_NO_WINDOW,encoding="utf-8")
        self.n=0
        self.q=queue.Queue()
        threading.Thread(target=self.reader,daemon=True).start()
    def reader(self):
        try:
            for line in self.p.stdout:
                self.q.put(json.loads(line))
        finally: self.q.put(None)
    def close(self):
        if self.p.poll() is None:
            self.p.stdin.close()
            try: self.p.wait(0.75)
            except sp.TimeoutExpired: self.p.terminate()
            self.p.wait(4)
    def send(self,**msg):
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
    def start(self):
        self.rpc('initialize',clientInfo=dict(name='temporary_codex',version='1.0.0'))
        self.send(method='initialized')
        r=self.rpc('thread/start',cwd=self.folder,ephemeral=True,approvalPolicy='never',
            sandbox='workspace-write' if self.edit else 'read-only')
        t=r['thread']
        if t.get('ephemeral') is not True or t.get('path'):
            raise RuntimeError('Temporary mode could not be verified. No prompt sent.')
        if r['sandbox']['type']!=('workspaceWrite' if self.edit else 'readOnly') or r['approvalPolicy']!='never':
            raise RuntimeError('Codex did not grant the selected mode. Reopen and try read-only. No prompt sent.')
        self.id=t['id']
        return r['model']
    def turn(self,prompt):
        account=self.rpc('account/read',refreshToken=False)
        if account and account.get('requiresOpenaiAuth') and not account.get('account'):
            raise RuntimeError('Sign into Codex in the desktop app, then reopen this launcher.')
        self.rpc('turn/start',threadId=self.id,input=[dict(type='text',text=prompt,text_elements=[])])
        while True:
            m=self.next(900)
            p=m.get('params',{})
            if p.get('threadId')!=self.id: continue
            if m.get('method')=='item/completed':
                item=p['item']
                if item.get('type')=='agentMessage': yield item['text']
            if m.get('method')=='turn/completed':
                if p['turn']['status']!='completed':
                    raise RuntimeError((p['turn'].get('error') or {}).get('message','Turn interrupted'))
                return

def shortcut():
    try:
        shell(r"""
        $w=New-Object -ComObject WScript.Shell
        $p=Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'Temporary Codex.lnk'
        if(Test-Path -LiteralPath $p){throw 'Existing shortcut'}
        $s=$w.CreateShortcut($p)
        $s.TargetPath=$env:PYW_EXE
        $s.Arguments='-I "'+$env:LAUNCH_FILE+'"'
        $s.WorkingDirectory=Split-Path $env:LAUNCH_FILE
        $s.IconLocation=$env:PYW_EXE+',0'
        $s.Save()
        """,PYW_EXE=str(Path(sys.executable).with_name("pythonw.exe")),LAUNCH_FILE=str(Path(__file__).resolve()))
        messagebox.showinfo("Shortcut created","Keep this launcher in its current folder.")
    except Exception:
        messagebox.showerror("Shortcut unavailable","Check desktop permissions or an existing Temporary Codex shortcut.")

class Window:
    def __init__(self,root):
        self.root=root
        root.title('Temporary Codex')
        root.geometry('790x625')
        root.minsize(675,490)
        bg='#12212b'
        root.configure(bg=bg,padx=22,pady=18)
        def row():
            f=tk.Frame(root,bg=bg)
            f.pack(fill='x',pady=5)
            return f
        def label(f,text,size=10,color='#b9ccd5'):
            return tk.Label(f,text=text,bg=bg,fg=color,font=('Segoe UI',size),anchor='w')
        def button(f,text,cmd):
            return tk.Button(f,text=text,command=cmd,bg='#234152',fg='white',relief='flat',
                padx=12,pady=5,font=('Segoe UI',10),cursor='hand2')
        top=row()
        label(top,'Temporary Codex',19,'white').pack(side='left')
        button(top,'Create desktop shortcut',shortcut).pack(side='right')
        bar=row()
        self.choose=button(bar,'Choose folder',self.pick)
        self.choose.pack(side='left')
        self.folder=None
        self.path=label(bar,'  No project selected')
        self.path.pack(side='left',fill='x',expand=True)
        self.edit=tk.BooleanVar()
        self.toggle=tk.Checkbutton(bar,text='Allow edits',variable=self.edit,bg=bg,fg='#ffe2af',
            selectcolor='#233847',activebackground=bg,activeforeground='white',font=('Segoe UI',10))
        self.toggle.pack(side='right')
        label(row(),'No saved Codex thread  /  File changes persist  /  Service and tool logs may remain').pack()
        lower=row()
        lower.pack_forget()
        lower.pack(side='bottom',fill='x')
        self.send=button(lower,'Send',self.submit)
        self.send.configure(bg='#006e65')
        self.send.pack(side='right')
        self.status=label(lower,'Enter to send    ·    Shift+Enter for a new line',10,'#83e3cf')
        self.status.pack(side='left')
        self.box=tk.Text(root,height=4,wrap='word',font=('Segoe UI',11),relief='flat',padx=12,pady=9)
        self.box.pack(side='bottom',fill='x',pady=6)
        self.box.bind('<Return>',self.enter)
        self.log=scrolledtext.ScrolledText(root,bg='#0c161f',fg='#eef4fa',font=('Segoe UI',11),
            relief='flat',wrap='word',padx=15,pady=12,state='disabled')
        self.log.pack(fill='both',expand=True,pady=6)
        self.log.tag_config('name',foreground='#82e3cc',font=('Segoe UI Semibold',10))
        self.note('Start a session','Select a project or leave the folder blank for an empty workspace. Read-only is the default. Close this window to end the session.')
        self.events=queue.Queue()
        self.s=None
        self.tmp=None
        self.closed=False
        self.lock=threading.Lock()
        self.box.focus_set()
        root.protocol('WM_DELETE_WINDOW',self.close)
        root.after(70,self.poll)
    def note(self,name,text):
        self.log.configure(state='normal')
        self.log.insert('end',name+'\n','name')
        self.log.insert('end',text+'\n\n')
        self.log.configure(state='disabled')
        self.log.see('end')
    def pick(self):
        p=filedialog.askdirectory(mustexist=True)
        if p:
            self.folder=p
            self.path.config(text='  '+p)
    def enter(self,e):
        if e.state & 1: return
        self.submit()
        return 'break'
    def submit(self):
        prompt=self.box.get('1.0','end-1c').strip()
        if not prompt or self.send['state']=='disabled': return
        edit=self.edit.get()
        if not self.s:
            if edit and not self.folder:
                messagebox.showinfo('Choose folder','Select a project folder before enabling edits.')
                return
            if edit and not messagebox.askokcancel('Allow persistent edits?',self.folder+'\n\nCodex can run commands and change files without asking again. Only continue with a trusted project.'): return
            if not self.folder:
                self.tmp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
                self.folder=self.tmp.name
        for w in [self.send,self.toggle,self.choose]: w.config(state='disabled')
        self.box.delete('1.0','end')
        self.note('You',prompt)
        self.status.config(text='Working…    Close window to stop')
        threading.Thread(target=self.work,args=(prompt,edit),daemon=True).start()
    def work(self,prompt,edit):
        try:
            if not self.s:
                with self.lock:
                    if self.closed: return
                    self.s=Session(self.folder,edit)
                model=self.s.start()
                self.events.put(('Session verified',model+('  /  Edits allowed' if edit else '  /  Read-only')))
            for answer in self.s.turn(prompt):
                self.events.put(('Codex',answer))
            self.events.put(('done',''))
        except Exception as e:
            self.events.put(('Stopped',str(e) or 'Timed out waiting for Codex.'))
    def poll(self):
        while not self.events.empty():
            k,v=self.events.get()
            if k=='done':
                self.status.config(text='Ready    ·    Shift+Enter for a new line')
                self.send.config(state='normal')
            else:
                self.note(k,v)
                if k=='Stopped':
                    if self.s: self.s.close()
                    self.status.config(text='Reopen to retry. For permission errors, try read-only.')
        self.root.after(70,self.poll)
    def close(self):
        with self.lock:
            self.closed=True
            if self.s: self.s.close()
        if self.tmp: self.tmp.cleanup()
        self.root.destroy()

if __name__=='__main__':
    root=tk.Tk()
    Window(root)
    root.mainloop()
