import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from test_window import Window, app
from local_engine import LocalSession, Runtime, local_model
from project import attachments, inventory


class LocalTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.path = self.folder/'Example.cs'
        self.path.write_text('class Sample {}')
        self.runtime = Mock(names=['local'])
        self.runtime.request.return_value = {'capabilities':['completion']}
        self.session = LocalSession(self.runtime, self.folder)
        self.events = []

    def reply(self, answer):
        class Lines(list):
            status = 200
        stream = Lines([json.dumps(dict(message=dict(content=answer),done=True,
                    prompt_eval_count=100,eval_count=10))])
        self.runtime.connect.return_value.getresponse.return_value = stream
        return list(self.session.turn('Hello','local','8192',lambda *args:self.events.append(args)))

    def window(self):
        root = app['tk'].Tk()
        root.withdraw()
        with patch.object(Window,'discover'):
            w = Window(root)
        self.addCleanup(w.close)
        return w

    def test_no_remote_tags(self):
        self.assertTrue(local_model({'name':'hermes3:8b'}))
        for model in [{'name':'x:cloud'}, {'name':'x:9b-cloud'}, {'name':'x','remote_host':'example.com'},
                      {'name':'x','remote_model':'other'}]:
            self.assertFalse(local_model(model))

    def test_unlisted_model(self):
        with self.assertRaises(ValueError):
            list(self.session.turn('hello','remote',None,print))
        self.runtime.request.assert_not_called()

    def test_remote_alias(self):
        self.runtime.request.return_value = {'remote_host':'example.com'}
        with self.assertRaises(ValueError):
            self.reply('no')
        self.runtime.connect.assert_not_called()

    def test_local_endpoint(self):
        r = Runtime()
        r.port = 10000
        r.process = Mock()
        r.process.poll.return_value = None
        conn = r.connect()
        self.assertEqual((conn.host,conn.port), ('127.0.0.1',10000))
        r.closed.set()
        with self.assertRaises(RuntimeError):
            r.connect()

    def test_attachment_and_context(self):
        self.session.inputs = attachments([self.path])
        self.session.paths = [self.path]
        self.assertEqual(self.reply('Hello!'),['Hello!'])
        self.assertIn(('context',(110,8192)),self.events)
        sent = self.runtime.connect.return_value.request.call_args.args
        self.assertEqual(sent[1],'/api/chat')
        self.assertNotIn(str(self.folder),json.loads(sent[2])['messages'][-1]['content'])
        self.session.inputs,self.session.paths = (),[]
        self.reply('again')
        self.assertEqual(len(self.session.messages),4)
        self.session.close()
        self.assertEqual(self.session.messages,[])

    def test_vision_preflight(self):
        self.session.inputs = [dict(type='image',url='data:image/png;base64,abc')]
        self.session.paths = [self.path]
        with self.assertRaises(ValueError):
            self.reply('no')
        self.runtime.connect.assert_not_called()

    def test_review(self):
        self.session.review = True
        edits = [dict(path='Example.cs',before='Sample',after='Test')]
        self.assertEqual(self.reply(json.dumps(dict(answer='Edit', edits=edits))),['Edit'])
        self.assertIn(('proposals',edits), self.events)
        self.assertNotIn('delta',[kind for kind,_ in self.events])
        self.assertEqual(self.path.read_text(),'class Sample {}')

    def test_local_default(self):
        w = self.window()
        self.assertTrue(w.local)
        self.assertNotIn('Allow edits', w.toggle['values'])
        with patch.object(app['messagebox'],'showinfo'), patch.dict(Window.submit.__globals__, Session=Mock(side_effect=AssertionError)):
            w.box.insert('end','private')
            w.submit()
        self.assertIsNone(w.session)
        self.assertEqual(w.box.get('1.0','end-1c'),'private')

    def test_switch_scrubs(self):
        w = self.window()
        w.attach([self.path])
        w.folder = str(self.folder)
        w.box.insert('end','private')
        w.turns.append(['secret','test'])
        w.runtime = self.runtime
        w.session = self.session
        with patch.object(Window,'discover'), patch.object(app['messagebox'],'askokcancel',return_value=True):
            w.switch()
        self.assertFalse(w.local)
        self.assertFalse(w.parts or w.paths or w.turns or w.folder or w.session or w.box.get('1.0','end-1c'))
        self.runtime.close.assert_called_once()

    def test_unattached_and_stale(self):
        w = self.window()
        w.folder = str(self.folder)
        for snapshot in [None, 'outdated', 'class Sample {}']:
            if snapshot:
                w.snapshots[self.path] = snapshot
            w.project_event('proposals',[dict(path='Example.cs', before='Sample',after='Test')])
        self.assertEqual([bool(x[2]) for x in w.entries],[False,False,True])

    def test_map(self):
        (self.folder/'Temp').mkdir()
        (self.folder/'Temp'/'secret.txt').touch()
        (self.folder/'.env').touch()
        data = inventory(self.folder)
        self.assertIn('Example.cs',data)
        for text in ['secret.txt','.env','class Sample',str(self.folder)]:
            self.assertNotIn(text,data)

    def test_stop(self):
        self.session.interrupt()
        self.assertEqual(self.reply('never'),[])
        self.runtime.connect.assert_not_called()

