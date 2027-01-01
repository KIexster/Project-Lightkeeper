//! The server of this player, open for others (docs/online.md): starts it, brings it back when it has stopped by itself, and asks it what only the host may.
//! It outlives the window: while the host plays, the others go on.
use crate::json::Json;
use crate::online::quoted;
use crate::settings::Settings;
use crate::win::Job;
use std::cell::RefCell;
use std::fs;
use std::io::{self, Read, Write};
use std::net::{Ipv4Addr, TcpStream};
use std::path::{Path, PathBuf};
use std::process::{Child, Command};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::thread::{self, sleep, JoinHandle};
use std::time::{Duration, Instant};

/// So many times it is brought back within `WITHIN`; then something is wrong that another start does not mend
const AGAIN: usize = 5;
const WITHIN: Duration = Duration::from_secs(600);

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum State {
    Starting,
    Open,
    /// It has stopped too often
    Broken,
}

type Open = dyn Fn(&Settings) -> Result<Host, String>;

/// Knows how to open one, and keeps the one that is open
pub struct Hosting {
    open: Box<Open>,
    pub now: RefCell<Option<Host>>,
}

impl Hosting {
    pub fn new(open: impl Fn(&Settings) -> Result<Host, String> + 'static) -> Hosting {
        Hosting { open: Box::new(open), now: RefCell::new(None) }
    }

    pub fn open(&self, settings: &Settings) -> Result<(), String> {
        let host = (self.open)(settings)?;
        *self.now.borrow_mut() = Some(host);
        Ok(())
    }

    pub fn close(&self) {
        self.now.borrow_mut().take();
    }
}

/// Where the server is asked
#[derive(Clone)]
struct Place {
    port: u16,
    /// The file with the key that the server has written for this computer
    key: PathBuf,
}

pub struct Host {
    place: Place,
    state: Arc<Mutex<State>>,
    stop: Arc<AtomicBool>,
    work: Option<JoinHandle<()>>,
    /// The name of the save that it runs with
    pub save: String,
}

impl Host {
    /// `make`: the server, ready to be started, each time anew
    pub fn start(make: Box<dyn Fn() -> io::Result<Command> + Send>, port: u16, key: &Path, save: &str) -> io::Result<Host> {
        let job = Job::new()?;
        let place = Place { port, key: key.into() };
        let (state, stop) = (Arc::new(Mutex::new(State::Starting)), Arc::new(AtomicBool::new(false)));
        let (now, end, there) = (state.clone(), stop.clone(), place.clone());
        let work = thread::spawn(move || {
            let mut starts: Vec<Instant> = Vec::new();
            while !end.load(Ordering::Relaxed) {
                starts.retain(|t| t.elapsed() < WITHIN);
                if starts.len() > AGAIN {
                    break;
                }
                starts.push(Instant::now());
                *now.lock().unwrap() = State::Starting;
                if let Ok(mut server) = make().and_then(|mut c| c.spawn()) {
                    if job.add(&server).is_ok() {
                        watch(&mut server, &there, &now, &end);
                    }
                    let _ = server.kill();
                    let _ = server.wait();
                }
                rest(&end, Duration::from_secs(2));
            }
            *now.lock().unwrap() = State::Broken;
        });
        Ok(Host { place, state, stop, work: Some(work), save: save.into() })
    }

    pub fn state(&self) -> State {
        *self.state.lock().unwrap()
    }

    pub fn port(&self) -> u16 {
        self.place.port
    }

    /// `wish`: what `players.command` of the server takes, as JSON
    pub fn ask(&self, wish: String) -> Question {
        let (answer, place) = (Arc::new(Mutex::new(None)), self.place.clone());
        let heard = answer.clone();
        thread::spawn(move || {
            let said = place.ask(&wish).ok().and_then(|text| Json::parse(&text));
            *heard.lock().unwrap() = Some(said);
        });
        Question { answer }
    }
}

impl Drop for Host {
    /// It says goodbye to the guests, saves, and ends
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Relaxed);
        if let Some(work) = self.work.take() {
            let _ = work.join();
        }
    }
}

fn rest(end: &AtomicBool, time: Duration) {
    let start = Instant::now();
    while start.elapsed() < time && !end.load(Ordering::Relaxed) {
        sleep(Duration::from_millis(50));
    }
}

/// Until it has ended, or should
fn watch(server: &mut Child, place: &Place, state: &Mutex<State>, end: &AtomicBool) {
    while !end.load(Ordering::Relaxed) {
        if !matches!(server.try_wait(), Ok(None)) {
            return;
        }
        let starting = *state.lock().unwrap() == State::Starting;
        if starting && place.ask("{\"do\": \"invites\"}").is_ok() {
            *state.lock().unwrap() = State::Open;
        }
        rest(end, Duration::from_millis(500));
    }
    let _ = place.ask("{\"do\": \"close\"}");
}

