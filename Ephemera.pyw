"""Ephemera | local Windows interface for temporary Codex sessions."""
import struct
import sys
import re
import queue
import tempfile
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

HOME = Path(__file__).resolve().parent
sys.path.insert(0, str(HOME))
from session import Session, shell

BG, PANEL, FIELD = '#000323', '#101831', '#172343'
TEXT, SOFT, CYAN, LILAC = '#edf4ff', '#aec0dd', '#4ce6ff', '#b1a0ff'
DEFAULT = 'Automatic'

def quill_icons():
    """Use the prefiltered PNG frames in the Windows icon at native pixel size."""
    data = (HOME / 'assets/ephemera.ico').read_bytes()
    count = struct.unpack_from('<H', data, 4)[0]
    frames = {}
    for index in range(count):
        width, height, length, offset = struct.unpack_from('<BB6xII', data, 6 + 16 * index)
        if width == height and width in (48, 128):
            frames[width] = tk.PhotoImage(data=data[offset:offset + length], format='png')
    return frames[48], frames[128]


def shortcut():
    try:
        shell(r"""
        $w=New-Object -ComObject WScript.Shell
        $p=Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'Ephemera.lnk'
        if(Test-Path -LiteralPath $p){throw 'Existing shortcut'}
        $s=$w.CreateShortcut($p)
        $s.TargetPath=$env:PYW_EXE
        $s.Arguments='-I "'+$env:LAUNCH_FILE+'"'
        $s.WorkingDirectory=Split-Path $env:LAUNCH_FILE
        $s.IconLocation=(Join-Path $s.WorkingDirectory 'assets\ephemera.ico')+',0'
        $s.Save()
        """,PYW_EXE=str(Path(sys.executable).with_name("pythonw.exe")),LAUNCH_FILE=str(Path(__file__).resolve()))
        messagebox.showinfo("Shortcut created","Keep this launcher in its current folder.")
    except Exception:
        messagebox.showerror("Shortcut unavailable","Check desktop permissions or an existing Ephemera shortcut.")



def format_limits(snapshot):
    parts = []
    for key in ('primary', 'secondary'):
        window = snapshot.get(key) or {}
        if 'usedPercent' not in window:
            continue
        minutes = window.get('windowDurationMins') or 0
        name = (f'{minutes//1440}d' if minutes % 1440 == 0 else
                f'{minutes//60}h' if minutes % 60 == 0 else f'{minutes}m')
        parts.append(f"{name if minutes else key} · {100-window['usedPercent']:g}% left")
    return '   /   '.join(parts)


