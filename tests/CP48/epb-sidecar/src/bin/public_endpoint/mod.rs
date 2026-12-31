//! Public rehearsal: explicit numeric IPv4 only. No scans, DNS, automatic dialing or wildcard binds.
use std::net::{Ipv4Addr, SocketAddrV4};
pub fn global(ip: Ipv4Addr) -> bool {
    let [a, b, c, _] = ip.octets();
    !(a == 0
        || a == 10
        || a == 127
        || a >= 224
        || (a == 100 && (64..=127).contains(&b))
        || (a == 169 && b == 254)
        || (a == 172 && (16..=31).contains(&b))
        || (a == 192 && (b == 168 || b == 0 && (c == 0 || c == 2) || b == 88 && c == 99))
        || (a == 198 && (b == 18 || b == 19 || b == 51 && c == 100))
        || (a == 203 && b == 0 && c == 113))
}
pub fn endpoint(a: SocketAddrV4, public: bool, binding: bool) -> bool {
    a.port() >= 1024
        && (a.ip().is_loopback() || (public && (global(*a.ip()) || binding && a.ip().is_private())))
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn conservative_public_policy() {
        for ip in [
            "0.0.0.0",
            "10.0.0.2",
            "100.64.0.1",
            "169.254.1.1",
            "192.0.2.1",
            "198.18.1.1",
            "198.51.100.1",
            "203.0.113.1",
            "224.1.1.1",
            "240.0.0.1",
        ] {
            assert!(!global(ip.parse().unwrap()));
        }
        // Metadata only, never contacted.
        assert!(global("1.2.3.4".parse().unwrap()));
        assert!(!endpoint("1.2.3.4:39656".parse().unwrap(), false, false));
        assert!(endpoint("1.2.3.4:39656".parse().unwrap(), true, false));
        assert!(endpoint("10.0.0.2:39656".parse().unwrap(), true, true));
        assert!(!endpoint("10.0.0.2:39656".parse().unwrap(), true, false));
        assert!(!endpoint("0.0.0.0:39656".parse().unwrap(), true, true));
        assert!(endpoint("127.0.0.1:39656".parse().unwrap(), true, false));
    }
}
