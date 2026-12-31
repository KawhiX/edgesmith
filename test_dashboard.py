import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from apps import dashboard as ui

class Dashboard(unittest.TestCase):
    def test_reject(self):
        for patch in ({'mode':'real'},{'total':'1.1'},{'pool':'HK.TEST'},{'halt':1},{'total':'1e99'}):
            with self.assertRaises(ValueError):
                ui.edit(ui.template,patch)

    def test_origin(self):
        self.assertFalse(ui.authorized('localhost','http://localhost'))
        self.assertFalse(ui.authorized(ui.HOST,'https://example.com'))
        self.assertTrue(ui.authorized(ui.HOST,'http://'+ui.HOST))

    def test_offline(self):
        with TemporaryDirectory() as folder:
            root=Path(folder)
            state=ui.state(root)
            self.assertFalse(state['ledger'])
            self.assertEqual(len(state['rows']),6)
            ui.save(root,{'halt':True},state['digest'])
            with self.assertRaises(ValueError):
                ui.save(root,{'halt':False},state['digest'])
            new=ui.state(root)
            self.assertFalse(any(e['kind']=='reserve' for e in new['events']))
            self.assertEqual(new['rows'],state['rows'])

    def test_report_isolation(self):
        with TemporaryDirectory() as folder:
            root=Path(folder)
            with self.assertRaises(ValueError):
                ui.archive(root,'0.11')
            ui.archive(root,'0.04')
            old=ui.state(root)
            ui.archive(root,'0.03')
            new=ui.state(root)
            self.assertEqual(len(new['reports']),2)
            self.assertEqual(new['rows'][-1]['symbol_limit'],'0.03')
            self.assertEqual(ui.state(root,old['selected'])['rows'],old['rows'])
            with self.assertRaises(ValueError):
                ui.state(root,'../../ledger.json')

    def test_console_pages(self):
        """Exercise the real startup and render functions against offline API data."""
        import shutil
        import subprocess
        if not shutil.which('node'):
            self.skipTest('缺少 Node，未验证工作台渲染')
        script = r"""
const fs = require('node:fs')
const assert = require('node:assert/strict')
const nodes = {}
global.document = {
  querySelector: key => nodes[key] ??= {},
  querySelectorAll: () => []
}
const fixture = JSON.parse(fs.readFileSync(0, 'utf8'))
global.fetch = async path => {
  assert.equal(path, '/state')
  return {ok:true, json:async () => fixture}
}
require('./web/app.js')
setImmediate(() => {
  assert.match(nodes['#view'].innerHTML, /实验概览/)
  const nav = [...nodes.nav.innerHTML.matchAll(/data-page="(\d+)"/g)]
  assert.ok(nav.length >= 7)
  global.window = {scrollTo() {}}
  for (const [,page] of nav) {
    nodes['#view'].innerHTML = ''
    document.onclick({target:{closest:()=>({dataset:{page}})}})
    assert.match(nodes['#view'].innerHTML, /<h1>.+?<\/h1>/)
    assert.doesNotMatch(nodes['#view'].innerHTML, /NaN|undefined/)
  }
})
"""
        with TemporaryDirectory() as folder:
            subprocess.run(['node','-e',script],cwd=ui.ROOT,check=True,timeout=10,
                           input=ui.dump(ui.state(Path(folder))),text=True)

    def test_identity(self):
        for name in ('README.md','web/index.html','build.py','analytics/report.py'):
            source=(ui.ROOT/name).read_text()
            for label in ('砺策','EdgeSmith'):
                self.assertIn(label,source,name)
