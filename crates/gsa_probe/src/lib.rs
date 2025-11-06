// GSA Probe library - shared analysis logic for CLI and WASM

pub mod analysis;

#[cfg(feature = "wasm")]
use wasm_bindgen::prelude::*;

#[cfg(feature = "wasm")]
#[wasm_bindgen]
pub fn analyze(json_str: String) -> String {
    match analysis::run_analysis(&json_str) {
        Ok(summary_json) => summary_json,
        Err(e) => format!(r#"{{"error": "{}"}}"#, e),
    }
}
