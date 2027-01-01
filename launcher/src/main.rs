//! One program to play: a window with the options and the saves, and then the local server emulator and the game. It
//! waits until the server answers, starts the game, and stops the server when the game ends. See docs/launcher.md.
#![windows_subsystem = "windows"]

mod backdrop;
mod canvas;
mod game;
mod host;
mod json;
mod mods;
mod online;
mod pick;
mod prepare;
mod saves;
mod settings;
mod ui;
mod win;
mod window;

use game::Game;
use host::{Host, Hosting};
use prepare::Preparer;
use saves::Saves;
use settings::{upscale_modes, Settings};
use std::env;
use std::fs::{self, File};
use std::io::{self, Write};
use std::net::{Ipv4Addr, TcpListener, TcpStream, UdpSocket};
use std::os::windows::process::CommandExt;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, ExitCode, ExitStatus, Stdio};
use std::rc::Rc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::thread::sleep;
use std::time::{Duration, Instant};

const DEFAULT_PORT: u16 = 47000;
const CREATE_NO_WINDOW: u32 = 0x0800_0000;
/// For a server with guests: the games on this computer come first
const BELOW_NORMAL: u32 = 0x0000_4000;
/// The first start makes the emulator's certificates and keys, which takes a few seconds.
const SERVER_START: Duration = Duration::from_secs(60);

const HELP: &str = "lightkeeper [--play] [--root DIR] [--port N] [--check] [--no-dialogs] [drloader options]
  --play         start the game at once, with what was chosen in the window the last time
  --root DIR     the folder of the project (default: found from where this program is)
  --port N       port of the local server (default: 47000, or a free one if that is taken)
  --check        only look whether everything is there
  --no-dialogs   report errors in the terminal and the log only
All other options go to drloader, for example --fullscreen or --width 1920 --height 1080. They also start the game at
once, and win over what was chosen in the window: --mouse, --touch-keys, or --touch (only the mouse, as a finger).";

/// The language of the messages after the window: that of Windows, or the one chosen in it
static SPANISH: AtomicBool = AtomicBool::new(false);

fn tr(english: &'static str, spanish: &'static str) -> &'static str {
    if SPANISH.load(Ordering::Relaxed) {
        spanish
    } else {
        english
    }
}

#[derive(Default, Debug, PartialEq)]
struct Options {
    root: Option<PathBuf>,
    port: Option<u16>,
    check: bool,
    no_dialogs: bool,
    help: bool,
    play: bool,
    touch: bool,
    game: Vec<String>,
}

fn parse(args: impl IntoIterator<Item = String>) -> Result<Options, String> {
    let mut o = Options::default();
    let mut args = args.into_iter();
    while let Some(a) = args.next() {
        match a.as_str() {
            "--root" => o.root = Some(args.next().ok_or("--root needs a folder")?.into()),
            "--port" => {
                let n = args.next().and_then(|v| v.parse().ok()).filter(|n| *n != 0);
                o.port = Some(n.ok_or("--port needs a number from 1 to 65535")?);
            }
            "--check" => o.check = true,
            "--no-dialogs" => o.no_dialogs = true,
            "--help" | "-h" => o.help = true,
            "--play" => o.play = true,
            "--touch" => o.touch = true,
            "--server" => return Err("--server is chosen by this program; use --port".into()),
            _ => o.game.push(a),
        }
    }
    o.play |= o.touch || !o.game.is_empty();
    Ok(o)
}

/// The project's folder: the first one, from `start` upwards, that has the server and the loader.
fn find_root(start: &Path) -> Option<PathBuf> {
    start.ancestors().find(|d| d.join("server/drserver.py").is_file() && d.join("loader").is_dir()).map(Path::to_path_buf)
}

#[derive(Clone)]
struct Paths {
    root: PathBuf,
    runtime: PathBuf,
    dump: PathBuf,
    loader: PathBuf,
}

impl Paths {
    fn new(root: PathBuf) -> Paths {
        Paths {
            runtime: root.join("runtime"),
            dump: root.join("dump"),
            loader: root.join("build").join("loader").join("drloader.exe"),
            root,
        }
    }

    fn game(&self) -> Game {
        Game::new(&self.dump, &self.runtime)
    }

