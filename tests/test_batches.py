import sys, tempfile, shutil, unittest
from pathlib import Path
from contextlib import chdir
from unittest.mock import patch
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from common import ROOT, read, save, sha, ids, digest
from kitchen import compile_book, publish_local
from batches import scan, freeze
from references import latest

class Batches(unittest.TestCase):
    def test_safe_intake(self):
        with tempfile.TemporaryDirectory() as tmp,chdir(tmp):
            Path('photos').mkdir()
            save('archive/inventory.json',[])
            a=Path('photos/IMG_1001.JPG')
            b=Path('photos/IMG_1002.JPG')
            Image.new('RGB',(30,30),'white').save(a)
            self.assertEqual(len(scan()),1)
            self.assertEqual(read('archive/inventory.json'),[])
            scan(register=True)
            before=sha('archive/inventory.json')
            shutil.copyfile(a,b)
            with self.assertRaisesRegex(ValueError,'duplicates'):scan(register=True)
            Image.new('RGB',(30,30),'blue').save(a)
            with self.assertRaisesRegex(ValueError,'changed'):scan(register=True)
            self.assertEqual(sha('archive/inventory.json'),before)

    def test_add_reviewed_batch(self):
        # Replay a real reviewed card separately in an isolated copy of the pilot.
        with tempfile.TemporaryDirectory() as tmp,chdir(tmp):
            for directory in ['review','photos','archive','data/corrections','benchmarks/references']:
                path=Path(directory)
                path.parent.mkdir(exist_ok=True,parents=True)
                path.symlink_to(ROOT/path,target_is_directory=True)
            for path in ['data/people.json','data/kitchen-sources.json','data/companions.json']:
                save(path,read(ROOT/path))
            book=read(ROOT/'data/kitchen.json')
            docs=book['recipes']
            moved=next(d for d in docs if d['id']=='strawberry')
            docs.remove(moved)
            groups=read(ROOT/'config/groups.json')
            group=next(g for g in groups if g[1]==moved['groups'][0])
            groups.remove(group)
            save('config/groups.json',groups)
            old=[k for k in ids if k!='0494']
            reference=[latest(i) for i in old]
            book['reference']=digest(reference)[:16]
            save('benchmarks/frozen/'+book['reference']+'.json',reference)
            save('data/kitchen.json',book)
            target=Path('reader')
            with patch('kitchen.ids',old):
                first=compile_book()
                publish_local(first,target)
                before={p:sha(p) for p in (target/'recipes').glob('*.html')}
                batch=dict(reference=freeze(['0494']),recipes=[moved],groups=[group])
                save('data/batches/second.json',batch)
                second=compile_book()
                publish_local(second,target)
                self.assertTrue(all(sha(p)==checksum for p,checksum in before.items()))
                self.assertEqual(len(second['recipes']),len(first['recipes'])+1)
                self.assertIn('Strawberry Cake',(target/'Fairmont.html').read_text())
                self.assertTrue((target/'recipes/strawberry.html').is_file())
                save('data/batches/repeated.json',batch)
                with self.assertRaisesRegex(ValueError,'already included'):compile_book()

    def test_roles(self):
        book=compile_book()
        self.assertIn('Dorothy Preston',[p['name'] for p in book['people'].values()])
        self.assertFalse(book['writers'])
        self.assertEqual({doc['id'] for doc in book['recipes'] if any(
            link['person']=='dorothy-preston' and link['role']=='named' for link in doc['people'])},
            {'sloppy-joes','bakeless-rose'})
