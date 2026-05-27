use std::sync::{Arc, Mutex};
use std::process::{Command, Child};
use tauri::Manager;

#[derive(Clone)]
struct PythonState {
    child: Arc<Mutex<Option<Child>>>,
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let child_state = Arc::new(Mutex::new(None));
    let state_clone = child_state.clone();

    tauri::Builder::default()
        .manage(PythonState { child: child_state })
        .setup(move |app| {
            if cfg!(debug_assertions) {
                app.handle().plugin(
                    tauri_plugin_log::Builder::default()
                        .level(log::LevelFilter::Info)
                        .build(),
                )?;
            }

            // Find the project root directory by searching upward for the movie_vault folder
            let mut root_dir = std::env::current_dir().unwrap_or_default();
            let mut found_root = false;
            for _ in 0..10 {
                if root_dir.join("movie_vault").exists() {
                    found_root = true;
                    break;
                }
                if let Some(parent) = root_dir.parent() {
                    root_dir = parent.to_path_buf();
                } else {
                    break;
                }
            }

            // Spawn the Python FastAPI backend server silently as a module
            let mut cmd = Command::new("python");
            if found_root {
                cmd.current_dir(&root_dir);
            }
            cmd.arg("-m")
               .arg("movie_vault.server")
               .arg("--host")
               .arg("127.0.0.1")
               .arg("--port")
               .arg("5000");

            // Prevent command prompt popups on Windows in both dev and production
            #[cfg(target_os = "windows")]
            {
                use std::os::windows::process::CommandExt;
                cmd.creation_flags(0x08000000); // CREATE_NO_WINDOW
            }

            match cmd.spawn() {
                Ok(child) => {
                    println!("Successfully launched Python API server");
                    *state_clone.lock().unwrap() = Some(child);
                }
                Err(err) => {
                    eprintln!("Failed to spawn Python API server: {}", err);
                }
            }

            Ok(())
        })
        .on_window_event(move |window, event| {
            if let tauri::WindowEvent::CloseRequested { .. } = event {
                let app_handle = window.app_handle();
                if let Some(state) = app_handle.try_state::<PythonState>() {
                    let mut lock = state.child.lock().unwrap();
                    if let Some(mut child) = lock.take() {
                        match child.kill() {
                            Ok(_) => println!("Successfully terminated Python API server on app close"),
                            Err(e) => eprintln!("Error killing Python server: {}", e),
                        }
                    }
                }
            }
        })
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
