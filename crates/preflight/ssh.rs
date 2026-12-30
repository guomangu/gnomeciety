//! Pure SSH argument planning. Routing and execution remain separate.
use std::net::Ipv4Addr;
use std::path::{Component, Path};

fn allowed_address(address: &str, network: &str) -> bool {
    let Ok(ip) = address.parse::<Ipv4Addr>() else {
        return false;
    };
    let shared = matches!(ip.octets(), [100, 64..=127, _, _]);
    match network {
        "lan" => ip.is_private(),
        "wan" => ip.is_private() || shared,
        _ => false,
    }
}

fn valid_interface(name: &str) -> bool {
    name.len() <= 15
        && name.starts_with(|c: char| c.is_ascii_alphanumeric() || c == '_')
        && name
            .bytes()
            .all(|c| c.is_ascii_alphanumeric() || b"_.-".contains(&c))
}

fn valid_user(name: &str) -> bool {
    name.len() <= 64
        && name.starts_with(|c: char| c.is_ascii_alphabetic() || c == '_')
        && name
            .bytes()
            .all(|c| c.is_ascii_alphanumeric() || b"_-".contains(&c))
}

fn valid_key(key: &str) -> bool {
    let path = Path::new(key);
    path.is_absolute()
        && path.file_name().is_some()
        && !path.components().any(|c| c == Component::ParentDir)
        && !key.contains(['%', '$'])
        && !key.chars().any(char::is_control)
}

fn operation_known(op: &str) -> bool {
    matches!(
        op,
        "hello"
            | "status"
            | "catalog.list"
            | "workspaces.list"
            | "workspace.activate"
            | "app.prepare"
            | "view.open"
            | "subscribe"
    )
}

pub fn plan(fields: &[String]) -> Result<Vec<String>, &'static str> {
    let [mode, address, interface, user, network, control, waypipe, operation, grants] = fields
    else {
        return Err("DENIED");
    };
    if !allowed_address(address, network) || !valid_interface(interface) {
        return Err("ROUTE_MISMATCH");
    }
    // Consent is ephemeral on both desktops. This operation must never be a stored grant.
    if operation == "input.session" && (mode != "control" || network != "lan" || grants.is_empty())
    {
        return Err("DENIED");
    }
    if operation == "display.connect"
        && (mode != "control"
            || network != "lan"
            || !grants.split(',').any(|p| p == "workspaces.list"))
    {
        return Err("DENIED");
    }
    if operation == "pair.request"
        && (mode != "control"
            || network != "lan"
            || !grants
                .split(',')
                .any(|p| matches!(p, "workspaces.list" | "catalog.list")))
    {
        return Err("DENIED");
    }
    if !valid_user(user)
        || !valid_key(control)
        || (!matches!(
            operation.as_str(),
            "pair.request" | "display.connect" | "input.session"
        ) && !operation_known(operation))
        || (!grants.is_empty() && !grants.split(',').all(operation_known))
        || (!matches!(
            operation.as_str(),
            "hello" | "status" | "pair.request" | "display.connect" | "input.session"
        ) && !grants.split(',').any(|entry| entry == operation))
    {
        return Err("DENIED");
    }
    if (operation == "app.prepare" || !waypipe.is_empty())
        && (!valid_key(waypipe) || Path::new(control) == Path::new(waypipe))
    {
        return Err("DENIED");
    }
    let key = match mode.as_str() {
        "control" => control,
        "waypipe" if operation == "app.prepare" => waypipe,
        _ => return Err("DENIED"),
    };
    let mut args = vec![
        "-F",
        "/dev/null",
        "-a",
        "-T",
        "-B",
        interface.as_str(),
        "-oBatchMode=yes",
        "-oStrictHostKeyChecking=yes",
        "-oUpdateHostKeys=no",
        "-oConnectTimeout=8",
        "-oControlMaster=no",
        "-oIdentitiesOnly=yes",
        "-i",
        key,
    ]
    .into_iter()
    .map(String::from)
    .collect::<Vec<_>>();
    args.push(format!("{user}@{address}"));
    Ok(args)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn fields() -> Vec<String> {
        [
            "control",
            "192.168.250.2",
            "enp1s0",
            "tester",
            "lan",
            "/keys/control",
            "/keys/way pipe",
            "app.prepare",
            "catalog.list,app.prepare",
        ]
        .map(String::from)
        .to_vec()
    }

    #[test]
    fn input_session_is_local_control_only() {
        let mut input = fields();
        input[7] = "input.session".into();
        assert!(plan(&input).is_ok());
        for (index, value) in [(0, "waypipe"), (4, "wan"), (8, ""), (8, "input.session")] {
            let mut denied = input.clone();
            denied[index] = value.into();
            assert!(plan(&denied).is_err());
        }
    }

    #[test]
    fn destination_is_last_and_profiles_are_separate() {
        let mut input = fields();
        let control = plan(&input).unwrap();
        input[0] = "waypipe".into();
        let waypipe = plan(&input).unwrap();
        for (args, key) in [(&control, "/keys/control"), (&waypipe, "/keys/way pipe")] {
            assert_eq!(
                &args[args.len() - 3..],
                &["-i", key, "tester@192.168.250.2"]
            );
            assert!(args.contains(&"-oStrictHostKeyChecking=yes".into()));
            assert!(args.contains(&"-a".into()));
            assert!(args.contains(&"-oIdentitiesOnly=yes".into()));
        }
    }

    #[test]
    fn network_boundaries() {
        for ip in ["10.0.0.1", "172.16.0.1", "172.31.255.254", "192.168.0.2"] {
            assert!(allowed_address(ip, "lan") && allowed_address(ip, "wan"));
        }
        for ip in ["100.64.0.1", "100.127.255.254"] {
            assert!(!allowed_address(ip, "lan") && allowed_address(ip, "wan"));
        }
        for ip in [
            "100.63.255.255",
            "100.128.0.0",
            "172.32.0.1",
            "localhost",
            "127.0.0.1",
            "::1",
            "8.8.8.8",
        ] {
            assert!(!allowed_address(ip, "lan") && !allowed_address(ip, "wan"));
        }
    }

    #[test]
    fn reject_bad_profiles_and_missing_grants() {
        assert_eq!(plan(&[]), Err("DENIED"));
        for (index, bad) in [
            (0, "other"),
            (3, "-x"),
            (3, "u@h"),
            (5, ""),
            (6, ""),
            (6, "relative"),
            (6, "/keys/./control"),
            (6, "/keys/../control"),
            (6, "/keys/key\n"),
            (7, "hello2"),
            (8, "catalog.list"),
        ] {
            let mut input = fields();
            input[index] = bad.into();
            assert_eq!(plan(&input), Err("DENIED"));
        }
        for iface in ["", "-x", "a b", "a/b", "0123456789abcdef"] {
            let mut input = fields();
            input[2] = iface.into();
            assert_eq!(plan(&input), Err("ROUTE_MISMATCH"));
        }
    }

    #[test]
    fn hello_and_status_use_control_only() {
        for op in ["hello", "status"] {
            let mut input = fields();
            input[6].clear();
            input[7] = op.into();
            input[8].clear();
            assert!(plan(&input).is_ok());
            input[0] = "waypipe".into();
            assert_eq!(plan(&input), Err("DENIED"));
        }
    }
}
