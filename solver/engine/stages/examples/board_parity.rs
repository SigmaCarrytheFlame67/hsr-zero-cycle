//! Standalone Wasm adapter for differential tests before linking the site.
use serde_json::{json, Value};
use std::cell::RefCell;
thread_local! {static BUFFER:RefCell<Vec<u8>>=const {RefCell::new(Vec::new())};}
#[no_mangle]
pub extern "C" fn reserve(n: usize) -> *mut u8 {
    if n > 1_048_576 {
        return std::ptr::null_mut();
    }
    BUFFER.with(|x| {
        let mut b = x.borrow_mut();
        b.resize(n, 0);
        b.as_mut_ptr()
    })
}
#[no_mangle]
pub extern "C" fn execute() -> usize {
    BUFFER.with(|x| {
        let mut b = x.borrow_mut();
        let result = serde_json::from_slice::<Value>(&b)
            .map_err(|e| e.to_string())
            .and_then(|req| match req["stage"].as_str() {
                Some("hoolay") => hsr_hoolay::dispatch(&req),
                _ => hsr_stages::dispatch(&req),
            })
            .unwrap_or_else(|error| json!({"error":error}));
        *b = serde_json::to_vec(&result).unwrap();
        b.len()
    })
}
#[no_mangle]
pub extern "C" fn output() -> *const u8 {
    BUFFER.with(|x| x.borrow().as_ptr())
}
