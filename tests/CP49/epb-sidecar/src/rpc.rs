//! Fixed, read-only Bitcoin CLI subprocess adapter. No shell, no generic RPC method.
//! Only explicitly supplied lab datadir, loopback and regtest. Restrict RPC credential separately.
use crate::{
    chain::{Header, Source},
    parse_hash, Error, Hash, Result,
};
use serde_json::Value;
use std::{
    io::Read,
    path::{Path, PathBuf},
    process::{Command, Stdio},
    thread,
    time::{Duration, Instant},
};
pub struct BitcoinCli {
    exe: PathBuf,
    datadir: PathBuf,
    port: u16,
}
impl BitcoinCli {
    pub fn new(exe: &Path, datadir: &Path, port: u16) -> Result<Self> {
        if port == 0 {
            return Err(Error::Invalid("port"));
        }
        Ok(Self {
            exe: exe.canonicalize()?,
            datadir: datadir.canonicalize()?,
            port,
        })
    }
    fn call(&self, method: &'static str, args: &[String]) -> Result<Value> {
        debug_assert!(matches!(
            method,
            "getblockchaininfo" | "getblockhash" | "getblockheader"
        ));
        let mut child = Command::new(&self.exe)
            .arg("-regtest")
            .arg("-rpcconnect=127.0.0.1")
            .arg(format!("-rpcport={}", self.port))
            .arg("-rpcclienttimeout=5")
            .arg(format!("-datadir={}", self.datadir.display()))
            .arg(method)
            .args(args)
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .spawn()?;
        let stdout = child.stdout.take().ok_or(Error::Source)?;
        let reader = thread::spawn(move || {
            let mut bytes = vec![];
            stdout
                .take((crate::MAX_FRAME + 1) as u64)
                .read_to_end(&mut bytes)
                .map(|_| bytes)
        });
        let deadline = Instant::now() + Duration::from_secs(8);
        let status = loop {
            if let Some(s) = child.try_wait()? {
                break s;
            }
            if Instant::now() >= deadline {
                let _ = child.kill();
                let _ = child.wait();
                let _ = reader.join();
                return Err(Error::Source);
            }
            thread::sleep(Duration::from_millis(10));
        };
        let output = reader.join().map_err(|_| Error::Source)??;
        if !status.success() || output.len() > crate::MAX_FRAME {
            return Err(Error::Source);
        }
        if method == "getblockhash" {
            let x = std::str::from_utf8(&output)
                .map_err(|_| Error::Source)?
                .trim();
            parse_hash(x)?;
            return Ok(Value::String(x.to_owned()));
        }
        Ok(serde_json::from_slice(&output)?)
    }
}
fn hash(v: &Value, key: &str) -> Result<Hash> {
    parse_hash(v.get(key).and_then(Value::as_str).ok_or(Error::Source)?)
}
fn height(v: &Value, key: &str) -> Result<u32> {
    u32::try_from(v.get(key).and_then(Value::as_u64).ok_or(Error::Source)?)
        .map_err(|_| Error::Source)
}
impl Source for BitcoinCli {
    fn tip(&self) -> Result<(u32, Hash)> {
        let v = self.call("getblockchaininfo", &[])?;
        if v.get("chain").and_then(Value::as_str) != Some("regtest") {
            return Err(Error::Scope);
        }
        Ok((height(&v, "blocks")?, hash(&v, "bestblockhash")?))
    }
    fn header(&self, h: u32) -> Result<Header> {
        let id = self.call("getblockhash", &[h.to_string()])?;
        let s = id.as_str().ok_or(Error::Source)?;
        let v = self.call("getblockheader", &[s.to_owned()])?;
        let found = height(&v, "height")?;
        let result = hash(&v, "hash")?;
        if found != h || result != parse_hash(s)? {
            return Err(Error::Source);
        }
        Ok(Header {
            height: h,
            hash: result,
            parent: if h == 0 {
                [0; 32]
            } else {
                hash(&v, "previousblockhash")?
            },
            tx_root: hash(&v, "merkleroot")?,
        })
    }
}
