import unittest
from scripts.learning_contributions import completions, tasks


def event(before=' ', after='x'):
    line = '- [{}] Machine Learning (60 min) <!-- track:ml -->'
    return {'action':'edited', 'sender':{'login':'owner'}, 'changes':{'body':{'from':line.format(before)}},
            'issue':{'title':'Daily Learning — 2026-12-04','number':16,'labels':[{'name':'daily-learning'}], 'body':line.format(after)}}


class CompletionTests(unittest.TestCase):
    def test_new(self):
        self.assertEqual(completions(event(), 'owner')[0]['track'], 'ml')
    def test_unchanged(self):
        self.assertEqual(completions(event('x','x'), 'owner'), [])
    def test_uncheck(self):
        self.assertEqual(completions(event('x',' '), 'owner'), [])
    def test_other_user(self):
        self.assertEqual(completions(event(), 'other'), [])
    def test_test_issue(self):
        e=event(); e['issue']['labels'].append({'name':'automation-test'})
        self.assertEqual(completions(e,'owner'), [])
    def test_report(self):
        self.assertEqual(tasks('## Daily report\n- [x] Task <!-- track:ml -->'), {})
    def test_added_checked_task(self):
        e=event(); e['changes']['body']['from']=''
        self.assertEqual(completions(e,'owner'), [])
    def test_duplicate(self):
        with self.assertRaises(ValueError):
            tasks('- [x] A <!-- track:ml -->\n- [ ] B <!-- track:ml -->')
