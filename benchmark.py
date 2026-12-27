from indexer import *
import tempfile,sys
if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=Path.cwd().parent) as t:
        p=Path(t)
        src=p/'inventaire'
        src.mkdir()
        for i in range(int(sys.argv[1])):
            folder=src/str(i//1000)
            if i%1000==0: folder.mkdir()
            (folder/f'{i}.txt').write_text(f'Essai {i:09d}')
        for label in ('Premier passage','Cache'):
            start=time.monotonic()
            errors=scan(p/'db',[src],{},Control())
            print(label,sys.argv[1],round(time.monotonic()-start,2),len(errors),flush=True)