    /// What the loader that was built knows: the modes of upscaling, and whether it has `--draw-size`,
    /// `--frame-generation`, `--no-vsync` and all that mods bring (the big pictures came last). The names are texts in the program.
    fn known(&self) -> (Vec<String>, bool, bool, bool, bool) {
        let program = fs::read(&self.loader).unwrap_or_default();
        let known = |mode: &str| program.windows(mode.len()).any(|part| part == mode.as_bytes());
        let modes = upscale_modes().into_iter().filter(|mode| known("--upscale") && known(mode)).collect();
        (modes, known("--draw-size"), known("--frame-generation"), known("--no-vsync"), known("has not the pictures of OPT6"))
    }

    /// What is missing, in words for the player.
    fn missing(&self) -> Vec<String> {
        let mut list = Vec::new();
        if !self.loader.is_file() {
            let text = tr(
                "The loader has not been built (run loader\\run.ps1 once):",
                "El port está sin compilar (ejecuta loader\\run.ps1):",
            );
            list.push(format!("{text} {}", self.loader.display()));
        }
        let game = self.game();
        for (there, what) in [
            (game.has_apk(), tr("The APK of the game is missing.", "Falta el APK del juego.")),
            (game.has_data(), tr("The data folder of the game is missing.", "Falta la carpeta data del juego.")),
        ] {
            if !there {
                list.push(format!(
                    "{what} {}",
                    tr("Open this program without options to choose it.", "Abre este programa sin opciones para elegirlo.")
                ));
            }
        }
        list
    }
}

/// A Python that can run the server, which needs compression.zstd (3.14). `py` and the python.exe of a virtual
/// environment only start another process, so ask for the real one: that is the process to stop later.
fn find_python(root: &Path) -> Option<PathBuf> {
    let venv = root.join(r"tools\venv\Scripts\python.exe").to_string_lossy().into_owned();
    // That of a release, which brings its own
    let own = root.join(r"python\python.exe").to_string_lossy().into_owned();
    let candidates: [&[&str]; 4] = [&[&own], &[&venv], &["py", "-3.14"], &["python"]];
    candidates.iter().find_map(|python| {
        let out = Command::new(python[0])
            .args(&python[1..])
            .args(["-I", "-X", "utf8", "-c", "import compression.zstd, sys; print(sys._base_executable)"])
            .creation_flags(CREATE_NO_WINDOW)
            .stdin(Stdio::null())
            .output()
            .ok()?;
        let path = PathBuf::from(String::from_utf8(out.stdout).ok()?.trim());
        (out.status.success() && path.is_file()).then_some(path)
    })
}

/// The server listens on the same number for TCP and UDP.
fn port_is_free(port: u16) -> bool {
    TcpListener::bind((Ipv4Addr::LOCALHOST, port)).is_ok() && UdpSocket::bind((Ipv4Addr::LOCALHOST, port)).is_ok()
}

fn choose_port(wanted: Option<u16>) -> Result<u16, String> {
    if let Some(port) = wanted {
        return if port_is_free(port) {
            Ok(port)
        } else {
            Err(format!("{} {port}", tr("This port is already in use:", "Este puerto ya está ocupado:")))
        };
    }
    if port_is_free(DEFAULT_PORT) {
        return Ok(DEFAULT_PORT);
    }
    // Not one that Windows picks: it counts up from 49152, and there it can have hundreds in a row that are free for TCP and reserved for UDP
    (DEFAULT_PORT + 1..49152)
        .find(|port| port_is_free(*port))
        .ok_or_else(|| tr("There is no free port for the server.", "No hay ningún puerto libre para el servidor.").into())
}

