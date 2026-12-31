"""Session-only controls for local teams and individually reviewed cloud reports."""
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from team import Team, ROLES
from project_ui import BG, FIELD, TEXT, CYAN

AMBER = '#ffcf93'


def box(parent, height, content=''):
    frame = tk.Frame(parent,bg=BG)
    frame.pack(fill='both',expand=True,pady=4)
    area = tk.Text(frame,wrap='word',height=height,width=36,font=('Segoe UI',10),
                   bg=FIELD,fg=TEXT,insertbackground=CYAN,relief='flat',padx=8,pady=6)
    scroll = ttk.Scrollbar(frame,command=area.yview)
    scroll.pack(side='right',fill='y')
    area.config(yscrollcommand=scroll.set)
    area.pack(fill='both',expand=True)
    area.insert('end',content)
    return area


class TeamPanel:
    def __init__(self, app):
        self.app = app
        self.job = self.review = None
        self.app.team_panel = self
        self.controls = {}
        self.reports = {}
        self.failed = False
        win = self.win = app.panel('Team')
        win.geometry('960x720')
        win.minsize(760,620)
        win.protocol('WM_DELETE_WINDOW',self.close)
        win.bind('<Escape>',lambda e:self.close())
        win.grab_set()
        top = app.row(win,BG,14,7)
        self.mode = ttk.Combobox(top,state='readonly',width=15,
                values=['Pipeline',*ROLES,'Hybrid','Hybrid MCP'])
        self.mode.current(0)
        self.mode.pack(side='left')
        self.mode.bind('<<ComboboxSelected>>',self.description)
        self.info = app.label(top,'',10,CYAN)
        self.info.pack(side='left',padx=8)
        self.run_button = app.button(top,'Run team',self.run,CYAN)
        self.run_button.pack(side='right')
        self.stop_button = app.button(top,'Stop',self.stop,FIELD)
        self.stop_button.pack(side='right',padx=6)
        self.stop_button.config(state='disabled')
        main = tk.PanedWindow(win,bg=BG,sashwidth=8,orient='horizontal')
        main.pack(fill='both',expand=True,padx=14,pady=6)
        left,right = [tk.Frame(main,bg=BG) for _ in range(2)]
        main.add(left,minsize=290,width=365)
        main.add(right,minsize=340)
        app.label(left,'Local assignments',12,TEXT,bold=True).pack(anchor='w')
        for role, instruction in ROLES.items():
            app.label(left,role,10,CYAN).pack(anchor='w')
            model = ttk.Combobox(left,state='readonly',values=app.runtime.names)
            model.set(app.assignments.get(role,(app.model.get(),))[0])
            if model.get() not in app.runtime.names:
                model.current(0)
            model.pack(fill='x')
            instructions = box(left,2,app.assignments.get(role,(None,instruction))[1])
            self.controls[role] = model,instructions
        app.label(left,'Local task · stays on this PC',10,CYAN).pack(anchor='w')
        self.task = box(left,4,app.box.get('1.0','end-1c'))
        app.label(left,f'{len(app.parts)} attached snapshots · No prior chat',9).pack(anchor='w')
        app.label(right,'Agent activity',12,TEXT,bold=True).pack(anchor='w')
        self.status = app.label(right,'Ready · One model at a time',9,CYAN)
        self.status.pack(anchor='w')
        self.tabs = ttk.Notebook(right)
        self.tabs.pack(fill='both',expand=True)
        for name in [*ROLES,'Codex']:
            page = tk.Frame(self.tabs,bg=BG)
            self.tabs.add(page,text=name)
            self.reports[name] = box(page,14)
            self.reports[name].config(state='disabled')
        app.label(right,'Online brief · hybrid modes only',10,AMBER).pack(anchor='w')
        self.brief = box(right,3)
        self.description()
        bottom = app.row(win,BG,14,7)
        app.button(bottom,'Close',self.close,FIELD).pack(side='right')
        app.button(bottom,'Append selected report to local draft',self.append,FIELD).pack(side='left')
        self.timer = win.after(60,self.poll)

    def description(self,event=None):
        hybrid = self.mode.get().startswith('Hybrid')
        self.info.config(text=('Online lead · review every report' if hybrid else
            'Local · Analyst → Developer → Reviewer' if self.mode.get()=='Pipeline' else
            'Local · Run one specialist'),fg=AMBER if hybrid else CYAN)
        if hasattr(self,'brief'):
            self.brief.config(state='normal' if hybrid else 'disabled')

    def close(self):
        if self.job:
            self.stop()
            return
        if any(v.get('1.0','end-1c') for v in self.reports.values()) and not messagebox.askokcancel(
                'Close team?', 'Discard these in-memory reports? Text appended to the draft stays.',parent=self.win):
            return
        self.win.after_cancel(self.timer)
        self.app.team_panel = None
        self.app.dismiss()

    def append(self):
        if not self.job:
            report = list(self.reports.values())[self.tabs.index('current')].get('1.0','end-1c')
            if report:
                self.app.box.insert('end','\n'+report+'\n')
                self.status.config(text='Appended to local draft')

    def run(self):
        if self.job:
            return
        mode = self.mode.get()
        task = self.task.get('1.0','end-1c').strip()
        if not task:
            return messagebox.showinfo('Team','Describe a local task.',parent=self.win)
        brief = ''
        if mode.startswith('Hybrid'):
            brief = self.brief.get('1.0','end-1c').strip()
            if not brief:
                return messagebox.showinfo('Online brief','Write a separate brief for Codex.',parent=self.win)
            if not messagebox.askokcancel('Share this brief with Codex?',
                    'This sends the online brief to OpenAI. Only approved local reports will follow. '
                    'Codex runs in a separate temporary folder. Account and service policies apply.\n\n'+brief,
                    parent=self.win,default='cancel'):
                return
        self.app.assignments = {r:(m.get(),t.get('1.0','end-1c')) for r,(m,t) in self.controls.items()}
        for role,(model,entry) in self.controls.items():
            model.config(state='disabled')
            entry.config(state='disabled')
        for widget in (self.run_button,self.mode,self.task,self.brief):
            widget.config(state='disabled')
        self.stop_button.config(state='normal')
        self.failed = False
        self.status.config(text='Starting '+mode,fg=CYAN)
        self.job = Team(self.app.runtime,self.app.assignments,self.app.paths,self.app.parts,
                        self.app.folder,self.app.effort.get())
        threading.Thread(target=self.job.run,args=(mode,task,brief),daemon=True).start()

    def stop(self):
        if self.job:
            self.job.stop()
            if self.review:
                self.review.destroy()
                self.review = None
                self.win.grab_set()
            self.status.config(text='Stopping…')

    def approve(self, role, query, answer, decision):
        if not self.job or self.job.cancel.is_set():
            return
        win = self.review = tk.Toplevel(self.win,bg=BG)
        win.title('Review before sharing · '+role)
        win.transient(self.win)
        win.geometry('790x630')
        win.grab_set()
        self.app.label(win,'Codex asked',11,AMBER).pack(anchor='w',padx=10)
        question = box(win,3,query)
        question.config(state='disabled')
        self.app.label(win,'Edit or redact below. Only this report will be returned to Codex.',10,CYAN).pack(anchor='w',padx=10)
        text = box(win,16,answer)
        controls = self.app.row(win,BG,10,8)
        def finish(share=False):
            result = text.get('1.0','end-1c') if share else ''
            if len(result.encode()) > 90000:
                return messagebox.showinfo('Shorten report','Maximum 90,000 bytes.',parent=win)
            decision.put(result)
            self.write('Codex', '\n'+role+(' · shared edited report\n' if result else ' · withheld\n'))
            win.destroy()
            self.review = None
            self.win.grab_set()
        win.protocol('WM_DELETE_WINDOW',finish)
        win.bind('<Escape>',lambda event:finish())
        self.app.button(controls,'Withhold',finish,FIELD).pack(side='left')
        self.app.button(controls,'Send displayed text to Codex',lambda:finish(True),AMBER).pack(side='right')

    def write(self,role,text):
        area = self.reports[role]
        area.config(state='normal')
        area.insert('end',text)
        area.see('end')
        area.config(state='disabled')

    def poll(self):
        for _ in range(120):
            if not self.job:
                break
            try:
                kind,*values = self.job.events.get_nowait()
            except queue.Empty:
                break
            if kind=='review':
                self.approve(*values)
            elif kind=='delta':
                self.write(*values)
            elif kind=='status':
                role,description = values
                self.tabs.select(list(self.reports).index(role))
                self.status.config(text=role+' · '+description[:48])
                self.write(role,'\n\n'+description+'\n')
            elif kind=='error':
                self.failed = True
                self.status.config(text='Run failed',fg=AMBER)
                messagebox.showerror('Team run failed',values[0],parent=self.win)
            elif kind=='end':
                if self.review:
                    self.review.destroy()
                    self.review = None
                    self.win.grab_set()
                self.job = None
                if not self.failed:
                    self.status.config(text=values[0])
                self.mode.config(state='readonly')
                self.task.config(state='normal')
                self.run_button.config(state='normal')
                self.stop_button.config(state='disabled')
                for model,entry in self.controls.values():
                    model.config(state='readonly')
                    entry.config(state='normal')
                self.description()
        self.timer = self.win.after(60,self.poll)

