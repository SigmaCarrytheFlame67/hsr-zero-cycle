//! Public browser ABI. Only complete jobs cross the worker boundary.
use serde_json::{json, Value};
mod equipment;
mod investments;

pub fn dispatch(req: &Value) -> Result<Value, String> {
    if !req.is_object() {
        return Err("Expected a job object".into());
    }
    if req["op"] == "resume"
        && (req.get("seed").is_none()
            || req["path"].as_array().is_none()
            || req.get("verify").is_some_and(|v| v != 0))
    {
        return Err(
            "Resume needs a seed, a legal input prefix and zero verification trials".into(),
        );
    }
    if req.get("roll_change").is_some()
        && req["team"].as_str().unwrap_or("evanescia") != "evanescia"
    {
        return Err("Damage roll changes require the Evanescia team".into());
    }
    if req["op"] == "alternatives" {
        return investments::alternatives(req);
    }
    if req["op"] == "variants" {
        return equipment::variants(req);
    }
    if matches!(req["op"].as_str(), Some("build" | "tune" | "breakpoints")) {
        return hsr_relics::dispatch(req);
    }
    match req["stage"].as_str().unwrap_or("pompom") {
        "pompom" => match req["team"].as_str().unwrap_or("evanescia") {
            "evanescia" => hsr_pompom::dispatch(req),
            "party" => hsr_party::dispatch(req),
            "silver-wolf" | "nova" | "waveflair" => hsr_teams::dispatch(req),
            _ => Err("Unknown King Pom-Pom preset".into()),
        },
        "hoolay" | "swarm-nightmare" | "lance-of-fury" | "yabuli" if req["team"] == "party" => {
            hsr_party::dispatch(req)
        }
        "hoolay" | "swarm-nightmare" | "lance-of-fury" | "yabuli" if req["team"] == "evanescia" => {
            hsr_pompom::dispatch(req)
        }
        "hoolay" | "swarm-nightmare" | "lance-of-fury" | "yabuli"
            if matches!(
                req["team"].as_str(),
                Some("silver-wolf" | "nova" | "waveflair")
            ) =>
        {
            hsr_teams::dispatch(req)
        }
        "hoolay" if req["shared_shadow"] == true => {
            hsr_hoolay::run_stage(req, hsr_stages::stage_for_party("hoolay", None)?)
        }
        "hoolay" => hsr_hoolay::dispatch(req),
        "swarm-nightmare" | "lance-of-fury" | "yabuli" => hsr_stages::dispatch(req),
        _ => Err("Unknown stage".into()),
    }
}

pub fn run(input: &[u8]) -> Vec<u8> {
    let parsed = serde_json::from_slice::<Value>(input).map_err(|e| e.to_string());
    let result = parsed
        .and_then(|req| dispatch(&req))
        .unwrap_or_else(|error| json!({"error":error}));
    serde_json::to_vec(&result).expect("JSON response")
}

#[cfg(target_arch = "wasm32")]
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
