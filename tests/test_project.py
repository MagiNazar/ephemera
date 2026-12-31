import unittest
import tempfile
import json
from pathlib import Path
from unittest.mock import patch
from test_window import Window, app
import test_session
import project



class ProjectTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.path = self.root/'test.txt'
        self.path.write_bytes(b'first\r\nsecond\r\n')

    def test_attachment_data(self):
        parts = project.attachments([self.path, Path(app['HOME'])/'assets/quill.png'])
        self.assertIn('first', parts[0]['text'])
        self.assertNotIn(str(self.root), parts[0]['text'])
        self.assertTrue(parts[1]['url'].startswith('data:image/png;base64,'))

    def test_limits(self):
        for data in (b'a\0', b'a' * (project.LIMIT+1), b'\xff'):
            self.path.write_bytes(data)
            with self.assertRaises(ValueError):
                project.attachments([self.path])

    def test_review(self):
        p = project.Proposal(self.root, 'test.txt', [dict(before='first\nsecond',after='a\nb')])
        self.assertIn('-first', p.diff)
        self.assertEqual(self.path.read_bytes(), b'first\r\nsecond\r\n')
        p.apply()
        self.assertEqual(self.path.read_bytes(), b'a\r\nb\r\n')
        with self.assertRaises(ValueError):
            p.apply()

    def test_conflict(self):
        p = project.Proposal(self.root, 'test.txt', [dict(before='first',after='new')])
        self.path.write_bytes(b'manual')
        with self.assertRaises(ValueError):
            p.apply()
        self.assertEqual(self.path.read_bytes(), b'manual')

    def test_create(self):
        p = project.Proposal(self.root, 'new.txt', [dict(before='', after='new')])
        self.assertFalse(p.path.exists())
        p.apply()
        self.assertEqual(p.path.read_bytes(), b'new')

    def test_boundary(self):
        for name in ['../foo', 'C:/x', '.git/config', 'file:ads', 'con', '//host/share', '.codex/config.toml']:
            with self.subTest(name=name), self.assertRaises(ValueError):
                project.target(self.root, name)

    def test_server_events(self):
        f = test_session.SessionTests()
        f.setUp()
        s = f.session
        s.start()
        s.review = True
        s.inputs = project.attachments([self.path])
        events = []
        def event(method, **params):
            return dict(method=method, params=dict(threadId='one',turnId='t', **params))
        s.pending = [
            event('item/started', item=dict(type='commandExecution',command='dir')),
            event('turn/diff/updated', diff='diff'),
            event('thread/tokenUsage/updated',tokenUsage=dict(total=dict(totalTokens=300),
                   last=dict(totalTokens=100),modelContextWindow=1000)),
            event('item/completed',item=dict(type='agentMessage',text=json.dumps(
                dict(answer='ready',edits=[dict(path='test.txt',before='first',after='new')])))),
            event('turn/completed',turn=dict(id='t',status='completed'))]
        self.assertEqual(list(s.turn('edit', emit=lambda *args:events.append(args))), ['ready'])
        self.assertEqual([x[0] for x in events],['activity','diff','tokens','context','proposals'])
        self.assertEqual(len(s.rpc.call_args.kwargs['input']), 2)
        self.assertIn('outputSchema',s.rpc.call_args.kwargs)

    def window(self):
        root = app['tk'].Tk()
        root.withdraw()
        with patch.object(Window, 'discover'):
            w = Window(root, local=False)
        self.addCleanup(w.close)
        w.models = {'test':[]}
        return w

    def test_ui(self):
        w = self.window()
        w.folder = str(self.root)
        w.attach([self.path])
        w.project_event('context',(100,1000))
        self.assertIn('10%',w.context['text'])
        w.project_event('proposals',[dict(path='test.txt',before='first',after='edited')])
        w.show_activity()
        self.assertIn('+edited',w.detail.get('1.0','end'))
        with patch.object(app['messagebox'],'askokcancel',return_value=True):
            next(b for b in w.buttons.winfo_children() if b['text']=='Apply file').invoke()
            self.assertTrue(self.path.read_bytes().startswith(b'edited'))
            w.reset()
        self.assertFalse(w.parts or w.files or w.entries or w.paths or w.viewer)

    def test_handoff(self):
        w = self.window()
        w.turns.append(['task','done'])
        w.box.insert('end','unsent')
        w.show_handoff()
        with patch.object(app['messagebox'],'askokcancel',return_value=True):
            next(b for row in w.viewer.winfo_children() for b in row.winfo_children()
                if isinstance(b, app['tk'].Button) and b['text']=='Use in new session').invoke()
        self.assertIn('done',w.box.get('1.0','end'))
        self.assertFalse(w.session or w.turns or w.viewer)

    def test_cancel_close(self):
        w = self.window()
        w.attach([self.path])
        with patch.object(app['messagebox'],'askokcancel',return_value=False) as confirm:
            w.confirm_close()
            confirm.assert_called_once()
        self.assertTrue(w.root.winfo_exists())

