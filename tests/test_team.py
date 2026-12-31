import json
import os
import threading
import unittest
from unittest.mock import patch,Mock
from test_window import app,Window
from team import Team, Broker, ROLES
from team_ui import TeamPanel
from agent_bridge import dispatch, consult


class TeamTests(unittest.TestCase):
    def setUp(self):
        self.roles = {name:('test',instruction) for name,instruction in ROLES.items()}
        self.team = Team(Mock(),self.roles,[],[],None,'4096')
        self.request = dict(role='Reviewer',question='What did you find?')

    def test_local_order(self):
        with patch('team.Session',side_effect=AssertionError), patch.object(self.team,'specialist',return_value='ok') as run:
            self.team.run('Pipeline','task')
        self.assertEqual([call.args[0] for call in run.call_args_list],list(ROLES))
        self.assertIn('Reviewer',self.roles)
        self.assertIn('Analyst: ok',run.call_args_list[1].args[2])

    def test_mcp_pipe(self):
        broker = Broker(lambda args:'approved' if args==self.request else '')
        self.addCleanup(broker.close)
        with patch.dict(os.environ,broker.options()['mcp_servers.ephemera']['env']):
            self.assertEqual(consult(self.request),'approved')

    def test_no_exception_text_shared(self):
        result = dispatch(dict(id=5,method='tools/call',params=dict(name='consult_local',arguments=self.request)),
                          Mock(side_effect=RuntimeError('SECRET')))
        self.assertTrue(result['result']['isError'])
        self.assertNotIn('SECRET',str(result))

    def test_review_barrier(self):
        self.team.specialist = Mock(return_value='secret')
        out = []
        work = threading.Thread(target=lambda:out.append(self.team.consult(self.request)),daemon=True)
        work.start()
        kind,role,question,answer,decision = self.team.events.get(timeout=2)
        self.assertEqual(kind,'review')
        self.assertEqual(out,[])
        decision.put('redacted')
        work.join(2)
        self.assertEqual(out,['redacted'])

    def test_stop_pending(self):
        self.team.specialist = Mock(return_value='secret')
        out = []
        work = threading.Thread(target=lambda:out.append(self.team.consult(self.request)),daemon=True)
        work.start()
        decision = self.team.events.get(timeout=2)[-1]
        self.team.stop()
        decision.put('secret')
        work.join(2)
        self.assertEqual(out,[''])

    def test_invalid_role(self):
        self.assertEqual(self.team.consult(dict(role='other',question='ok')),'')
        self.assertEqual(self.team.calls,0)

    def test_guided_only_returns_approved_text(self):
        with patch('team.Session') as constructor:
            server = constructor.return_value
            server.turn.side_effect = [[json.dumps(dict(role='Reviewer',text='question'))],
                                       [json.dumps(dict(role='Finish',text='report'))]]
            self.team.specialist = Mock(return_value='RAW')
            t = threading.Thread(target=self.team.run,args=('Hybrid','PRIVATE','public'),daemon=True)
            t.start()
            event = self.team.events.get(timeout=3)
            while event[0]!='review':
                event = self.team.events.get(timeout=3)
            self.assertEqual(server.turn.call_count,1)
            event[-1].put('EDITED')
            t.join(3)
            self.assertFalse(t.is_alive())
            sent = str(server.turn.call_args_list)
            self.assertNotIn('PRIVATE',sent)
            self.assertNotIn('RAW',sent)
            self.assertIn('EDITED',sent)

    def test_team_window_and_redaction(self):
        root = app['tk'].Tk()
        root.attributes('-alpha',0)
        with patch.object(Window,'discover'):
            w = Window(root)
        self.addCleanup(w.close)
        w.runtime = Mock(names=['test'])
        w.box.insert('end','private task')
        panel = TeamPanel(w)
        root.update()
        self.assertEqual(panel.brief.get('1.0','end-1c'),'')
        self.assertEqual(panel.task.get('1.0','end-1c'),'private task')
        panel.job = self.team
        result = Mock()
        panel.approve('Developer','Q','sensitive',result)
        panel.review.event_generate('<Escape>')
        root.update()
        if not result.put.called:
            panel.review.tk.call(panel.review.protocol('WM_DELETE_WINDOW'))
        result.put.assert_called_once_with('')
        panel.job = None
        with patch.object(app['messagebox'],'askokcancel',return_value=True):
            panel.close()

