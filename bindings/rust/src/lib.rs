//! Safe UTF-8 wrappers over VeinDB ABI v1 and v2. Link with libvein.so.
#[link(name = "vein")]
extern "C" {
    fn vein_v1_version() -> u32;
    fn vein_v1_create(path: *const u8, len: usize) -> i64;
    fn vein_v1_batch(path: *const u8, len: usize, input: *const u8, size: usize) -> i64;
    fn vein_v1_get(path: *const u8, len: usize, id: u64, out: *mut u8, cap: usize) -> i64;
    fn vein_v1_query(
        path: *const u8,
        len: usize,
        sql: *const u8,
        sql_len: usize,
        args: *const u8,
        args_len: usize,
        out: *mut u8,
        cap: usize,
    ) -> i64;
}

#[derive(Debug, Copy, Clone, PartialEq, Eq)]
pub struct Error(pub i64);

fn checked(n: i64) -> Result<(), Error> {
    if n > 0 {
        Ok(())
    } else {
        Err(Error(n))
    }
}

fn read(call: impl Fn(*mut u8, usize) -> i64) -> Result<String, Error> {
    let mut out = vec![0u8; 512];
    for _ in 0..4 {
        let n = call(out.as_mut_ptr(), out.len());
        checked(n)?;
        if n > 128 * 1024 * 1024 {
            return Err(Error(-12));
        }
        let size = n as usize;
        if size <= out.len() {
            out.truncate(size);
            return String::from_utf8(out).map_err(|_| Error(-9));
        }
        out.resize(size, 0);
    }
    Err(Error(-13))
}

pub struct Store(String);

impl Store {
    pub fn new(path: &str) -> Result<Self, Error> {
        if unsafe { vein_v1_version() } != 1 {
            return Err(Error(-4));
        }
        Ok(Self(path.to_owned()))
    }

    pub fn create(&self) -> Result<(), Error> {
        // SAFETY: v1 borrows the path only for the duration of this call.
        checked(unsafe { vein_v1_create(self.0.as_ptr(), self.0.len()) })
    }

    pub fn batch(&self, input: &str) -> Result<(), Error> {
        // SAFETY: both immutable strings remain live through the call.
        checked(unsafe {
            vein_v1_batch(self.0.as_ptr(), self.0.len(), input.as_ptr(), input.len())
        })
    }

    pub fn get(&self, id: u64) -> Result<String, Error> {
        // SAFETY: read supplies a fresh disjoint buffer, never retained by v1.
        read(|out, cap| unsafe { vein_v1_get(self.0.as_ptr(), self.0.len(), id, out, cap) })
    }

    pub fn query(&self, sql: &str, args: &str) -> Result<String, Error> {
        // SAFETY: the inputs are live and out is separately allocated by read.
        read(|out, cap| unsafe {
            vein_v1_query(
                self.0.as_ptr(),
                self.0.len(),
                sql.as_ptr(),
                sql.len(),
                args.as_ptr(),
                args.len(),
                out,
                cap,
            )
        })
    }
}

extern "C" {
    fn vein_v2_open_with(path: *const u8, len: usize, options: *const u8, size: usize) -> i64;
    fn vein_v2_open(path: *const u8, len: usize) -> i64;
    fn vein_v2_call(
        handle: u64,
        op: u64,
        arg: u64,
        input: *const u8,
        n: usize,
        args: *const u8,
        m: usize,
        out: *mut u8,
        cap: usize,
    ) -> i64;
}

/// A persistent writer or immutable reader. Drop discards uncommitted changes.
/// Use close to observe storage errors. Each method borrows the handle exclusively.
pub struct Session(u64);

impl Store {
    pub fn connect_with(&self, options: &str) -> Result<Session, Error> {
        // SAFETY: both borrowed spans live through the synchronous open.
        let id = unsafe {
            vein_v2_open_with(self.0.as_ptr(), self.0.len(), options.as_ptr(), options.len())
        };
        checked(id)?;
        Ok(Session(id as u64))
    }

    pub fn connect(&self) -> Result<Session, Error> {
        // SAFETY: the owner copies the path before returning.
        let id = unsafe { vein_v2_open(self.0.as_ptr(), self.0.len()) };
        checked(id)?;
        Ok(Session(id as u64))
    }
}

