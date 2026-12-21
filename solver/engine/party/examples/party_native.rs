//! Native JSON-lines adapter for party_parity.py.
use std::io::{self, BufRead};
fn main() {
    for line in io::stdin().lock().lines() {
        let parsed = serde_json::from_str(&line.unwrap()).map_err(|e| e.to_string());
        let result = parsed
            .and_then(|req| hsr_party::dispatch(&req))
            .unwrap_or_else(|error| serde_json::json!({"error":error}));
        println!("{}", result);
    }
}