impl Place {
    fn ask(&self, wish: &str) -> io::Result<String> {
        let key = fs::read_to_string(&self.key)?;
        let mut s = TcpStream::connect((Ipv4Addr::LOCALHOST, self.port))?;
        s.set_read_timeout(Some(Duration::from_secs(10)))?;
        // As the loader connects: a line with the name that is meant, then what would go there
        write!(
            s,
            "DRLOADER drloader.local 80\nPOST /host HTTP/1.1\r\nHost: drloader.local\r\nX-Host-Key: {}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{wish}",
            key.trim(),
            wish.len()
        )?;
        let mut answer = String::new();
        s.take(16 << 20).read_to_string(&mut answer)?;
        let (head, body) = answer.split_once("\r\n\r\n").ok_or(io::ErrorKind::InvalidData)?;
        head.split(' ').nth(1).filter(|status| *status == "200").ok_or(io::ErrorKind::PermissionDenied)?;
        Ok(body.into())
    }
}

/// What the server was asked
pub struct Question {
    answer: Arc<Mutex<Option<Option<Json>>>>,
}

impl Question {
    /// None while it waits; Some(None): there was no answer
    pub fn answer(&self) -> Option<Option<Json>> {
        self.answer.lock().unwrap().take()
    }
}

/// Something that is done to a player
pub fn wish(todo: &str, who: &str, more: &[(&str, &str)]) -> String {
    let more: String = more.iter().map(|(k, v)| format!(", {}: {}", quoted(k), quoted(v))).collect();
    format!("{{\"do\": {}, \"who\": {}{more}}}", quoted(todo), quoted(who))
}

pub fn wish_for(todo: &str, who: &str, hours: u32) -> String {
    format!("{{\"do\": {}, \"who\": {}, \"hours\": {hours}}}", quoted(todo), quoted(who))
}

/// A player, as the server lists him
#[derive(Clone, Debug, PartialEq)]
pub struct Player {
    pub id: String,
    pub name: String,
    pub role: String,
    pub online: bool,
    pub banned: bool,
    pub muted: bool,
}

/// Those that play now come first
pub fn players(answer: &Json) -> Vec<Player> {
    let Some(Json::List(list)) = answer.get("players") else { return Vec::new() };
    let text = |j: &Json, key: &str| if let Some(Json::Text(t)) = j.get(key) { t.clone() } else { String::new() };
    let yes = |j: &Json, key: &str| matches!(j.get(key), Some(Json::Plain(n)) if *n != 0.0);
    let one = |j: &Json| Player {
        id: text(j, "id"),
        name: text(j, "name"),
        role: text(j, "role"),
        online: yes(j, "online"),
        banned: yes(j, "banned"),
        muted: yes(j, "muted"),
    };
    let mut players: Vec<Player> = list.iter().map(one).collect();
    players.sort_by_key(|p| (!p.online, p.name.to_lowercase()));
    players
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::net::TcpListener;

    #[test]
    fn it_asks_as_the_server_wants_it() {
        let dir = std::env::temp_dir().join(format!("lightkeeper-host-{}", std::process::id()));
        fs::create_dir_all(&dir).unwrap();
        fs::write(dir.join("host.key"), "abc").unwrap();
        let server = TcpListener::bind("127.0.0.1:0").unwrap();
        let place = Place { port: server.local_addr().unwrap().port(), key: dir.join("host.key") };
        let heard = thread::spawn(move || {
            let (mut s, _) = server.accept().unwrap();
            let mut all = [0; 4096];
            let mut n = 0;
            while !all[..n].ends_with(b"}") {
                n += s.read(&mut all[n..]).unwrap();
            }
            s.write_all(b"HTTP/1.1 200 OK\r\nContent-Length: 14\r\n\r\n{\"done\": true}").unwrap();
            String::from_utf8_lossy(&all[..n]).to_string()
        });
        assert_eq!(place.ask(&wish("ban", "Me", &[("why", "a \"b\"")])).unwrap(), "{\"done\": true}");
        let heard = heard.join().unwrap();
        assert!(heard.starts_with("DRLOADER drloader.local 80\nPOST /host HTTP/1.1\r\n") && heard.contains("X-Host-Key: abc\r\n"));
        assert!(heard.ends_with(r#"{"do": "ban", "who": "Me", "why": "a \"b\""}"#));
        fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn it_comes_back_when_it_has_stopped() {
        let dir = std::env::temp_dir().join(format!("lightkeeper-again-{}", std::process::id()));
        let starts = Arc::new(Mutex::new(0));
        let count = starts.clone();
        let make = move || {
            *count.lock().unwrap() += 1;
            let mut c = Command::new("cmd");
            c.args(["/c", "exit"]);
            Ok(c)
        };
        let host = Host::start(Box::new(make), 1, &dir, "").unwrap();
        sleep(Duration::from_secs(4));
        assert!(*starts.lock().unwrap() >= 2);
        assert_ne!(host.state(), State::Open);
        drop(host); // it does not wait for long
        let n = *starts.lock().unwrap();
        sleep(Duration::from_secs(3));
        assert_eq!(*starts.lock().unwrap(), n);
    }

    #[test]
    fn who_plays_comes_first() {
        let list = r#"{"players": [{"id": "1", "name": "B", "role": "player", "online": false, "banned": -1, "muted": 0},
            {"id": "2", "name": "c", "role": "admin", "online": true, "banned": 0, "muted": 0}]}"#;
        let p = players(&Json::parse(list).unwrap());
        assert_eq!((p[0].name.as_str(), p[0].online, p[0].banned), ("c", true, false));
        assert_eq!((p[1].name.as_str(), p[1].online, p[1].banned), ("B", false, true));
    }
}