/// The server opens its UDP port last, when its keys are ready.
/// False if the player no longer wants to wait in the line of a full server. place: where he is in it, if he is
fn wait_for_server(
    mut server: Option<&mut Child>,
    port: u16,
    limit: Duration,
    place: &dyn Fn() -> Option<u32>,
) -> Result<bool, String> {
    let mut start = Instant::now();
    while start.elapsed() < limit {
        if let Some(status) = ended(&mut server).map_err(|e| e.to_string())? {
            return Err(format!(
                "{} ({status})",
                tr("The server stopped while starting.", "El servidor se ha cerrado al arrancar.")
            ));
        }
        if UdpSocket::bind((Ipv4Addr::LOCALHOST, port)).is_err() && TcpStream::connect((Ipv4Addr::LOCALHOST, port)).is_ok() {
            return Ok(true);
        }
        if place().is_some() {
            let stay = win::wait_box(tr("The server is full", "El servidor está lleno"), &mut || {
                let place = place().filter(|_| matches!(ended(&mut server), Ok(None)))?;
                Some(format!(
                    "{} {place}\n{}",
                    tr("Your place in the line:", "Tu puesto en la cola:"),
                    tr("The game starts by itself when it is your turn.", "El juego se inicia solo cuando te toque.")
                ))
            });
            if !stay {
                return Ok(false);
            }
            start = Instant::now();
        }
        sleep(Duration::from_millis(100));
    }
    Err(format!("{} ({} s)", tr("The server did not answer in time.", "El servidor no ha respondido a tiempo."), limit.as_secs()))
}

/// Writes to runtime\launcher.log, and to the terminal if there is one.
struct Log(Option<File>);

impl Log {
    fn line(&mut self, text: &str) {
        if let Some(file) = &mut self.0 {
            let _ = writeln!(file, "{text}");
        }
        let _ = writeln!(io::stdout(), "{text}"); // println! would panic without a terminal
    }
}

/// Of the game's options, those that the server needs, too: without voice chat in the game, the server need not have it either.
fn server_options(game: &[String]) -> Vec<String> {
    game.iter().filter(|a| *a == "--no-voice").take(1).cloned().collect()
}

fn game_command(paths: &Paths, port: u16, extra: &[String]) -> Command {
    let mut c = Command::new(&paths.loader);
    c.arg("--lib-dir").arg(paths.dump.join(r"apk\lib\x86_64"));
    c.arg("--data-root").arg(&paths.runtime);
    c.arg("--dump-root").arg(&paths.dump);
    c.arg("--apk").arg(paths.dump.join(r"apk\base.apk"));
    c.args(["--server", &port.to_string(), "--run-seconds", "0"]).args(extra); // 0: until the window is closed
    c.current_dir(&paths.root).creation_flags(CREATE_NO_WINDOW);
    c.stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::null()); // it has its own log
    c
}

/// An open server is not ours to watch: it has somebody who brings it back
fn ended(server: &mut Option<&mut Child>) -> io::Result<Option<ExitStatus>> {
    server.as_mut().map_or(Ok(None), |s| s.try_wait())
}

/// `guest.py` ends with this when the other server does not want him any more, or is closed
const PUT_OUT: i32 = 3;

/// Waits for the game. If the server stops first, the game cannot go on for long: say so, but let the player close it.
/// `remote`: the server is somebody else's. When that one has put him out, the game would only say "Network unstable", so it ends and he reads why.
fn wait_for_game(game: &mut Child, mut server: Option<&mut Child>, remote: bool) -> io::Result<(ExitStatus, Option<ExitStatus>)> {
    let mut server_end = None;
    loop {
        if let Some(status) = game.try_wait()? {
            return Ok((status, server_end));
        }
        if server_end.is_none() {
            server_end = ended(&mut server)?;
            if remote && server_end.is_some_and(|s| s.code() == Some(PUT_OUT)) {
                game.kill()?;
            }
        }
        sleep(Duration::from_millis(200));
    }
}

