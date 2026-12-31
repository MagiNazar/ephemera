"""Offline Windows/Tk interaction tests with a simulated local server."""
import runpy
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

app = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'Ephemera.pyw'))
Window = app['Window']


class Simulated:
    def __init__(self, folder, edit):
        self.cancel = threading.Event()
        self.requests = []
        self.folder = Path(folder)
        self.closed = False

    def start(self):
        self.id = 'example'
        return 'test-model'

    def turn(self, prompt, model, effort, emit):
        self.requests.append((prompt, model, effort))
        emit('delta', 'interim')
        if prompt == 'wait':
            self.cancel.wait(3)
            return
        emit('tokens', 1200)
        yield '**Complete**\n```python\nprint(42)\n```'

    def interrupt(self):
        self.cancel.set()

    def close(self):
        self.closed = True
        self.cancel.set()


class WindowTests(unittest.TestCase):
    def setUp(self):
        self.root = app['tk'].Tk()
        self.root.withdraw()
        with patch.object(Window, 'discover'):
            self.w = Window(self.root, local=False)
        self.addCleanup(self.w.close)
        self.w.models = {'sample': ['medium']}
        self.w.model.set('sample')
        self.w.efforts()
        self.w.effort.set('medium')

    def submit(self, prompt):
        with patch.dict(Window.submit.__globals__, Session=Simulated):
            self.w.box.insert('end', prompt)
            self.w.submit()

    def wait(self):
        end = time.monotonic()+3
        while self.w.busy and time.monotonic() < end:
            self.root.update()
            time.sleep(.01)
        self.assertFalse(self.w.busy)

    def start_motion(self):
        self.w.motion.enabled.set(True)
        self.root.deiconify()
        self.root.update()
        self.w.motion.restart()
        self.assertIsNotNone(self.w.motion.timer)

    def test_welcome_loop_and_opt_out(self):
        self.start_motion()
        motion = self.w.motion
        self.root.geometry('820x620')
        self.root.update()
        self.assertGreaterEqual(self.w.welcome.winfo_y(), 0)
        motion.pause()
        motion.index = 63
        motion.tick()
        self.assertEqual(motion.index, 24)
        self.w.animate.invoke()
        self.assertIsNone(motion.timer)
        self.assertEqual(str(motion.label['image']), str(self.w.hero))
        self.w.reset()
        self.assertIsNone(motion.timer)

    def test_submit_during_intro(self):
        self.start_motion()
        self.submit('early')
        self.wait()
        self.assertFalse(self.w.welcome.winfo_ismapped())
        self.assertIsNone(self.w.motion.timer)
        self.assertIn('Complete', self.w.log.get('1.0', 'end'))

    def test_dissolve_and_restart(self):
        self.start_motion()
        motion = self.w.motion
        motion.index = 30
        self.w.note('You', 'hello')
        self.assertEqual(motion.index, 65)
        self.w.reset()
        self.root.update()
        self.assertTrue(self.w.intro.winfo_ismapped())
        self.assertLess(motion.index, 24)
        motion.index = 30
        self.w.note('You', 'again')
        for _ in range(8):
            motion.pause()
            motion.tick()
        self.root.update()
        self.assertFalse(self.w.welcome.winfo_ismapped())
        self.assertIsNone(motion.timer)

    def test_missing_sheet_uses_static_quill(self):
        with patch.dict(Window.submit.__globals__, HOME=Path('missing-artwork')):
            self.w.motion.enabled.set(True)
            self.root.deiconify()
            self.root.update()
            self.assertFalse(self.w.motion.enabled.get())
            self.assertIsNone(self.w.motion.timer)

    def test_followup_and_reset(self):
        for prompt in ('one', 'two'):
            self.submit(prompt)
            self.wait()
        server = self.w.session
        self.assertEqual(server.requests, [(q, 'sample', 'medium') for q in ('one', 'two')])
        output = self.w.log.get('1.0', 'end')
        self.assertEqual(output.count('Complete'), 2)
        self.assertNotIn('interim', output)
        self.assertNotIn('**', output)
        self.assertEqual(len(self.w.copy_tags), 2)
        self.assertIn('1,200', self.w.tokens['text'])
        with patch.object(app['messagebox'], 'askokcancel', return_value=True):
            self.w.reset()
        self.assertTrue(server.closed)
        self.assertFalse(server.folder.exists())
        self.assertFalse(self.w.edit.get())
        self.assertEqual(self.w.log.get('1.0', 'end-1c'), '')

    def test_stop_and_continue(self):
        self.submit('wait')
        self.w.stop()
        self.wait()
        self.assertEqual(self.w.status['text'], 'Stopped')
        self.submit('more')
        self.wait()
        self.assertIn('Complete', self.w.log.get('1.0', 'end'))

    def map_for_events(self):
        # Tk ignores pointer and focus events on withdrawn widgets.
        self.root.attributes('-alpha', 0)
        self.root.overrideredirect(True)
        self.root.deiconify()
        self.root.update()

    def test_hover_hint_and_dismissal(self):
        self.map_for_events()
        self.w.home_toggle.event_generate('<Enter>')
        self.assertIsNotNone(self.w.tip_timer)
        self.root.after(520, self.root.quit)
        self.root.mainloop()
        self.assertEqual(self.w.home_tip.winfo_manager(), 'place')
        self.assertTrue(self.w.home_tip.winfo_ismapped())
        self.assertGreaterEqual(self.w.home_tip.winfo_x(), 0)
        self.assertIsNone(self.w.folder)
        self.w.home_toggle.event_generate('<Leave>')
        self.assertFalse(self.w.home_tip.winfo_manager())

    def test_keyboard_hint_cancels_on_focus_loss(self):
        self.map_for_events()
        self.w.home_toggle.event_generate('<FocusIn>')
        self.assertIsNotNone(self.w.tip_timer)
        self.w.home_toggle.event_generate('<FocusOut>')
        self.assertIsNone(self.w.tip_timer)
        self.assertFalse(self.w.home_tip.winfo_manager())

    def test_picker_starts_at_home_without_selecting_it(self):
        with patch.object(app['filedialog'], 'askdirectory', return_value='') as dialog:
            self.w.choose()
        self.assertEqual(dialog.call_args.kwargs['initialdir'], str(Path.home()))
        self.assertTrue(dialog.call_args.kwargs['mustexist'])
        self.assertIsNone(self.w.folder)

    def test_picker_does_not_reuse_project_after_reset(self):
        project = str(Path.home() / 'example-project')
        with patch.object(app['filedialog'], 'askdirectory', side_effect=[project, '', '']) as dialog:
            self.w.choose()
            self.w.choose()
            self.assertEqual(self.w.folder, project)
            self.w.reset()
            self.w.choose()
            self.assertIsNone(self.w.folder)
            for call in dialog.call_args_list:
                self.assertEqual(call.kwargs['initialdir'], str(Path.home()))

    def test_windows_picker_option_only_controls_starting_location(self):
        self.w.home_toggle.invoke()
        with patch.object(app['filedialog'], 'askdirectory', return_value='') as dialog:
            self.w.choose()
        self.assertNotIn('initialdir', dialog.call_args.kwargs)
        self.assertIsNone(self.w.folder)
        self.assertFalse(self.w.edit.get())

    def test_native_quill_sizes(self):
        for image, size in [(self.w.logo, 48), (self.w.hero, 128)]:
            self.assertEqual((image.width(), image.height()), (size, size))

    def test_chat_text_controls(self):
        self.w.larger.invoke()
        self.assertEqual(self.w.size_label['text'], '12 pt')
        self.w.smaller.invoke()
        self.assertEqual(self.w.size_label['text'], '11 pt')
        self.w.resize(-20)
        self.assertEqual(self.w.smaller['state'], 'disabled')
        self.w.resize(20)
        self.assertEqual(self.w.larger['state'], 'disabled')

    def test_format_limits(self):
        self.assertEqual(app['format_limits']({}), '')
        self.assertEqual(app['format_limits']({'primary': {
            'windowDurationMins': 300, 'usedPercent': 13}}), '5h · 87% left')
