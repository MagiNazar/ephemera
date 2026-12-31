import tkinter as tk
import threading
from project import inventory
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
from project import attachments, Proposal, handoff, target

BG, FIELD, TEXT, CYAN = '#000323', '#172343', '#edf4ff', '#4ce6ff'


class ProjectUI:
    def setup_project(self):
        self.paths, self.parts, self.turns, self.entries, self.files = [], [], [], [], []
        self.viewer = None
        self.diff_index = None
        bar = self.row(self.root, BG, 22, 3, 'bottom')
        self.button(bar, '+ Attach', self.attach, FIELD).pack(side='left')
        self.activity = self.button(bar, 'Activity (0)', self.show_activity, FIELD)
        self.activity.pack(side='right')
        self.button(bar, 'Handoff', self.show_handoff, FIELD).pack(side='right', padx=6)
        self.context = self.label(bar, '', 9, CYAN)
        self.context.pack(side='right', padx=6)
        self.chip = self.button(bar, 'Drop files here', self.manage, BG)
        self.chip.pack(side='left', padx=4)
        self.root.bind('<Control-o>', lambda e: self.attach())
        self.root.update_idletasks()
        from drops import install
        self.remove_drop = install(self.root, self.attach)

    def clear_files(self):
        self.paths, self.parts = [], []
        self.chip.config(text='Drop files here')

    def attach(self, paths=None):
        if self.viewer and self.viewer.grab_current():
            return
        paths = paths or filedialog.askopenfilenames(initialdir=self.folder or str(Path.home()), title='Attach text or images to your next message')
        if not paths:
            return
        try:
            selected = list(dict.fromkeys(self.paths + list(map(Path, paths))))
            inputs = attachments(selected)
        except (OSError, ValueError) as exc:
            messagebox.showerror('Cannot attach files', str(exc))
            return
        self.paths, self.parts = selected, inputs
        self.chip.config(text=f'{len(inputs)} attached · Manage')

    def panel(self, title):
        if self.viewer:
            self.viewer.destroy()
        win = self.viewer = tk.Toplevel(self.root, bg=BG)
        win.title('Ephemera  |  ' + title)
        win.geometry('840x540')
        win.minsize(560, 350)
        win.transient(self.root)
        win.protocol('WM_DELETE_WINDOW', self.dismiss)
        win.bind('<Escape>', lambda e: self.dismiss())
        return win

    def dismiss(self):
        if self.viewer:
            self.viewer.destroy()
            self.viewer = None

    def manage(self):
        if not self.paths:
            return self.attach()
        win = self.panel('Attachments')
        win.grab_set()
        self.label(win, ('These files will go to local Ollama with your next message.' if self.local else 'These files will be sent online with your next message.'), 11, CYAN).pack(pady=12)
        listing = tk.Listbox(win, bg=FIELD, fg=TEXT, font=('Segoe UI', 11))
        listing.pack(fill='both', expand=True, padx=12)
        for path in self.paths:
            listing.insert('end', str(path))

        def remove():
            if listing.curselection():
                i = listing.curselection()[0]
                listing.delete(i)
                self.parts.pop(i)
                self.paths.pop(i)
                if not self.paths:
                    self.clear_files()
                    self.dismiss()
                else:
                    self.chip.config(text=f'{len(self.parts)} attached · Manage')
        self.button(win, 'Remove selected', remove, FIELD).pack(pady=10)

    def add_entry(self, title, detail, proposal=None):
        self.entries.append((title, detail, proposal))
        self.activity.config(text=f'Activity ({len(self.entries)})',
                             bg=CYAN if any(e[2] and e[2].status == 'Pending' for e in self.entries) else FIELD)
        if self.viewer and self.viewer.title().endswith('Activity'):
            self.listing.insert('end', title)
            self.listing.see('end')

    def project_event(self, kind, value):
        if kind == 'context':
            last, capacity = value
            label = f'Context ~{last/capacity:.0%} used' if capacity and last is not None else ''
            self.context.config(text=label)
        elif kind == 'proposals':
            grouped = {}
            for change in value:
                grouped.setdefault(change['path'], []).append(change)
            for name, group in grouped.items():
                try:
                    if self.local and target(self.folder, name) not in self.snapshots:
                        raise ValueError('Only attached project files may be edited.')
                    proposal = Proposal(self.folder, name, group)
                    if self.local and (proposal.original is None or
                            proposal.original.decode('utf-8-sig') != self.snapshots.get(proposal.path)):
                        raise ValueError('File was not attached or changed since attachment.')
                    self.add_entry('Pending · ' + name, proposal.diff, proposal)
                except (OSError, ValueError) as exc:
                    self.add_entry('Skipped · ' + name, str(exc))
            self.note('Notice', 'Open Activity to review proposed edits. No files applied yet.')
        elif kind == 'diff':
            if self.diff_index is None:
                self.diff_index = len(self.entries)
                self.add_entry('Turn diff', value)
            else:
                self.entries[self.diff_index] = ('Turn diff', value, None)
                if self.viewer and self.viewer.title().endswith('Activity') and self.listing.curselection() == (self.diff_index,):
                    self.render()
        else:
            method, item = value
            status = 'Running' if method == 'item/started' else item.get('status', 'Finished')
            if item['type'] == 'fileChange':
                for change in item['changes']:
                    title = f"{status} · {change['kind']['type']} · {change['path']}"
                    if method == 'item/completed':
                        self.files.append(title)
                    self.add_entry(title, change['diff'])
            else:
                action = item.get('command') or item.get('tool') or item.get('query') or item['type']
                self.add_entry(f'{status} · {action}', str(action) + '\n\n' + (item.get('aggregatedOutput') or ''))

    def editor(self, win):
        body = self.row(win, BG, 10, 6)
        body.pack_configure(expand=True, fill='both')
        text = tk.Text(body, bg=BG, fg=TEXT, insertbackground=CYAN, wrap='word',
                       font=('Consolas', 11), borderwidth=0, highlightthickness=0)
        scroll = ttk.Scrollbar(body, command=text.yview)
        scroll.pack(side='right', fill='y')
        text.config(yscrollcommand=scroll.set)
        text.pack(expand=True, fill='both')
        return text

    def show_activity(self):
        win = self.panel('Activity')
        top = self.row(win, BG, 10, 6)
        self.listing = tk.Listbox(top, bg=FIELD, fg=TEXT, height=7, exportselection=False,
                                  selectbackground='#30487b', font=('Segoe UI', 10))
        scroll = ttk.Scrollbar(top, command=self.listing.yview)
        scroll.pack(side='right', fill='y')
        self.listing.config(yscrollcommand=scroll.set)
        self.listing.pack(fill='x')
        for title, _, proposal in self.entries:
            self.listing.insert('end', proposal.status+' · '+proposal.name if proposal else title)
        self.buttons = self.row(win, BG, 10, 6, 'bottom')
        self.detail = self.editor(win)
        self.detail.tag_config('add', foreground='#8fe5c0')
        self.detail.tag_config('del', foreground='#ffbcae')
        self.listing.bind('<<ListboxSelect>>', self.render)
        if self.entries:
            self.listing.selection_set('end')
            self.listing.see('end')
        self.render()

    def render(self, event=None):
        for child in self.buttons.winfo_children():
            child.destroy()
        i = self.listing.curselection()
        title, data, proposal = self.entries[i[0]] if i else (
            'Activity', 'Commands, tool calls and file changes will appear here as Codex reports them.', None)
        self.detail.config(state='normal')
        self.detail.delete('1.0', 'end')
        self.detail.insert('end', (proposal.status + ' · ' + proposal.name if proposal else title) + '\n\n')
        for line in data.splitlines(True):
            tag = 'add' if line.startswith('+') else 'del' if line.startswith('-') else ''
            self.detail.insert('end', line, tag)
        self.detail.config(state='disabled')
        if not proposal or proposal.status != 'Pending':
            return

        def decide(apply):
            if self.busy:
                return messagebox.showinfo('Working', 'Wait for the current response to finish.', parent=self.viewer)
            if apply:
                if not messagebox.askokcancel('Apply changes?', str(proposal.path), parent=self.viewer):
                    return
                try:
                    proposal.apply()
                except (OSError, ValueError) as exc:
                    return messagebox.showerror('Could not apply', str(exc), parent=self.viewer)
            else:
                proposal.status = 'Rejected'
            result = proposal.status + ' · ' + proposal.name
            self.files.append(result)
            self.note('Notice', result)
            self.entries[i[0]] = (result, data, proposal)
            self.show_activity()
            if not any(e[2] and e[2].status == 'Pending' for e in self.entries):
                self.activity.config(bg=FIELD)
        self.button(self.buttons, 'Apply file', lambda: decide(True), CYAN).pack(side='right')
        self.button(self.buttons, 'Reject', lambda: decide(False), FIELD).pack(side='right', padx=8)

    def show_map(self):
        if not self.local or self.busy:
            return
        if not self.folder:
            if self.session:
                return messagebox.showinfo('Project map','Choose a project before the first message in a new session.')
            self.choose()
        if not self.folder:
            return
        gen, folder = self.generation, self.folder
        self.overview.config(state='disabled', text='Scanning…')
        def scan():
            try:
                data = inventory(folder)
            except (OSError,ValueError) as exc:
                data = None
            self.events.put((gen,'map_ready',(folder,data)))
        threading.Thread(target=scan,daemon=True).start()

    def show_inventory(self, value):
        folder, data = value
        self.overview.config(state='disabled' if self.busy else 'normal',text='Project map')
        if self.busy or self.folder != folder or not self.local or self.viewer:
            return
        if data is None:
            return messagebox.showerror('Project map','Cannot scan that folder.')
        win = self.panel('Project map')
        win.grab_set()
        self.label(win,'Edit the list before inserting it. Nothing is sent until you press Send.',10,CYAN).pack(pady=10)
        bar = self.row(win, BG, 10, 8, 'bottom')
        draft = self.editor(win)
        draft.insert('end',data)
        def insert():
            self.box.insert('end','\n'+draft.get('1.0','end-1c')+'\n')
            self.dismiss()
            self.box.focus_set()
        self.button(bar, 'Insert in draft', insert, CYAN).pack(side='right')
        self.button(bar, 'Cancel', self.dismiss, FIELD).pack(side='right',padx=8)

    def show_handoff(self):
        if not self.turns or self.busy:
            return messagebox.showinfo('Handoff', 'Finish a turn to prepare a handoff.')
        win = self.panel('Handoff')
        win.grab_set()
        self.label(win, 'Review these excerpts for sensitive details before sharing.', 11, CYAN).pack(pady=10)
        bar = self.row(win, BG, 10, 10, 'bottom')
        draft = self.editor(win)
        draft.insert('end', handoff(self.turns, self.files))

        def copy():
            self.root.clipboard_clear()
            self.root.clipboard_append(draft.get('1.0', 'end-1c'))
            copied.config(text='Copied')

        def save():
            path = filedialog.asksaveasfilename(parent=win, defaultextension='.md',
                    initialfile='Ephemera-handoff.md', filetypes=[('Markdown', '*.md')])
            if path:
                try:
                    Path(path).write_text(draft.get('1.0', 'end-1c'), encoding='utf-8')
                except OSError as exc:
                    messagebox.showerror('Cannot save', str(exc), parent=win)

        def fresh():
            text = draft.get('1.0', 'end-1c')
            generation = self.generation
            self.reset()
            if self.generation != generation:
                self.box.insert('end', text)
        copied = self.button(bar, 'Copy', copy, FIELD)
        copied.pack(side='left')
        self.button(bar, 'Save Markdown', save, FIELD).pack(side='left', padx=6)
        self.button(bar, 'Use in new session', fresh, CYAN).pack(side='right')

    def clear_project(self):
        self.dismiss()
        self.clear_files()
        self.turns.clear()
        self.files.clear()
        self.entries.clear()
        self.overview.config(text='Project map')
        self.listing = self.detail = self.buttons = None
        self.activity.config(text='Activity (0)', bg=FIELD)
        self.context.config(text='')
        self.diff_index = None

    def confirm_close(self):
        if self.session or self.paths or self.box.get('1.0', 'end-1c').strip():
            if not messagebox.askokcancel('Close Ephemera?',
                    ('A turn is running. ' if self.busy else '') +
                    'Discard the temporary chat, attachments and draft? File changes will remain.'):
                return
        self.close()
