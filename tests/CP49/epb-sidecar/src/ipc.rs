//! Versioned, size-bounded, read-only control plane, separate process. No Bitcoin admin methods.
use crate::{
    chain::{Observer, Source},
    merkle, Error, Result, MAX_FRAME,
};
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use serde_json::{json, Value};
use std::io::{Read, Write};
pub const VERSION: u16 = 1;
#[derive(Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Request {
    pub version: u16,
    pub id: u64,
    pub command: Command,
}
#[derive(Debug, Serialize, Deserialize)]
#[serde(tag = "op", rename_all = "snake_case", deny_unknown_fields)]
pub enum Command {
    Status {},
    Refresh {},
    Header { height: u32 },
    Proof { height: u32 },
}
#[derive(Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Response {
    pub version: u16,
    pub id: u64,
    pub ok: bool,
    pub result: Value,
}
pub fn read<T: DeserializeOwned>(mut stream: impl Read) -> Result<T> {
    let mut len = [0; 4];
    stream.read_exact(&mut len)?;
    let n = u32::from_be_bytes(len) as usize;
    if n == 0 || n > MAX_FRAME {
        return Err(Error::Invalid("frame length"));
    }
    let mut bytes = vec![0; n];
    stream.read_exact(&mut bytes)?;
    Ok(serde_json::from_slice(&bytes)?)
}
pub fn write<T: Serialize>(mut stream: impl Write, value: &T) -> Result<()> {
    let bytes = serde_json::to_vec(value)?;
    if bytes.is_empty() || bytes.len() > MAX_FRAME {
        return Err(Error::Invalid("frame length"));
    }
    stream.write_all(&(bytes.len() as u32).to_be_bytes())?;
    stream.write_all(&bytes)?;
    stream.flush()?;
    Ok(())
}
fn execute(req: &Request, obs: &mut Observer, source: &impl Source) -> Result<Value> {
    if req.version != VERSION {
        return Err(Error::Scope);
    }
    match req.command {
        Command::Refresh {} => Ok(serde_json::to_value(obs.reconcile(source)?)?),
        Command::Status {} => Ok(match obs.snapshot() {
            None => json!({"state":"uninitialized","consensus_authority":false}),
            Some(s) => {
                json!({"state":"observed","genesis":s.genesis,"tip":s.headers.last(),"revision":s.revision,"root":s.root,"window":s.headers.len(),"consensus_authority":false})
            }
        }),
        Command::Header { height } => {
            let s = obs.snapshot().ok_or(Error::Source)?;
            let h = s
                .headers
                .iter()
                .find(|h| h.height == height)
                .ok_or(Error::Invalid("outside retained window"))?;
            Ok(json!(h))
        }
        Command::Proof { height } => {
            let s = obs.snapshot().ok_or(Error::Source)?;
            let i = s
                .headers
                .iter()
                .position(|h| h.height == height)
                .ok_or(Error::Invalid("outside retained window"))?;
            let leaves: Vec<_> = s.headers.iter().map(|h| h.commitment()).collect();
            Ok(
                json!({"observation_root":s.root,"genesis":s.genesis,"first_height":s.headers[0].height,"tree_root":merkle::root(&leaves)?,"header":s.headers[i],"proof":merkle::proof(&leaves,i)?}),
            )
        }
    }
}
pub fn dispatch(req: Request, obs: &mut Observer, source: &impl Source) -> Response {
    let r = execute(&req, obs, source);
    match r {
        Ok(v) => Response {
            version: VERSION,
            id: req.id,
            ok: true,
            result: v,
        },
        Err(e) => Response {
            version: VERSION,
            id: req.id,
            ok: false,
            result: json!({"error":match e{Error::Scope=>"incompatible_scope",Error::Invalid(_)=>"invalid_request",_=>"source_unavailable"}}),
        },
    }
}
#[cfg(unix)]
pub fn serve(socket: &std::path::Path, obs: &mut Observer, source: &impl Source) -> Result<()> {
    use std::{
        fs,
        os::unix::{fs::PermissionsExt, net::UnixListener},
        time::Duration,
    };
    let parent = socket.parent().ok_or(Error::Invalid("socket path"))?;
    let meta = fs::symlink_metadata(parent)?;
    if !socket.is_absolute()
        || !meta.is_dir()
        || meta.file_type().is_symlink()
        || meta.permissions().mode() & 0o077 != 0
        || fs::symlink_metadata(socket).is_ok()
    {
        return Err(Error::Invalid(
            "socket requires new path in private 0700 directory",
        ));
    }
    let snapshot = obs.snapshot().ok_or(Error::Source)?;
    let mut journal =
        crate::audit::Journal::open(&parent.join("observations.jsonl"), snapshot.genesis)?;
    journal.append_observation(snapshot)?;
    let listener = UnixListener::bind(socket)?;
    fs::set_permissions(socket, fs::Permissions::from_mode(0o600))?;
    // Do not silently remove existing sockets or fall back to TCP. Restart with a new, verified path.
    for stream in listener.incoming() {
        let mut stream = stream?;
        stream.set_read_timeout(Some(Duration::from_secs(2)))?;
        stream.set_write_timeout(Some(Duration::from_secs(2)))?;
        if let Ok(req) = read::<Request>(&mut stream) {
            let response = dispatch(req, obs, source);
            if response.ok {
                if let Some(snapshot) = obs.snapshot() {
                    journal.append_observation(snapshot)?;
                }
            }
            let _ = write(&mut stream, &response);
        }
    }
    Ok(())
}
