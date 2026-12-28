//! Local socket reachability only, without authentication or protocol messages.
use std::env;
use std::io::ErrorKind;
use std::os::unix::net::UnixStream;
use std::path::{Path, PathBuf};
use std::sync::mpsc;
use std::thread;
use std::time::Duration;

fn classify(kind: ErrorKind) -> &'static str {
    match kind {
        ErrorKind::PermissionDenied => "blocked",
        ErrorKind::NotFound | ErrorKind::ConnectionRefused => "absent",
        _ => "unknown",
    }
}

fn probe(path: PathBuf) -> &'static str {
    if !path.is_absolute() {
        return "unknown";
    }
    // Bound the diagnostic even when the listen backlog is saturated.
    let (tx, rx) = mpsc::channel();
    let worker = thread::Builder::new().spawn(move || {
        let result = match UnixStream::connect(path) {
            Ok(_) => "available",
            Err(error) => classify(error.kind()),
        };
        let _ = tx.send(result);
    });
    if worker.is_err() {
        return "unknown";
    }
    rx.recv_timeout(Duration::from_millis(500))
        .unwrap_or("unknown")
}

fn runtime(name: &str) -> PathBuf {
    PathBuf::from(env::var_os("XDG_RUNTIME_DIR").unwrap_or_default()).join(name)
}

fn bus_path(address: &str) -> Option<&str> {
    let fields = address.strip_prefix("unix:path=")?;
    if fields.contains([';', '%']) {
        return None;
    }
    let path = fields.split(',').next()?;
    Path::new(path).is_absolute().then_some(path)
}

pub fn bus() -> &'static str {
    match env::var("DBUS_SESSION_BUS_ADDRESS") {
        Ok(address) => bus_path(&address).map_or("unknown", |p| probe(p.into())),
        Err(env::VarError::NotPresent) => probe(runtime("bus")),
        Err(_) => "unknown",
    }
}

pub fn wayland() -> &'static str {
    if env::var_os("WAYLAND_SOCKET").is_some() {
        return "unknown";
    }
    match env::var("WAYLAND_DISPLAY") {
        Ok(name) if !name.is_empty() => probe(runtime(&name)),
        Err(env::VarError::NotPresent) => probe(runtime("wayland-0")),
        _ => "unknown",
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn addresses() {
        assert_eq!(
            bus_path("unix:path=/run/user/1/bus,guid=test"),
            Some("/run/user/1/bus")
        );
        for value in [
            "tcp:host=example",
            "unix:path=a",
            "unix:path=/a;unix:path=/b",
        ] {
            assert_eq!(bus_path(value), None);
        }
        assert_eq!(runtime("/wayland-test"), Path::new("/wayland-test"));
    }

    #[test]
    fn statuses() {
        assert_eq!(classify(ErrorKind::PermissionDenied), "blocked");
        assert_eq!(classify(ErrorKind::ConnectionRefused), "absent");
        assert_eq!(probe("relative".into()), "unknown");
        assert!(matches!(
            probe("/dev/null/nonexistent".into()),
            "unknown" | "blocked" | "absent"
        ));
    }
}
