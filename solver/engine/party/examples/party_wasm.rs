//! Parity adapter. Only the main engine publishes a production Wasm module.
use hsr_party::run;
mod wasm {
    use std::cell::RefCell;
    thread_local! {
        static BUFFER:RefCell<Vec<u8>>=const {RefCell::new(Vec::new())};
    }

    /// The host copies one request into this allocation, then calls execute.
    #[no_mangle]
    pub extern "C" fn reserve(len: usize) -> *mut u8 {
        if len > 1024 * 1024 {
            return std::ptr::null_mut();
        }
        BUFFER.with(|cell| {
            let mut b = cell.borrow_mut();
            b.resize(len, 0);
            b.as_mut_ptr()
        })
    }

    #[no_mangle]
    pub extern "C" fn execute() -> usize {
        BUFFER.with(|cell| {
            let response = super::run(&cell.borrow());
            let len = response.len();
            *cell.borrow_mut() = response;
            len
        })
    }

    /// The result is valid until the next request on this worker.
    #[no_mangle]
    pub extern "C" fn output() -> *const u8 {
        BUFFER.with(|cell| cell.borrow().as_ptr())
    }
}
