//! Local capability checks. Only fixed status strings leave the process.
mod session;

use std::env;
use std::fs::{self, File};
use std::io::{self, ErrorKind};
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

fn main() {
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
    fn errors_are_anonymous_and_distinct() {
        assert_eq!(failure(io::Error::new(ErrorKind::PermissionDenied, "private")), "blocked");
        assert_eq!(failure(ErrorKind::NotFound.into()), "absent");
        assert_eq!(failure(ErrorKind::TimedOut.into()), "unknown");
    }

    #[test]
    fn missing_render_directory_is_not_a_gpu() {
        assert_eq!(render(Path::new("/dev/null/no-device")), "unknown");
        assert_eq!(render(Path::new("/proc/self/dd-missing")), "absent");
    }
}