class Window:
    def __init__(self, root):
        self.root = root
        root.title('Ephemera')
        root.geometry('980x760')
        root.minsize(820, 620)
        root.configure(bg=BG)
        root.iconbitmap(str(HOME/'assets/ephemera.ico'))
        self.logo, self.hero = quill_icons()
        self.generation = 0
        self.probe = None
        self.events = queue.Queue()
        self.session = None
        self.tmp = None
        self.folder = None
        self.busy = False
        self.models = {}
        self.size = 11
        self.edit = tk.BooleanVar()
        self.copy_tags = {}
        self.streaming = False
        self.setup_styles()
        header = self.row(root, BG, 20, 11)
        self.label(header, '', image=self.logo).pack(side='left')
        self.label(header, ' Ephemera', 19, TEXT, bold=True).pack(side='left')
        self.button(header, '+  New session', self.reset, FIELD).pack(side='right')
        self.button(header, 'Shortcut', shortcut, BG).pack(side='right', padx=8)
        self.larger = self.button(header, '+', lambda: self.resize(1), FIELD)
        self.larger.pack(side='right')
        self.size_label = self.label(header, '', 10, TEXT, width=6)
        self.size_label.config(anchor='center')
        self.size_label.pack(side='right', padx=2)
        self.smaller = self.button(header, '\u2212', lambda: self.resize(-1), FIELD)
        self.smaller.pack(side='right')
        self.label(header, 'Chat text', 10).pack(side='right', padx=(0, 8))
        options = self.row(root, PANEL, 18, 10)
        self.pick = self.button(options, 'Choose folder', self.choose, FIELD)
        self.pick.pack(side='left')
        self.path = self.label(options, '  Empty workspace')
        self.path.pack(side='left', fill='x', expand=True)
        self.toggle = tk.Checkbutton(options, text='Allow edits', variable=self.edit,
            bg=PANEL, fg=TEXT, selectcolor=FIELD, activebackground=PANEL,
            activeforeground=CYAN, font=('Segoe UI', 10), command=self.access)
        self.toggle.pack(side='right')
        self.start_home = tk.BooleanVar(value=True)
        self.home_toggle = tk.Checkbutton(options, text='Open picker at home',
            variable=self.start_home, bg=PANEL, fg=TEXT, selectcolor=FIELD,
            activebackground=PANEL, activeforeground=CYAN, font=('Segoe UI', 10))
        self.home_toggle.pack(side='right', padx=(6, 12))
        self.tip_timer = None
        self.home_tip = tk.Label(root, text=(
            'Start in your Windows home folder.\n'
            'Uncheck to let Windows reopen a recent folder.\n'
            'Opening the picker doesn’t select a workspace.'),
            justify='left', font=('Segoe UI', 10), bg=FIELD, fg=TEXT,
            padx=12, pady=9, highlightthickness=1, highlightbackground=CYAN)
        for event in ('<Enter>', '<FocusIn>'):
            self.home_toggle.bind(event, self.schedule_tip)
        for event in ('<Leave>', '<FocusOut>', '<ButtonPress>', '<KeyPress>'):
            self.home_toggle.bind(event, self.hide_tip)
        root.bind('<Unmap>', self.hide_tip, add='+')
        # Give controls priority over long paths at the minimum window width.
        self.path.pack_configure(after=self.home_toggle)
        footer = self.row(root, BG, 21, 9, 'bottom')
        self.status = self.label(footer, 'Starting…', 9, CYAN)
        self.status.pack(side='left')
        self.usage = self.label(footer, '', 9)
        self.usage.pack(side='right')
        self.tokens = self.label(footer, '', 9)
        self.tokens.pack(side='right', padx=10)
        composer = self.row(root, PANEL, 14, 11, 'bottom', 22)
        controls = self.row(composer, PANEL, 0, 0, 'bottom')
        self.model = self.combo(controls, 'Model', 23, self.efforts)
        self.effort = self.combo(controls, 'Reasoning', 11)
        self.action = self.button(controls, 'Send  ↑', self.submit, CYAN)
        self.action.pack(side='right')
        self.box = tk.Text(composer, height=3, wrap='word', font=('Segoe UI', 12),
            borderwidth=0, highlightthickness=0, bg=PANEL, fg=TEXT,
            insertbackground=CYAN, selectbackground='#30487b', undo=False)
        self.box.pack(fill='x', pady=(0, 10))
        self.box.bind('<Return>', self.enter)
        root.bind('<Control-n>', lambda e: self.reset())
        root.bind('<Escape>', lambda e: self.stop())
        self.notice = self.label(root, '', 9)
        self.notice.pack(side='bottom', pady=7)
        self.access()
        self.body = tk.Frame(root, bg=BG)
        self.body.pack(fill='both', expand=True, padx=22)
        self.log = tk.Text(self.body, bg=BG, fg=TEXT, wrap='word', padx=20, pady=8,
            borderwidth=0, highlightthickness=0, selectbackground='#374568', state='disabled')
        scroll = ttk.Scrollbar(self.body, command=self.log.yview)
        scroll.pack(side='right', fill='y')
        self.log.config(yscrollcommand=scroll.set)
        self.log.pack(fill='both', expand=True)
        self.resize(0)
        self.welcome = tk.Frame(self.body, bg=BG)
        self.label(self.welcome, '', image=self.hero).pack()
        self.label(self.welcome, 'Start a temporary session', 18, TEXT, bold=True).pack(pady=4)
        self.label(self.welcome, 'Choose a project or ask a question in an empty workspace.', 11).pack()
        self.label(self.welcome, 'Enter to send    ·    Shift + Enter for a new line', 10, LILAC).pack(pady=9)
        self.welcome.place(relx=.5, rely=.5, anchor='center')
        self.box.focus_set()
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.timer = root.after(60, self.poll)
        self.discover()

    def setup_styles(self):
        style = ttk.Style(self.root)
        style.theme_use('clam')
        style.configure('TCombobox', foreground=TEXT, background=FIELD, arrowcolor=CYAN,
                        bordercolor=FIELD, padding=5, fieldbackground=FIELD)
        style.map('TCombobox', fieldbackground=[('readonly', FIELD)],
                  selectbackground=[('readonly', FIELD)], selectforeground=[('readonly', TEXT)])
        self.root.option_add('*TCombobox*Listbox.background', FIELD)
        self.root.option_add('*TCombobox*Listbox.foreground', TEXT)

    def row(self, parent, color, x, y, side='top', margin=0):
        frame = tk.Frame(parent, bg=color, padx=x, pady=y)
        frame.pack(side=side, fill='x', padx=margin)
        return frame

    def label(self, parent, text, size=10, color=SOFT, bold=False, **options):
        return tk.Label(parent, text=text, bg=parent['bg'], fg=color, anchor='w',
                        font=('Segoe UI Semibold' if bold else 'Segoe UI', size), **options)

    def button(self, parent, text, cmd, color):
        return tk.Button(parent, text=text, command=cmd, bg=color,
                         fg=BG if color == CYAN else TEXT, activebackground=LILAC,
                         activeforeground=BG, relief='flat', bd=0, padx=12, pady=7,
                         font=('Segoe UI Semibold', 10), cursor='hand2')

    def combo(self, parent, title, width, handler=None):
        self.label(parent, title, 9).pack(side='left', padx=(0, 6))
        widget = ttk.Combobox(parent, values=[DEFAULT], state='readonly', width=width)
        widget.current(0)
        widget.pack(side='left', padx=(0, 14))
        if handler:
            widget.bind('<<ComboboxSelected>>', handler)
        return widget

    def resize(self, step):
        self.size = min(18, max(9, self.size + step))
        self.size_label.config(text=f'{self.size} pt')
        self.smaller.config(state='disabled' if self.size == 9 else 'normal')
        self.larger.config(state='disabled' if self.size == 18 else 'normal')
        self.log.config(font=('Segoe UI', self.size), spacing1=2, spacing3=3)
        for name, family, offset, color in [
            ('You','Segoe UI Semibold',-1,LILAC), ('Assistant','Segoe UI Semibold',-1,CYAN),
            ('Notice','Segoe UI Semibold',-1,'#ffcf93'), ('bold','Segoe UI Semibold',0,TEXT),
            ('title','Segoe UI Semibold',2,TEXT), ('code','Consolas',0,'#bce8ff')]:
            self.log.tag_config(name, font=(family, self.size+offset), foreground=color)
        self.log.tag_config('code', background=PANEL)
        self.log.tag_config('keyword', foreground=LILAC)
        self.log.tag_config('literal', foreground='#8fe5c0')

    def access(self):
        mode = 'Edits persist' if self.edit.get() else 'Read-only'
        self.notice.config(text=mode+'    ·    No saved thread    ·    Online requests and tool logs may persist',
                           fg='#ffcf93' if self.edit.get() else SOFT)

    def schedule_tip(self, event=None):
        self.hide_tip()
        self.tip_timer = self.root.after(450, self.show_tip)

    def show_tip(self):
        self.tip_timer = None
        widget = self.home_toggle
        right_edge = widget.winfo_rootx() - self.root.winfo_rootx() + widget.winfo_width()
        self.home_tip.config(wraplength=max(200, right_edge - 46))
        self.home_tip.place(in_=widget, relx=1, rely=1, y=6, anchor='ne')
        self.home_tip.lift()

    def hide_tip(self, event=None):
        if event is not None and event.type == tk.EventType.Unmap and event.widget != self.root:
            return
        if self.tip_timer is not None:
            self.root.after_cancel(self.tip_timer)
            self.tip_timer = None
        self.home_tip.place_forget()

    def choose(self):
        self.hide_tip()
        options = dict(parent=self.root, mustexist=True)
        if self.start_home.get():
            options['initialdir'] = str(Path.home())
        folder = filedialog.askdirectory(**options)
        if folder:
            self.folder = folder
            self.path.config(text='  '+(folder if len(folder)<57 else '…'+folder[-54:]))

    def efforts(self, event=None):
        self.effort.config(values=[DEFAULT]+self.models.get(self.model.get(), []))
        self.effort.current(0)

    def discover(self):
        generation = self.generation
        def load():
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
                server = None
                try:
                    server = Session(folder)
                    self.probe = server
                    if generation != self.generation:
                        return
                    server.initialize()
                    models = server.models()
                    self.events.put((generation, 'models', models))
                    limits = server.rpc('account/rateLimits/read')
                    self.events.put((generation, 'limits', limits.get('rateLimits', {})))
                except Exception:
                    self.events.put((generation, 'offline', None))
                finally:
                    if server and self.probe is server:
                        self.probe = None
                        server.close()
        threading.Thread(target=load, daemon=True).start()

    def markdown(self, text):
        log = self.log
        for index, block in enumerate(re.split(r'^```[^\n]*\n?',text,flags=re.M)):
            if index % 2:
                tag = 'copy'+str(len(self.copy_tags))
                log.insert('end', 'Copy code\n', tag)
                log.tag_config(tag, foreground=CYAN, underline=True)
                def copy(event, code=block):
                    self.root.clipboard_clear()
                    self.root.clipboard_append(code)
                    self.status.config(text='Copied code')
                self.copy_tags[tag] = log.tag_bind(tag, '<Button-1>', copy)
                parts = re.split(r"""("[^"\n]*"|'[^'\n]*'|\b(?:class|def|from|import|return|if|else|for|in|while|try|except|function|const|let|var|async|await|true|false|None|True|False)\b)""",block)
                for i, part in enumerate(parts):
                    tags = ('code',) if i%2==0 else ('code','literal' if part.startswith(("'",'"')) else 'keyword')
                    log.insert('end', part, tags)
                log.insert('end', '\n')
                continue
            for line in block.splitlines(True):
                if re.match(r'^#{1,6} ',line):
                    log.insert('end',line.lstrip('# '),'title')
                    continue
                for piece in re.split(r'(\*\*[^*\n]+\*\*|`[^`\n]+`)',line):
                    if piece.startswith('**') and piece.endswith('**'):
                        log.insert('end',piece[2:-2],'bold')
                    elif piece.startswith('`') and piece.endswith('`'):
                        log.insert('end',piece[1:-1],'code')
                    else:
                        log.insert('end',piece)

    def note(self, name, text, delta=False):
        self.welcome.place_forget()
        log = self.log
        follow = log.yview()[1] > .97 or name == 'You'
        log.config(state='normal')
        if self.streaming and name == 'Assistant':
            if not delta:
                log.delete('partial','end-1c')
        else:
            log.insert('end', name+'\n', name)
            log.mark_set('partial','end-1c')
            log.mark_gravity('partial','left')
        if delta or name != 'Assistant':
            log.insert('end', text)
        else:
            self.markdown(text)
        self.streaming = delta
        if not delta:
            log.insert('end','\n\n')
        if follow:
            log.see('end')
        log.config(state='disabled')

    def enter(self, event):
        if event.state & 1:
            return
        self.submit()
        return 'break'

    def submit(self):
        prompt = self.box.get('1.0','end-1c').strip()
        if self.busy or not prompt or self.action['state']=='disabled':
            return
        edit = self.edit.get()
        if not self.session:
            if edit and not self.folder:
                messagebox.showinfo('Choose a folder','Select a trusted project before enabling edits.')
                return
            if edit and not messagebox.askokcancel('Allow persistent edits?',
                    self.folder+'\n\nCodex can run commands and change files without further prompts. Continue?'):
                return
            if not self.folder:
                self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
            try:
                self.session = Session(self.folder or self.tmp.name, edit)
            except Exception as error:
                self.note('Notice',str(error))
                if self.tmp:
                    self.tmp.cleanup()
                    self.tmp = None
                return
        server = self.session
        server.cancel.clear()
        gen = self.generation
        model, effort = [None if c.get()==DEFAULT else c.get() for c in (self.model,self.effort)]
        self.busy = True
        for widget in (self.pick, self.toggle, self.home_toggle, self.model, self.effort):
            widget.config(state='disabled')
        self.box.delete('1.0','end')
        self.note('You',prompt)
        self.status.config(text='Working…')
        self.action.config(text='Stop  ■',bg='#ffbcae',command=self.stop)
        def emit(kind, value):
            self.events.put((gen, kind, value))
        def work():
            try:
                if not hasattr(server, 'id'):
                    emit('verified', server.start())
                for reply in server.turn(prompt, model, effort, emit):
                    emit('message', reply)
                emit('done', None)
            except Exception as exc:
                emit('error', str(exc) or 'Timed out waiting for Codex.')
        threading.Thread(target=work, daemon=True).start()

    def stop(self):
        if self.session and self.busy and not self.session.cancel.is_set():
            self.action.config(state='disabled')
            self.status.config(text='Stopping…')
            try:
                self.session.interrupt()
            except (OSError, ValueError):
                self.status.config(text='Connection lost. Start a new session.')

    def poll(self):
        for _ in range(200):
            try:
                gen, kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            if gen != self.generation:
                continue
            if kind == 'models':
                self.models = value
                self.model.config(values=[DEFAULT]+list(value))
                if not self.session:
                    self.status.config(text='Ready')
            elif kind == 'offline' and not self.models and not self.session:
                self.status.config(text='Model list unavailable · using default')
            elif kind == 'limits':
                self.usage.config(text=format_limits(value))
            elif kind == 'tokens':
                self.tokens.config(text=f'{value:,} tokens')
            elif kind == 'verified':
                self.status.config(text='Temporary session verified · '+value)
            elif kind == 'delta':
                self.note('Assistant', value, True)
            elif kind == 'message':
                self.note('Assistant', value)
            elif kind in ('done','error'):
                if self.streaming:
                    self.streaming = False
                    self.log.config(state='normal')
                    self.log.insert('end','\n\n')
                    self.log.config(state='disabled')
                self.busy = False
                self.action.config(text='Send  ↑',command=self.submit,bg=CYAN,state='normal')
                for widget in (self.model,self.effort):
                    widget.config(state='readonly')
                if kind=='error':
                    self.note('Notice',value)
                    self.status.config(text='Start a new session to retry')
                    self.action.config(state='disabled')
                    self.session.close()
                else:
                    self.status.config(text='Stopped' if self.session.cancel.is_set() else 'Ready · Temporary session')
        self.timer = self.root.after(45,self.poll)

    def release(self):
        self.generation += 1
        if self.probe:
            probe, self.probe = self.probe, None
            probe.close()
        if self.session:
            self.session.close()
            self.session = None
        if self.tmp:
            self.tmp.cleanup()
            self.tmp = None

    def reset(self):
        self.hide_tip()
        if (self.session or self.box.get('1.0','end-1c').strip()) and not messagebox.askokcancel(
                'New session', 'End the current session and clear the chat and draft? File changes will remain.'):
            return
        self.release()
        self.busy = self.streaming = False
        self.folder = None
        self.path.config(text='  Empty workspace')
        self.edit.set(False)
        self.access()
        self.log.config(state='normal')
        self.log.delete('1.0','end')
        for tag in self.copy_tags:
            self.log.tag_unbind(tag, '<Button-1>', self.copy_tags[tag])
            self.log.tag_delete(tag)
        self.copy_tags.clear()
        self.log.config(state='disabled')
        self.box.delete('1.0','end')
        self.welcome.place(relx=.5,rely=.5,anchor='center')
        self.action.config(text='Send  ↑',command=self.submit,bg=CYAN,state='normal')
        self.pick.config(state='normal')
        self.home_toggle.config(state='normal')
        self.toggle.config(state='normal')
        self.model.config(state='readonly')
        self.effort.config(state='readonly')
        self.tokens.config(text='')
        self.status.config(text='Ready')
        self.box.focus_set()
        if not self.models:
            self.discover()

    def close(self):
        self.hide_tip()
        self.release()
        self.root.after_cancel(self.timer)
        self.root.destroy()


if __name__ == '__main__':
    root = tk.Tk()
    Window(root)
    root.mainloop()
