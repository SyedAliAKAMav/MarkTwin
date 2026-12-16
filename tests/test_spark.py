import json
import os
import tempfile
import unittest
from pathlib import Path
from pipeline import run

@unittest.skipUnless(os.environ.get('RUN_SPARK')=='1','Spark parity test requires optional runtime')
class SparkParity(unittest.TestCase):
    def test_model_parity(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); a=run(p/'sqlite'); b=run(p/'spark','spark')
            key=lambda x:(x['account_id'],x['product'])
            self.assertEqual(sorted(a['rows'],key=key),sorted(b['rows'],key=key))
            self.assertEqual(a['audit'],b['audit']); self.assertEqual(a['rejects'],b['rejects'])
            for result, folder in [(a, 'sqlite'), (b, 'spark')]:
                self.assertEqual(json.loads((p/folder/'snapshot.json').read_text()), result)
                for row in result['rows']:
                    self.assertIs(type(row['penetration_pct']), float)
                    for field, value in row.items():
                        if field.endswith('_cents'):
                            self.assertIs(type(value), int)
