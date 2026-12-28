//! Read-only diagnostics and local OpenSSH argument planning.
mod session;
mod ssh;

use std::env;
use std::fs::{self, File};
use std::io::{self, ErrorKind, Read, Write};
use std::os::unix::fs::{FileTypeExt, PermissionsExt};
use std::path::Path;
use std::process::{Command, Stdio};
use std::thread;
use std::time::{Duration, Instant};

type Status = &'static str;

fn failure(error: io::Error) -> Status {
    match error.kind() {
        ErrorKind::NotFound => "absent",
        ErrorKind::PermissionDenied => "blocked",
        _ => "unknown",
    }
}

fn tool(name: &str) -> Status {
    let Some(path) = env::var_os("PATH") else {
        return "unknown";
    };
    let mut status = "absent";
    for dir in env::split_paths(&path).filter(|p| p.is_absolute()) {
        match dir.join(name).metadata() {
            Ok(meta) if meta.is_file() && meta.permissions().mode() & 0o111 != 0 => {
                return "available";
            }
            Ok(_) => status = "blocked",
            Err(e) if e.kind() == ErrorKind::NotFound => (),
            Err(e) => status = failure(e),
        }
    }
    status
}

fn netlink() -> Status {
    // No addresses, interface names or diagnostics are retained, even on error.
    let mut child = match Command::new("/usr/bin/ip")
        .args(["-j", "-4", "addr", "show"])
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
    {
        Ok(child) => child,
        Err(e) => return failure(e),
    };
    let deadline = Instant::now() + Duration::from_secs(2);
    loop {
        match child.try_wait() {
            Ok(Some(code)) if code.success() => return "available",
            Ok(Some(code)) if code.code().is_some() => return "blocked",
            Ok(None) if Instant::now() < deadline => thread::sleep(Duration::from_millis(10)),
            _ => {
                let _ = child.kill();
                let _ = child.wait();
                return "unknown";
            }
        }
    }
}

fn render(dir: &Path) -> Status {
    let entries = match fs::read_dir(dir) {
        Ok(entries) => entries,
        Err(e) => return failure(e),
    };
    let mut status = "absent";
    for entry in entries {
        let entry = match entry {
            Ok(entry) => entry,
            Err(e) => {
                status = failure(e);
                continue;
            }
        };
        let name = entry.file_name();
        let Some(suffix) = name.to_str().and_then(|s| s.strip_prefix("renderD")) else {
            continue;
        };
        if suffix.is_empty() || !suffix.bytes().all(|c| c.is_ascii_digit()) {
            continue;
        }
        match entry.file_type() {
            Ok(kind) if kind.is_char_device() => match File::open(entry.path()) {
                Ok(_) => return "available",
                Err(e) => status = failure(e),
            },
            Ok(_) => (),
            Err(e) => status = failure(e),
        }
    }
    status
}

fn ssh_plan(input: impl Read, mut output: impl Write) -> Result<(), &'static str> {
    const MAX: u64 = 16_384;
    let mut frame = String::new();
    let bytes = input
        .take(MAX + 1)
        .read_to_string(&mut frame)
        .map_err(|_| "DENIED")?;
    if bytes as u64 > MAX {
        return Err("DENIED");
    }
    let fields: Vec<_> = frame
        .strip_suffix('\0')
        .ok_or("DENIED")?
        .split('\0')
        .map(str::to_owned)
        .collect();
    if fields.len() != 9 {
        return Err("DENIED");
    }
    for arg in ssh::plan(&fields)? {
        output
            .write_all(arg.as_bytes())
            .and_then(|_| output.write_all(&[0]))
            .map_err(|_| "DENIED")?;
    }
    Ok(())
}

fn main() {
    let mut args = env::args_os().skip(1);
    if let Some(command) = args.next() {
        let result = if command == "ssh-plan" && args.next().is_none() {
            ssh_plan(io::stdin().lock(), io::stdout().lock())
        } else {
            Err("DENIED")
        };
        if let Err(code) = result {
            eprintln!("{code}");
            std::process::exit(2);
        }
        return;
    }
    println!(
        concat!(
            r#"{{"schema":1,"bus":"{}","wayland":"{}","netlink":"{}","render":"{}","#,
            r#""tools":{{"ip":"{}","ssh":"{}","waypipe":"{}"}}}}"#
        ),
        session::bus(),
        session::wayland(),
        netlink(),
        render(Path::new("/dev/dri")),
        tool("ip"),
        tool("ssh"),
        tool("waypipe"),
    );
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn invalid_frames_are_rejected_before_output() {
        for bad in [vec![0; 8], vec![0; 10], vec![255; 9], vec![65; 16385]] {
            let mut out = Vec::new();
            assert_eq!(ssh_plan(bad.as_slice(), &mut out), Err("DENIED"));
            assert!(out.is_empty());
        }
    }

    #[test]
    fn errors_are_anonymous_and_distinct() {
        assert_eq!(
            failure(io::Error::new(ErrorKind::PermissionDenied, "private")),
            "blocked"
        );
        assert_eq!(failure(ErrorKind::NotFound.into()), "absent");
        assert_eq!(failure(ErrorKind::TimedOut.into()), "unknown");
    }

    #[test]
    fn missing_render_directory_is_not_a_gpu() {
        assert_eq!(render(Path::new("/dev/null/no-device")), "unknown");
        assert_eq!(render(Path::new("/proc/self/dd-missing")), "absent");
    }
}
