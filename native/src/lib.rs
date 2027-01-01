//! Read-only acceleration. Paths are selected and stamps checked by the indexer.
use pyo3::{exceptions::PyRuntimeError, prelude::*, types::PyBytes};
use rayon::prelude::*;
use sha2::{Digest, Sha256};
use std::fs::{File, OpenOptions};
use std::io::{self, Read, Seek, SeekFrom};
use std::path::{Path, PathBuf};

fn open(path: &Path) -> io::Result<File> {
    let mut options = OpenOptions::new();
    options.read(true);
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;
        options.custom_flags(0x00200000); // FILE_FLAG_OPEN_REPARSE_POINT
    }
    let file = options.open(path)?;
    let meta = file.metadata()?;
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        if meta.file_attributes() & 0x400 != 0 {
            return Err(io::ErrorKind::PermissionDenied.into());
        }
    }
    if !meta.is_file() {
        return Err(io::ErrorKind::InvalidInput.into());
    }
    Ok(file)
}

fn prefix(file: &mut File, limit: u64) -> io::Result<Vec<u8>> {
    let mut v = Vec::with_capacity(limit.min(file.metadata()?.len()) as usize);
    file.take(limit).read_to_end(&mut v)?;
    Ok(v)
}

fn hash(path: &Path, sample: bool, check: &Py<PyAny>) -> PyResult<Option<String>> {
    let Ok(mut f) = open(path) else { return Ok(None) };
    let mut h = Sha256::new();
    if sample {
        let Ok(meta) = f.metadata() else { return Ok(None) };
        let n = meta.len();
        let mut offsets = vec![0, (n/2).saturating_sub(2048), n.saturating_sub(4096)];
        offsets.sort_unstable();
        offsets.dedup();
        for offset in offsets {
            if f.seek(SeekFrom::Start(offset)).is_err() { return Ok(None); }
            let Ok(bytes) = prefix(&mut f,4096) else { return Ok(None) };
            h.update(bytes);
        }
    } else {
        let mut buf = vec![0u8; 256*1024];
        let mut since_check = 0;
        loop {
            let Ok(n) = f.read(&mut buf) else { return Ok(None) };
            if n==0 { break; }
            h.update(&buf[..n]);
            since_check += n;
            if since_check >= 4*1024*1024 {
                Python::with_gil(|py| check.call0(py).map(|_| ()))?;
                since_check = 0;
            }
        }
    }
    Ok(Some(format!("{:x}",h.finalize())))
}

#[pyclass(frozen)]
struct Engine {
    pool: rayon::ThreadPool,
}

#[pymethods]
impl Engine {
    #[new]
    fn new(workers: usize) -> PyResult<Self> {
        let pool = rayon::ThreadPoolBuilder::new()
            .num_threads(workers.clamp(1,16)).build()
            .map_err(|e| PyRuntimeError::new_err(e.to_string()))?;
        Ok(Self { pool })
    }

    fn prefixes(&self, py: Python<'_>, jobs: Vec<(PathBuf,bool)>) -> Vec<Option<Py<PyBytes>>> {
        let data: Vec<_> = py.allow_threads(|| self.pool.install(|| {
            jobs.par_iter().map(|(p,text)| {
                open(p).and_then(|mut f| prefix(&mut f,if *text {64000} else {16})).ok()
            }).collect()
        }));
        data.into_iter().map(|b| b.map(|v| PyBytes::new(py,&v).unbind())).collect()
    }

    fn hashes(&self, py: Python<'_>, paths: Vec<PathBuf>, sample: bool, check: Py<PyAny>)
        -> PyResult<Vec<Option<String>>> {
        py.allow_threads(|| self.pool.install(|| {
            paths.par_iter().map(|p| hash(p,sample,&check)).collect()
        }))
    }
}

#[pymodule]
fn sorter_native(m: &Bound<'_,PyModule>) -> PyResult<()> {
    m.add_class::<Engine>()
}
