//! Development-only JSONL runner for native differential tests.
use serde_json::{json, Value};
use std::io::{self, BufRead};
fn main() {
    for line in io::stdin().lock().lines().map_while(Result::ok) {
        let response = serde_json::from_str::<Value>(&line)
            .map_err(|e| e.to_string())
            .and_then(|req| hsr_hoolay::dispatch(&req))
            .unwrap_or_else(|error| json!({"error":error}));
        println!("{response}");
    }
}
