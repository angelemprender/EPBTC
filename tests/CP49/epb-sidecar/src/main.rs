use epb_sidecar::{
    chain::Observer,
    ipc::{self, Command, Request, Response},
    parse_hash,
    rpc::BitcoinCli,
    Error, Result,
};
use std::{env, path::Path};
fn run() -> Result<()> {
    let a: Vec<String> = env::args().collect();
    match a.get(1).map(String::as_str) {
        Some("observe-once") | Some("serve") => {
            let is_serve = a[1] == "serve";
            if a.len() != 6 + usize::from(is_serve) {
                return Err(Error::Invalid("observe-once <bitcoin-cli> <datadir> <rpc-port> <expected-genesis>; serve adds <absolute socket path>"));
            }
            let port = a[4].parse().map_err(|_| Error::Invalid("rpc port"))?;
            let src = BitcoinCli::new(Path::new(&a[2]), Path::new(&a[3]), port)?;
            let mut observer = Observer::new(parse_hash(&a[5])?);
            observer.reconcile(&src)?;
            if is_serve {
                ipc::serve(Path::new(&a[6]), &mut observer, &src)?;
            } else {
                println!(
                    "{}",
                    serde_json::to_string_pretty(&observer.snapshot().ok_or(Error::Source)?)?
                );
            }
        }
        Some("query") => {
            if a.len() < 4 || a.len() > 5 {
                return Err(Error::Invalid(
                    "query <socket> status|refresh|header|proof [height]",
                ));
            }
            let cmd = match a[3].as_str() {
                "status" if a.len() == 4 => Command::Status {},
                "refresh" if a.len() == 4 => Command::Refresh {},
                "header" | "proof" if a.len() == 5 => {
                    let height = a[4].parse().map_err(|_| Error::Invalid("height"))?;
                    if a[3] == "header" {
                        Command::Header { height }
                    } else {
                        Command::Proof { height }
                    }
                }
                _ => return Err(Error::Invalid("method")),
            };
            let mut socket = std::os::unix::net::UnixStream::connect(&a[2])?;
            socket.set_read_timeout(Some(std::time::Duration::from_secs(30)))?;
            socket.set_write_timeout(Some(std::time::Duration::from_secs(2)))?;
            ipc::write(
                &mut socket,
                &Request {
                    version: ipc::VERSION,
                    id: 1,
                    command: cmd,
                },
            )?;
            let r: Response = ipc::read(&mut socket)?;
            if r.version != ipc::VERSION || r.id != 1 {
                return Err(Error::Scope);
            }
            println!("{}", serde_json::to_string_pretty(&r)?);
            if !r.ok {
                return Err(Error::Source);
            }
        }
        _ => return Err(Error::Invalid("EPB LAB only: observe-once, serve, query")),
    }
    Ok(())
}
fn main() {
    if let Err(e) = run() {
        eprintln!("EPB laboratory: {e}");
        std::process::exit(1);
    }
}
