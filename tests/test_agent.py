import json
import unittest
from agent import route

class AgentTests(unittest.TestCase):
    def setUp(self): self.snapshot={'synthetic':True,'as_of':'2026-12-01','rows':[],'audit':{},'rejects':[]}
    def test_mock_tool_selection(self):
        def mock(payload):
            self.assertEqual(payload['tool_choice']['name'],'commercial_briefing')
            self.assertNotIn('snapshot',payload)
            return {'output':[{'type':'function_call','name':'commercial_briefing','arguments':json.dumps({'task':'priorities','region':'DACH','product':'Pumps'})}]}
        self.assertEqual(route('Which DACH pump accounts?',self.snapshot,mock)['tool'],'rank_uncovered_potential')
    def test_unknown_tool_rejected(self):
        with self.assertRaises(ValueError): route('test',self.snapshot,lambda _: {'output':[{'type':'function_call','name':'arbitrary_sql','arguments':'{}'}]})
    def test_invalid_arguments_rejected(self):
        with self.assertRaises(ValueError): route('test',self.snapshot,lambda _: {'output':[{'type':'function_call','name':'commercial_briefing','arguments':'{"task":"priorities","region":"ALL CUSTOMERS","product":"all"}'}]})
    def test_real_data_refused(self):
        with self.assertRaises(ValueError): route('test',{'synthetic':False},lambda _: self.fail('Must not call external provider'))