fn run(options: &Options, log: &mut Log) -> Result<(), String> {
    let start = match &options.root {
        Some(root) => std::path::absolute(root),
        None => env::current_exe().and_then(fs::canonicalize),
    };
    let start = start.map_err(|e| e.to_string())?;
    // canonicalize gives \\?\F:\..., which not every program understands
    let start = PathBuf::from(start.to_string_lossy().trim_start_matches(r"\\?\"));
    let root = find_root(&start).ok_or_else(|| {
        format!(
            "{}\n{}",
            tr(
                "The project's folder was not found. Keep this program inside it, or use --root. It is here:",
                "No se encuentra la carpeta del proyecto. Deja este programa dentro de ella, o usa --root. Ahora está en:",
            ),
            start.display()
        )
    })?;
    let paths = Paths::new(root);
    fs::create_dir_all(&paths.runtime).map_err(|e| format!("{}: {e}", paths.runtime.display()))?;
    if !win::only_instance("Local\\ProjectLightkeeperLauncher") {
        return Err(tr("Project Lightkeeper is already running.", "Project Lightkeeper ya está abierto.").into());
    }
    log.0 = File::create(paths.runtime.join("launcher.log")).ok();
    log.line(&format!("folder: {}", paths.root.display()));

    let file = paths.runtime.join("launcher.ini");
    let mut settings = Settings::load(&file);
    SPANISH.store(settings.spanish(win::system_is_spanish()), Ordering::Relaxed);

    let python = find_python(&paths.root);
    let mut missing = paths.missing();
    if python.is_none() {
        missing.push(
            tr(
                "Python 3.14 is needed for the server and was not found.\n(https://www.python.org)",
                "El servidor necesita Python 3.14 y no se encuentra.\n(https://www.python.org)",
            )
            .into(),
        );
    }
    if let Some(python) = &python {
        log.line(&format!("python: {}", python.display()));
    }
    // The window says itself what is missing
    if !missing.is_empty() && (options.check || options.play) {
        return Err(missing.join("\n\n"));
    }
    if options.check {
        log.line("everything is there");
        return Ok(());
    }

    let saves = Saves::new(&paths.runtime);
    if !saves.exists(&settings.save) {
        if options.play {
            return Err(format!(
                "{} {}",
                tr("Choose another save in the window. This one is gone:", "Elige otra partida en la ventana. Esta ya no está:"),
                settings.save
            ));
        }
        settings.save.clear();
    }
    let known = paths.known();
    let hosting = python.clone().map(|python| {
        let (paths, saves, wanted) = (paths.clone(), Saves::new(&paths.runtime), options.port);
        Rc::new(Hosting::new(move |settings| open_server(&paths, &python, &saves.path(&settings.save), wanted, settings)))
    });
    let remote = python.clone().map(|python| {
        let (paths, wanted) = (paths.clone(), options.port);
        Rc::new(Hosting::new(move |settings| tend_server(&paths, &python, wanted, settings)))
    });
    if options.play {
        let python = python.ok_or(tr("Python 3.14 was not found.", "No se encuentra Python 3.14."))?;
        return run_game(options, &settings, &paths, &python, &saves, &known, None, log);
    }
    loop {
        // The server keeps the save in its memory and writes it again: no changes to the files while it runs
        let port = options.port.unwrap_or(DEFAULT_PORT);
        let (upscalers, draw_size, frame_generation, no_vsync, bodies) = known.clone();
        let checks = ui::Checks {
            loader: paths.loader.is_file(),
            python: python.is_some(),
            upscalers,
            draw_size,
            frame_generation,
            no_vsync,
            bodies,
            refresh: window::refresh(),
            way: python.as_ref().map(|p| online::Way::new(p, &paths.root, &paths.runtime)),
            preparer: python.as_ref().map(|p| Preparer::new(p, &paths.root, &paths.runtime, &paths.loader, &paths.dump)),
            hosting: hosting.clone(),
            remote: remote.clone(),
        };
        let open = || hosting.as_ref().is_some_and(|h| h.now.borrow().is_some());
        let in_use = || window::game_is_open() || open() || !port_is_free(port);
        let play = window::show(&mut settings, &saves, &paths.game(), checks, &in_use)?;
        SPANISH.store(settings.spanish(win::system_is_spanish()), Ordering::Relaxed);
        if let Err(e) = settings.store(&file) {
            log.line(&format!("{}: {e}", file.display()));
        }
        if !play {
            log.line("closed without playing");
            return Ok(()); // an own server ends with it
        }
        let python = python.as_ref().ok_or(tr("Python 3.14 was not found.", "No se encuentra Python 3.14."))?;
        let own = hosting.as_ref().map(|h| h.now.borrow());
        let own = own.as_ref().and_then(|h| h.as_ref());
        let result = run_game(options, &settings, &paths, python, &saves, &known, own, log);
        if own.is_none() {
            return result;
        }
        // The guests play on, and the window is there again
        if let Err(e) = result {
            log.line(&format!("error: {e}"));
            win::error_box(&e);
        }
    }
}

/// The server on this computer. Osiris is in the game only while his mod is there and on, whatever the environment says.
fn own_server(paths: &Paths, python: &Path, save: &Path, port: u16, settings: &Settings) -> Command {
    let mut command = Command::new(python);
    if settings.osiris && paths.game().mods().model() != mods::Model::None {
        command.env("DRGATE_OSIRIS", "1");
    } else {
        command.env_remove("DRGATE_OSIRIS");
    }
    command.arg("-I").arg(paths.root.join(r"server\drserver.py")).arg("--log").arg(paths.runtime.join("server.log"));
    command.args(["--port", &port.to_string()]).env("DRGATE_DB", save).current_dir(&paths.root).stdin(Stdio::null());
    command
}

/// The same, open for others
fn open_server(paths: &Paths, python: &Path, save: &Path, port: Option<u16>, settings: &Settings) -> Result<Host, String> {
    let port = choose_port(port)?;
    let (paths, python, save, settings) = (paths.clone(), python.to_path_buf(), save.to_path_buf(), settings.clone());
    let (runtime, chosen) = (paths.runtime.clone(), settings.save.clone());
    let make = move || {
        // Each time anew: this computer may have got another address
        let address = online::own_address().ok_or(io::ErrorKind::NetworkUnreachable)?;
        let out = File::create(paths.runtime.join("server.out.txt"))?;
        let mut command = own_server(&paths, &python, &save, port, &settings);
        command.args(["--open", &address, "--most", &settings.host_most.to_string()]).creation_flags(CREATE_NO_WINDOW | BELOW_NORMAL);
        for (option, value) in [("--name", &settings.host_name), ("--public", &settings.host_place)] {
            if !value.trim().is_empty() {
                command.arg(format!("{option}={}", value.trim()));
            }
        }
        command.stderr(out.try_clone()?).stdout(out);
        Ok(command)
    };
    Host::start(Box::new(make), port, &runtime.join("host.key"), &chosen).map_err(|e| e.to_string())
}

/// The connection to the server of somebody else without a game, to look after its players
fn tend_server(paths: &Paths, python: &Path, port: Option<u16>, settings: &Settings) -> Result<Host, String> {
    let servers = online::Servers::load(&paths.runtime);
    let invite = servers.find(&settings.server).map(online::Server::invite).ok_or("?")?;
    let port = choose_port(port)?;
    let (paths, python) = (paths.clone(), python.to_path_buf());
    let key = paths.runtime.join("guest.key");
    let make = move || {
        let mut c = Command::new(&python);
        c.arg("-I").arg(paths.root.join(r"server\guest.py")).args(["--join", &invite, "--log"]).arg(paths.runtime.join("guest.log"));
        c.args(["--port", &port.to_string()]).current_dir(&paths.root).creation_flags(CREATE_NO_WINDOW);
        c.stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::null());
        Ok(c)
    };
    Host::start(Box::new(make), port, &key, "").map_err(|e| e.to_string())
}

type Known = (Vec<String>, bool, bool, bool, bool);

#[allow(clippy::too_many_arguments)]
/// The game with its server: the own open one, that of somebody else, or one that ends with the game
fn run_game(
    options: &Options,
    settings: &Settings,
    paths: &Paths,
    python: &Path,
    saves: &Saves,
    known: &Known,
    open: Option<&Host>,
    log: &mut Log,
) -> Result<(), String> {
    let (upscalers, draw_size, frame_generation, no_vsync, _) = known;
    let game = {
        let monitor = draw_size.then(window::monitor);
        let given = options.game.clone();
        settings.game_options(&given, options.touch, upscalers, monitor, *frame_generation, *no_vsync)
    };
    let job = win::Job::new().map_err(|e| format!("No job object: {e}"))?;
    if let Some(open) = open.filter(|_| settings.server.is_empty()) {
        log.line(&format!("server: the open one, port {}", open.port()));
        return play(paths, open.port(), &game, &job, None, None, log);
    }
    // A DRGATE_DB of the environment is for who starts the game without the window
    let save = env::var_os("DRGATE_DB").filter(|_| options.play).map_or_else(|| saves.path(&settings.save), PathBuf::from);
    log.line(&format!("save: {}", save.display()));

    let port = choose_port(options.port)?;
    let output = paths.runtime.join("server.out.txt");
    let out = File::create(&output).map_err(|e| format!("{}: {e}", output.display()))?;
    let err = out.try_clone().map_err(|e| e.to_string())?;
    // On the server of somebody else, guest.py takes the place of the own one. A DRGATE_DB means the own one.
    let servers = online::Servers::load(&paths.runtime);
    let own = options.play && env::var_os("DRGATE_DB").is_some();
    let host = servers.find(&settings.server).filter(|_| !own);
    let mut command = if host.is_some() {
        let mut c = Command::new(python);
        c.arg("-I").arg(paths.root.join(r"server\guest.py")).args(["--join", "-", "--log"]).arg(paths.runtime.join("guest.log"));
        c.args(["--port", &port.to_string()]).current_dir(&paths.root);
        c
    } else {
        let mut c = own_server(paths, python, &save, port, settings);
        c.args(server_options(&game));
        c
    };
    let mut server = command
        .creation_flags(CREATE_NO_WINDOW)
        .stdin(if host.is_some() { Stdio::piped() } else { Stdio::null() })
        .stdout(out)
        .stderr(err)
        .spawn()
        .map_err(|e| format!("{} {e}", tr("The server could not be started:", "No se ha podido iniciar el servidor:")))?;
    if let Err(e) = job.add(&server) {
        let _ = server.kill();
        return Err(format!("The server could not be tied to this program: {e}"));
    }
    if let (Some(host), Some(mut input)) = (host, server.stdin.take()) {
        let _ = input.write_all(online::request(&host.invite(), None).as_bytes());
    }
    log.line(&format!("server: process {}, port {port}{}", server.id(), if host.is_some() { ", of somebody else" } else { "" }));

    let result = play(paths, port, &game, &job, Some(&mut server), host.map(|_| output.as_path()), log);
    // Its save is written to a second file that then replaces the first, so it can be stopped at any time.
    let _ = server.kill();
    let _ = server.wait();
    log.line("server: stopped");
    let said = if host.is_some() { fs::read_to_string(&output).unwrap_or_default() } else { String::new() };
    if let (Some(host), Some(role)) = (host, online::role_in(&said)) {
        // He may have got a role since the last time, or lost it
        if role != host.role {
            let _ = online::Servers::load(&paths.runtime).add(online::Server { role, ..host.clone() });
        }
    }
    result.map_err(|e| {
        // What the other server has said, in place of "it has stopped"
        let said = said.lines().filter_map(online::hear).last().filter(|_| host.is_some());
        if let Some(online::Answer::No { why, text }) = said {
            let hint = tr("Choose Online and then LOG IN.", "Elige En línea y después ENTRAR.");
            return if why == "login" { format!("{text}\n{hint}") } else { text };
        }
        format!("{e}\n\n{} {}, {}", tr("Details:", "Detalles:"), paths.runtime.join("drloader.log").display(), output.display())
    })
}

/// said: what `guest.py` writes, on the server of somebody else
fn play(
    paths: &Paths,
    port: u16,
    options: &[String],
    job: &win::Job,
    mut server: Option<&mut Child>,
    said: Option<&Path>,
    log: &mut Log,
) -> Result<(), String> {
    let place = || said.and_then(|file| online::place_in_line(&fs::read_to_string(file).ok()?));
    if !wait_for_server(server.as_deref_mut(), port, SERVER_START, &place)? {
        log.line("he does not wait in the line");
        return Ok(());
    }
    let mut game = game_command(paths, port, options)
        .spawn()
        .map_err(|e| format!("{} {e}", tr("The game could not be started:", "No se ha podido iniciar el juego:")))?;
    if let Err(e) = job.add(&game) {
        log.line(&format!("the game is not tied to this program: {e}"));
    }
    log.line(&format!("game: process {}, options {}", game.id(), options.join(" ")));
    let (status, server_end) = wait_for_game(&mut game, server, said.is_some()).map_err(|e| e.to_string())?;
    log.line(&format!("game: ended ({status})"));
    if let Some(end) = server_end {
        return Err(format!(
            "{} ({end})",
            tr("The server stopped while the game was running.", "El servidor se ha cerrado durante el juego.")
        ));
    }
    if !status.success() {
        return Err(format!("{} ({status})", tr("The game ended with an error.", "El juego se ha cerrado con un error.")));
    }
    Ok(())
}

fn main() -> ExitCode {
    win::use_parent_console();
    SPANISH.store(win::system_is_spanish(), Ordering::Relaxed);
    let mut log = Log(None);
    let options = match parse(env::args().skip(1)) {
        Ok(o) => o,
        Err(e) => {
            log.line(&e);
            return ExitCode::from(2);
        }
    };
    if options.help {
        log.line(HELP);
        return ExitCode::SUCCESS;
    }
    match run(&options, &mut log) {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => {
            log.line(&format!("error: {e}"));
            if !options.no_dialogs {
                win::error_box(&e);
            }
            ExitCode::FAILURE
        }
    }
}

#[cfg(test)]
mod tests {
    #[test]
    fn who_is_put_out_does_not_stay_in_the_game() {
        let run = |line: &str| Command::new("cmd").args(["/c", line]).stdout(Stdio::null()).spawn().unwrap();
        let (mut game, mut server) = (run("ping -n 60 127.0.0.1"), run("exit 3"));
        let start = Instant::now();
        let (_, end) = wait_for_game(&mut game, Some(&mut server), true).unwrap();
        assert!(end.unwrap().code() == Some(PUT_OUT) && start.elapsed().as_secs() < 20);
        // The own server, or another end: he closes the game himself
        for (line, remote) in [("exit 3", false), ("exit 1", true)] {
            let (mut game, mut server) = (run("ping -n 3 127.0.0.1"), run(line));
            assert!(wait_for_game(&mut game, Some(&mut server), remote).unwrap().0.success());
        }
    }

    use super::*;

    fn args(list: &[&str]) -> Result<Options, String> {
        parse(list.iter().map(|s| s.to_string()))
    }

    #[test]
    fn without_voice_in_the_game_the_server_has_none() {
        let list = |given: &[&str]| server_options(&given.iter().map(|a| a.to_string()).collect::<Vec<_>>());
        assert_eq!(list(&["--mouse", "--no-voice"]), ["--no-voice"]);
        assert!(list(&["--mouse"]).is_empty());
    }

    #[test]
    fn unknown_options_go_to_the_game() {
        let o = args(&["--port", "5000", "--width", "1920", "--fullscreen"]).unwrap();
        assert_eq!(o.port, Some(5000));
        assert_eq!(o.game, ["--width", "1920", "--fullscreen"]);
    }

    #[test]
    fn options_for_the_game_start_it_without_the_window() {
        for (list, play) in
            [(&[][..], false), (&["--port", "5000"], false), (&["--play"], true), (&["--touch"], true), (&["--mouse"], true)]
        {
            assert_eq!(args(list).unwrap().play, play, "{list:?}");
        }
    }

    #[test]
    fn wrong_options_are_refused() {
        for bad in [&["--port"][..], &["--port", "x"], &["--port", "0"], &["--port", "70000"], &["--root"], &["--server", "1"]] {
            assert!(args(bad).is_err(), "{bad:?}");
        }
    }

    #[test]
    fn the_root_is_found_from_a_folder_below() {
        let root = env::temp_dir().join(format!("lightkeeper-test-{}", std::process::id()));
        let _ = fs::remove_dir_all(&root); // of an older run with the same number
        let deep = root.join("launcher/target/release");
        for d in ["launcher/target/release", "server", "loader"] {
            fs::create_dir_all(root.join(d)).unwrap();
        }
        assert_eq!(find_root(&deep), None);
        File::create(root.join("server/drserver.py")).unwrap();
        assert_eq!(find_root(&deep), Some(root.clone()));
        assert_eq!(Paths::new(root).missing().len(), 3);
    }

    #[test]
    fn a_taken_port_is_not_used() {
        // UDP only: the server needs both
        let taken = UdpSocket::bind((Ipv4Addr::LOCALHOST, 0)).unwrap();
        let port = taken.local_addr().unwrap().port();
        assert!(choose_port(Some(port)).is_err());
        assert_ne!(choose_port(None).unwrap(), port);
    }
}
