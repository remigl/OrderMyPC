"""Mesure synthétique depuis la racine du projet. Aucune donnée utilisateur."""
import sys
import tempfile
import time
from pathlib import Path
from statistics import median

if __name__=='__main__':
    if '--baseline' in sys.argv:
        sys.path.insert(0,str(Path('build/reference').resolve()))
    import indexer as ix
    count=int(sys.argv[1])
    rounds=int(sys.argv[2]) if len(sys.argv)>2 and sys.argv[2].isdigit() else 1
    workers=ix.worker_count(2) if hasattr(ix,'worker_count') else 4
    print('version', '0.2.4' if '--baseline' in sys.argv else '0.3.1',
          'workers',workers,'rust',bool(getattr(ix,'Engine',None)),flush=True)
    with tempfile.TemporaryDirectory(dir=Path.cwd().parent) as t:
        root=Path(t)
        src=root/'inventaire'
        for i in range(count):
            folder=src/str(i//1000)
            if i%1000==0: folder.mkdir(parents=True)
            if i%2:
                (folder/f'{i}.txt').write_bytes(f'Essai {i:09d}'.encode())
            else:
                (folder/f'{i}.bin').write_bytes((i//4).to_bytes(4,'little')*4096)
        results={'cold':[],'warm':[],'cleanup':[]}
        for j in range(rounds):
            for label,times in results.items():
                opt=dict(workers=workers)
                if label=='cleanup': opt['inventory']=[]
                start=time.perf_counter()
                errors=ix.scan(root/f'db{j}',[src],opt,ix.Control())
                times.append(time.perf_counter()-start)
                assert not errors,errors[:1]
                if label=='cleanup': assert len(opt['inventory'])==count
                else:
                    c=ix.connect(root/f'db{j}')
                    n,dups=c.execute('SELECT count(*),sum(dup) FROM files').fetchone()
                    c.close()
                    assert n==count and dups==2*(count//4)+(2 if count%4==3 else 0),(n,dups)
        for label,times in results.items():
            print('BENCH',label,count,round(median(times),3),'seconds',flush=True)
