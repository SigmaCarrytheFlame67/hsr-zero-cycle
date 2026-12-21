//! Test-only adapter for the shared tools/engine_run.cjs runner.
//! Production WebAssembly uses solver/engine/src/lib.rs.
use std::cell::RefCell;
thread_local! {static BYTES: RefCell<Vec<u8>>=const { RefCell::new(Vec::new()) };}
#[no_mangle]
pub extern "C" fn reserve(n: usize) -> *mut u8 {
    if n > 1024 * 1024 {
        return std::ptr::null_mut();
    }
    BYTES.with(|cell| {
        let mut b = cell.borrow_mut();
        b.resize(n, 0);
        b.as_mut_ptr()
    })
}
#[no_mangle]
pub extern "C" fn execute() -> usize {
    BYTES.with(|cell| {
        let result = serde_json::from_slice(&cell.borrow())
            .map_err(|e| e.to_string())
            .and_then(|req| hsr_teams::dispatch(&req))
            .unwrap_or_else(|error| serde_json::json!({"error":error}));
        let out = serde_json::to_vec(&result).unwrap();
        let len = out.len();
        *cell.borrow_mut() = out;
        len
    })
}
#[no_mangle]
pub extern "C" fn output() -> *const u8 {
    BYTES.with(|cell| cell.borrow().as_ptr())
}
