import sys,tempfile,unittest,os,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from archive import *
class Pilot(unittest.TestCase):
    def setUp(self):
        self.p=original('0399')
    def test_all_boxes_and_privacy(self):
        self.assertEqual(len(ids),24)
        for i in ids:
            p=original(i)
            validate(p,p.copy())
            self.assertFalse(p['approved'])
            self.assertEqual(len({s['id'] for s in p['segments']}),len(p['segments']))
            for file in [image(i),Path(f'cache/source/{i}.jpg'),Path(f'archive/previews/{i}.jpg')]:
                with Image.open(file) as im:
                    self.assertFalse(im.getexif())
                    if 'previews' not in file.parts:self.assertEqual(list(im.size),p['source']['size'])
    def test_critical(self):
        p=copy.deepcopy(self.p);p['approved']=True
        for s in p['segments']:s['flagged']=False
        with self.assertRaises(ValueError):validate(p,self.p)
        for s in p['segments']:s['checked']=True
        validate(p,self.p)
        p['segments'][1]['box']=[0,.6,1,1]
        with self.assertRaises(ValueError):validate(p,self.p)
    def test_revisions_and_exports(self):
        with tempfile.TemporaryDirectory() as temp:
            os.chdir(temp)
            try:
                for i in ids:save(f'benchmarks/references/{i}.json',read(ROOT/f'benchmarks/references/{i}.json'))
                p=copy.deepcopy(self.p);p['comment']='private words';p['segments'][0]['text']='Test edit'
                commit(p);self.assertEqual(latest('0399')['comment'],'private words')
                with self.assertRaises(FileExistsError):commit(self.p)
                self.assertEqual(original('0399'),self.p)
                save('config/release.json',[dict(page='0399',revision=1,public_title='Bread',lines=['0399-02'])])
                with self.assertRaises(ValueError):export(False)
                for s in p['segments']:s.update(checked=True,flagged=False)
                p['approved']=True
                commit(p)
                entry=read('config/release.json');entry[0]['revision']=2;save('config/release.json',entry)
                export(False);export(True)
                self.assertIn('private words',Path('exports/private/pages.json').read_text())
                doc=Path('exports/publishable/recipes.json').read_text()
                self.assertNotIn('private words',doc);self.assertNotIn('0399',doc)
                backup('test.zip');check('test.zip','new')
                self.assertEqual(sha('new/data/corrections/0399/000002.json'),sha('data/corrections/0399/000002.json'))
                with self.assertRaises(FileExistsError):check('test.zip','new')
                with open('test.zip','ab') as f:f.write(b'corrupt')
                with self.assertRaises(ValueError):check('test.zip')
            finally:os.chdir(ROOT)
if __name__=='__main__':unittest.main()
