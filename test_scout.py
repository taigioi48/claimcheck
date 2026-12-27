import unittest,scout,json
from pathlib import Path
class Check(unittest.TestCase):
 def setUp(self):
    self.url='https://github.com/example/tool/issues/12'
    self.issue=dict(title='$150 Fix table',body='',comments=0,state='open')
    self.comments=[]
    self.pr=[]
 def get(self,path,**kw):
    if path=='/repos/example/tool':return {'private':False}
    if path.endswith('comments'):return self.comments
    if path.startswith('/search'):return dict(total_count=len(self.pr),items=self.pr)
    return self.issue
 def result(self):
    self.issue['comments']=len(self.comments)
    return scout.status(scout.inspect(self.get,self.url,'me'))[0]
 def test_clean(self):self.assertEqual(self.result(),'Check first')
 def test_withdrawal(self):
    self.comments=[dict(user=dict(login='a'),body='cancelled funding')]
    self.assertEqual(self.result(),'Skip')
 def test_claim(self):
    self.comments=[dict(user=dict(login='other'),body='I claim this')]
    self.assertEqual(self.result(),'Skip')
 def test_assignment(self):
    self.issue['assignees']=['a']
    self.assertEqual(self.result(),'Skip')
 def test_related(self):
    self.pr=[dict(title='fix #12',number=2)]
    self.assertEqual(self.result(),'Skip')
 def test_unrelated(self):
    self.pr=[dict(title='fix #123',number=3)]
    self.assertEqual(self.result(),'Check first')
 def test_mirror(self):self.assertFalse(scout.eligible_source('https://github.com/user/bounty-bot/issues/1'))
 def test_proposal(self):
    self.issue['title']='Proposal $500'
    self.assertEqual(self.result(),'Review')
 def test_html(self):
    self.issue['title']='<script>demo</script>'
    self.assertNotIn('<script>demo',scout.dashboard([scout.inspect(self.get,self.url,'me')],'demo'))
 def test_sample(self):
    rows=json.loads(Path('sample.json').read_text())
    self.assertEqual([scout.status(i)[0] for i in rows],['Check first','Watch','Skip','Skip','Review','Skip'])
 def test_external(self):
    with self.assertRaises(ValueError):scout.parse('https://example.org/github.com/a/b/issues/1')
