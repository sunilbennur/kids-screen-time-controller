import datetime as dt
import tempfile
import unittest
from pathlib import Path
from core import Controller, ControlError, Store, secret_hash, verify_secret, day_bounds

A="AAAAAAAAAAA"; B="BBBBBBBBBBB"; C="CCCCCCCCCCC"
class FakeScheduler:
    def __init__(self): self.deadline=None; self.calls=0; self.fail=False
    def set(self,deadline):
        if self.fail: raise ControlError("fake scheduler error")
        self.deadline=deadline; self.calls+=1
    def cancel(self): self.deadline=None

class TimerTest(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.now=dt.datetime(2026,12,26,12).timestamp()
        self.scheduler=FakeScheduler()
        self.store=Store(Path(self.directory.name))
        self.controller=Controller(self.store,self.scheduler,lambda:self.now)
    def advance(self,seconds): self.now+=seconds
    def test_start_adjust_replace_cancel(self):
        c=self.controller
        self.assertEqual(c.start(30)["remainingSeconds"],1800)
        self.advance(60)
        self.assertEqual(c.adjust(10)["remainingSeconds"],2340)
        self.assertEqual(c.adjust(-5)["remainingSeconds"],2040)
        self.assertEqual(c.start(20,0)["mode"],"waiting")
        self.assertEqual(c.status()["todayMinutes"],1)
        self.advance(60)
        self.assertFalse(c.cancel()["active"])
        self.assertEqual(c.status()["todayMinutes"],2)
        self.assertIsNone(self.scheduler.deadline)
    def test_no_switch(self):
        c=self.controller
        c.start(30,0); c.observe(A,None); self.advance(20)
        self.assertEqual(c.observe(A,A)["mode"],"armed")
        p=c.observe(B,B); self.assertEqual(p["mode"],"violation")
        self.assertEqual(p["remainingSeconds"],60); self.assertEqual(self.scheduler.deadline,self.now+60)
        self.advance(10); self.assertEqual(c.observe(C,C)["remainingSeconds"],50)
        with self.assertRaises(ControlError): c.adjust(10)
    def test_two_switches(self):
        c=self.controller
        c.start(30,2); c.observe(A,None)
        self.assertEqual(c.observe(B,B)["switches"],1)
        self.assertEqual(c.observe(B,B)["switches"],1)
        self.assertEqual(c.observe(C,C)["switches"],2)
        self.assertEqual(c.observe(A,A)["mode"],"violation")
    def test_background_transition(self):
        c=self.controller
        c.start(30,1); c.observe(A,None)
        self.assertEqual(c.observe(A,B)["switches"],1)
        self.assertEqual(c.observe(A,B)["switches"],1)
        self.assertEqual(c.observe(B,B)["switches"],1)
    def test_stale_event_does_not_penalize_new_session(self):
        c=self.controller
        c.start(30,0); c.observe(A,None)
        self.advance(1); c.start(30,0); c.observe(B,None)
        self.assertEqual(c.observe(B,A,self.now,self.now-1)["mode"],"armed")
    def test_never_extend_on_violation(self):
        c=self.controller
        c.start(1,0); c.observe(A,None); self.advance(45)
        self.assertEqual(c.observe(B,None)["remainingSeconds"],15)
    def test_budget(self):
        c=self.controller
        c.setting("daily_limit",10); c.start(8)
        self.advance(300); self.assertEqual(c.start(30)["remainingSeconds"],300)
        with self.assertRaises(ControlError): c.adjust(1)
        self.advance(300)
        with self.assertRaises(ControlError): c.start(1)
        self.now=day_bounds(self.now)[1]+1
        self.assertEqual(c.start(10)["remainingSeconds"],600)
    def test_midnight(self):
        c=self.controller
        self.now=day_bounds(self.now)[1]-90
        c.setting("daily_limit",10)
        self.assertEqual(c.start(30)["remainingSeconds"],90)
    def test_allowlist_only_active(self):
        c=self.controller
        c.allow("add","Example.COM"); c.allow("on")
        self.assertEqual(c.observe(None,None)["allowlist"],[])
        c.start(30)
        self.assertIn("example.com",c.observe(None,None)["allowlist"])
        c.cancel(); self.assertEqual(c.observe(None,None)["allowlist"],[])
        with self.assertRaises(ControlError): c.allow("add","https://example.com/path")
    def test_extension_health_and_privacy(self):
        c=self.controller
        c.start(20,0)
        self.assertEqual(c.status()["extension"],"waiting")
        c.observe(A,None); self.assertEqual(c.status()["extension"],"connected")
        self.advance(51); self.assertEqual(c.status()["extension"],"disconnected")
        c.setting("pin_hash",{"private":"value"})
        self.assertNotIn("private",str(c.status()))
        self.assertNotIn(A,str(c.status()))
    def test_hibernate(self):
        c=self.controller
        c.start(30); self.advance(20)
        self.assertEqual(c.hibernate()["remainingSeconds"],5)
    def test_scheduler_error_does_not_replace_state(self):
        c=self.controller
        c.start(30); old=c.status()["deadline"]
        self.scheduler.fail=True
        with self.assertRaises(ControlError): c.start(20)
        self.assertEqual(c.status()["deadline"],old)
    def test_secret(self):
        value=secret_hash("123456")
        self.assertTrue(verify_secret("123456",value))
        self.assertFalse(verify_secret("654321",value))
        self.assertNotIn("123456",str(value))
    def test_invalid_input(self):
        for n in (0,-1,1441,"foo",True):
            with self.assertRaises(ControlError): self.controller.start(n)
        with self.assertRaises(ControlError): self.controller.start(20,-1)

if __name__=="__main__": unittest.main()
