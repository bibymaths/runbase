//! Example cargo tool: word statistics for a text.
//!
//!     word-stats --text "some text"
//!
//! Writes stats.json in the current folder (the job's working folder).

use std::env;
use std::fs;
use std::process::ExitCode;

fn main() -> ExitCode {
    let args: Vec<String> = env::args().skip(1).collect();
    let mut text = None;
    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--text" if i + 1 < args.len() => {
                text = Some(args[i + 1].clone());
                i += 2;
            }
            other => {
                eprintln!("unknown option: {other}");
                return ExitCode::from(2);
            }
        }
    }
    let Some(text) = text else {
        eprintln!("usage: word-stats --text TEXT");
        return ExitCode::from(2);
    };

    let words: Vec<&str> = text.split_whitespace().collect();
    // The first of the longest words.
    let longest = words.iter().fold("", |best, w| {
        if w.chars().count() > best.chars().count() { w } else { best }
    });
    let json = format!(
        "{{\"words\": {}, \"characters\": {}, \"longest\": \"{}\"}}\n",
        words.len(),
        text.chars().count(),
        longest.replace('\\', "\\\\").replace('"', "\\\"")
    );
    if let Err(err) = fs::write("stats.json", json) {
        eprintln!("cannot write stats.json: {err}");
        return ExitCode::FAILURE;
    }
    println!("{} words", words.len());
    ExitCode::SUCCESS
}
