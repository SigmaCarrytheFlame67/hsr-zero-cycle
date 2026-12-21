use super::dispatch;
use serde_json::{json, Value};
pub fn run(input: &[u8]) -> Vec<u8> {
    let parsed = serde_json::from_slice::<Value>(input).map_err(|e| e.to_string());
    let result = parsed
        .and_then(|req| dispatch(&req))
        .unwrap_or_else(|error| json!({"error":error}));
    serde_json::to_vec(&result).expect("JSON response")
}
