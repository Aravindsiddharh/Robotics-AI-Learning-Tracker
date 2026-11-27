import datetime as dt
import json
import unittest
from scripts.daily import build, ROOT

class DailyTests(unittest.TestCase):
    def test_schedule(self):
        config = json.loads((ROOT/'config/learning.json').read_text())
        self.assertIsNone(build(config, dt.date(2026,11,30)))
        for date, isaac in [('2026-12-01', True), ('2026-12-11', True), ('2026-12-12',False), ('2026-12-13',False), ('2026-12-14',False)]:
            _, body = build(config, dt.date.fromisoformat(date))
            self.assertEqual('Isaac Sim' in body, isaac)
            self.assertNotIn('Deep Learning', body)
        self.assertIn('Weekly review',build(config,dt.date(2026,12,12))[1])
        self.assertIn('Rest / optional',build(config,dt.date(2026,12,13))[1])
