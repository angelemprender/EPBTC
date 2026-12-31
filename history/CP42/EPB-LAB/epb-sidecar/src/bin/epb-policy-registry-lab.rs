//! Private-lab registry conformance probe, no secrets, network or writes.
use epb_sidecar::policy_v2::{check_creation, Suite};
fn main() {
    for h in 0..=280 {
        for id in [0u8, 1, 2, 3, 4, 255] {
            let mut program = vec![0x52, 0x21, id];
            program.extend([0; 32]);
            println!("{h},{id},{}", u8::from(check_creation(&program, h).is_ok()));
        }
    }
    for id in 0..=255 {
        let mut program = vec![0x52, 0x21, id];
        program.extend([0; 32]);
        println!(
            "300,{id},{}",
            u8::from(check_creation(&program, 300).is_ok())
        );
    }
    for s in Suite::ALL {
        let (pk, sig) = s.lengths();
        println!("size,{},{pk},{sig}", s as u8);
    }
}