impl Session {
    fn call(
        &mut self,
        op: u64,
        arg: u64,
        data: &str,
        args: &str,
        out: &mut [u8],
    ) -> Result<u64, Error> {
        // SAFETY: the borrowed spans remain live until the worker replies.
        // Exclusive access also prevents a competing request during COPY.
        let n = unsafe {
            vein_v2_call(
                self.0,
                op,
                arg,
                data.as_ptr(),
                data.len(),
                args.as_ptr(),
                args.len(),
                out.as_mut_ptr(),
                out.len(),
            )
        };
        checked(n)?;
        Ok(n as u64)
    }
    fn read(&mut self, op: u64, arg: u64, data: &str, args: &str) -> Result<String, Error> {
        let n = self.call(op, arg, data, args, &mut [])?;
        let mut bytes = vec![0; n as usize];
        if self.call(13, 0, "", "", &mut bytes)? != n {
            return Err(Error(-13));
        }
        String::from_utf8(bytes).map_err(|_| Error(-9))
    }
    pub fn snapshot(&mut self) -> Result<Session, Error> {
        self.call(12, 0, "", "", &mut []).map(Session)
    }
    pub fn reserve_writes(&mut self, size: u64) -> Result<(), Error> {
        self.call(19, size, "", "", &mut []).map(drop)
    }
    /// Keep a token per client. Share a session through a mutex held for one request.
    pub fn begin_optimistic(&mut self) -> Result<u64, Error> {
        self.call(14, 0, "", "", &mut [])
    }
    pub fn optimistic_get(&mut self, token: u64, id: u64) -> Result<String, Error> {
        self.read(15, token, &id.to_string(), "")
    }
    pub fn optimistic_stage(&mut self, token: u64, batch: &str) -> Result<(), Error> {
        self.call(16, token, batch, "", &mut []).map(drop)
    }
    pub fn optimistic_commit(&mut self, token: u64) -> Result<(), Error> {
        self.call(17, token, "", "", &mut []).map(drop)
    }
    pub fn optimistic_rollback(&mut self, token: u64) -> Result<(), Error> {
        self.call(18, token, "", "", &mut []).map(drop)
    }
    pub fn begin(&mut self) -> Result<(), Error> {
        self.call(4, 0, "", "", &mut []).map(drop)
    }
    pub fn stage(&mut self, batch: &str) -> Result<(), Error> {
        self.call(5, 0, batch, "", &mut []).map(drop)
    }
    pub fn commit(&mut self) -> Result<(), Error> {
        self.call(6, 0, "", "", &mut []).map(drop)
    }
    pub fn rollback(&mut self) -> Result<(), Error> {
        self.call(7, 0, "", "", &mut []).map(drop)
    }
    pub fn get(&mut self, id: u64) -> Result<String, Error> {
        self.read(8, id, "", "")
    }
    pub fn query(&mut self, sql: &str, args: &str) -> Result<String, Error> {
        self.read(9, 0, sql, args)
    }
    pub fn cursor(&mut self, sql: &str, args: &str) -> Result<(), Error> {
        self.call(10, 0, sql, args, &mut []).map(drop)
    }
    pub fn next_page(&mut self, count: u64) -> Result<String, Error> {
        self.read(11, count, "", "")
    }
    /// Workflow replies are JSON, including scalar revision numbers.
    pub fn head(&mut self) -> Result<String, Error> {
        self.read(20, 0, "", "")
    }
    pub fn name_snapshot(&mut self, name: &str) -> Result<String, Error> {
        self.read(21, 0, name, "")
    }
    pub fn branch(&mut self, name: &str, from: &str) -> Result<String, Error> {
        self.read(22, 0, name, from)
    }
    pub fn edit_branch(&mut self, name: &str, delta: &str, cascade: bool) -> Result<String, Error> {
        self.read(23, u64::from(cascade), name, delta)
    }
    pub fn diff(&mut self, name: &str) -> Result<String, Error> {
        self.read(24, 0, name, "")
    }
    pub fn compare(&mut self, name: &str) -> Result<String, Error> {
        self.read(25, 0, name, "")
    }
    pub fn merge(&mut self, name: &str) -> Result<String, Error> {
        self.read(26, 0, name, "")
    }
    pub fn discard(&mut self, name: &str) -> Result<String, Error> {
        self.read(27, 0, name, "")
    }
    pub fn hybrid(&mut self, request: &str, values: &str) -> Result<String, Error> {
        self.read(28, 0, request, values)
    }
    pub fn changes(&mut self, after: u64, count: u64) -> Result<String, Error> {
        self.read(29, after, &count.to_string(), "")
    }
    /// The returned token belongs to this writer. Release it with unwatch.
    /// For mode "join", pass a grouped SELECT in request.sql and positional JSON args.
    pub fn watch(&mut self, request: &str, args: &str) -> Result<String, Error> {
        self.read(30, 0, request, args)
    }
    pub fn poll(&mut self, token: u64, count: u64) -> Result<String, Error> {
        self.read(31, token, &count.to_string(), "")
    }
    pub fn unwatch(&mut self, token: u64) -> Result<String, Error> {
        self.read(32, token, "", "")
    }
    pub fn remember(&mut self, memory: &str) -> Result<String, Error> {
        self.read(33, 0, memory, "")
    }
    pub fn recall(&mut self, query: &str) -> Result<String, Error> {
        self.read(34, 0, query, "")
    }
    pub fn retain_from(&mut self, revision: u64) -> Result<String, Error> {
        self.read(35, revision, "", "")
    }
    pub fn storage_stats(&mut self) -> Result<String, Error> {
        self.read(37, 0, "", "")
    }
    pub fn maintain(&mut self) -> Result<String, Error> {
        self.read(38, 0, "", "")
    }
    pub fn append_groups(&mut self, request: &str) -> Result<String, Error> {
        self.read(39, 0, request, "")
    }
    pub fn vector_search(&mut self, request: &str) -> Result<String, Error> {
        self.read(40, 0, request, "")
    }
    pub fn lexical_search(&mut self, request: &str) -> Result<String, Error> {
        self.read(41, 0, request, "")
    }
    pub fn as_of(&mut self, id: u64, revision: u64) -> Result<String, Error> {
        self.read(36, revision, &id.to_string(), "")
    }
    pub fn close(mut self) -> Result<(), Error> {
        let result = self.call(3, 0, "", "", &mut []).map(drop);
        self.0 = 0;
        result
    }
}

impl Drop for Session {
    fn drop(&mut self) {
        if self.0 != 0 {
            let _ = self.call(3, 0, "", "", &mut []);
        }
    }
}
