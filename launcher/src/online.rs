//! Playing on somebody else's server (docs/online.md): the servers that the player knows, and signing up or logging in there. `server\guest.py` does the
//! talking; this starts it and reads what it says. Passwords go through its standard input, are never written anywhere, and are forgotten here at once.
use crate::json::Json;
use crate::win::Job;
use std::collections::HashMap;
use std::ffi::OsString;
use std::fs;
use std::io::{self, BufRead, BufReader, Write};
use std::net::{TcpStream, ToSocketAddrs, UdpSocket};
use std::os::windows::process::CommandExt;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::Duration;

const CREATE_NO_WINDOW: u32 = 0x0800_0000;
pub const DOOR: u16 = 47100;

/// One that the player has an account on. The invite is not kept: its code is used up, and this computer is known there by its key.
#[derive(Clone, Debug, PartialEq)]
pub struct Server {
    /// ADDRESS:PORT
    pub address: String,
    /// The fingerprint of its key. It says which server it is, wherever that has moved
    pub print: String,
    pub name: String,
    pub account: String,
    /// player, moderator or admin, as the server has said the last time
    pub role: String,
}

impl Server {
    /// What `guest.py` wants to know
    pub fn invite(&self) -> String {
        format!("{}/KNOWN-{}", self.address, self.print)
    }
}

/// The parts of an invite, ADDRESS[:PORT]/CODE-FINGERPRINT, as far as this program has to know them: (address with port, fingerprint). What is wrong
/// with it otherwise, `guest.py` says.
pub fn read_invite(text: &str) -> Option<(String, String)> {
    let text: String = text.split_whitespace().collect();
    let (address, rest) = text.rsplit_once('/')?;
    let (code, print) = rest.split_once('-')?;
    let ported = address.rsplit_once(':').is_some_and(|(_, port)| port.parse::<u16>().is_ok_and(|p| p != 0));
    let address = if ported { address.to_string() } else { format!("{address}:{DOOR}") };
    let known = address.bytes().all(|b| b.is_ascii_alphanumeric() || b".-:[]".contains(&b)) && !address.starts_with(':');
    let fine = known && print.len() == 26 && print.bytes().all(|b| b.is_ascii_alphanumeric()) && !code.is_empty() && address.len() < 300;
    fine.then(|| (address.to_lowercase(), print.to_uppercase()))
}

pub struct Servers {
    file: PathBuf,
    pub list: Vec<Server>,
}

impl Servers {
    pub fn load(runtime: &Path) -> Servers {
        let file = runtime.join("servers.txt");
        let text = fs::read_to_string(&file).unwrap_or_default();
        let list = text
            .lines()
            .filter_map(|line| {
                let mut parts = line.split('\t').map(String::from);
                Some(Server { address: parts.next()?, print: parts.next()?, name: parts.next()?, account: parts.next()?, role: parts.next().unwrap_or_default() })
            })
            .collect();
        Servers { file, list }
    }

    /// The same server again, maybe with another address, takes the place of the old one.
    pub fn add(&mut self, server: Server) -> io::Result<()> {
        match self.list.iter_mut().find(|s| s.print == server.print) {
            // While he waits in the line nobody has said what his role is
            Some(old) if server.role.is_empty() => *old = Server { role: old.role.clone(), ..server },
            Some(old) => *old = server,
            None => self.list.push(server),
        }
        self.store()
    }

    pub fn forget(&mut self, print: &str) -> io::Result<()> {
        self.list.retain(|s| s.print != print);
        self.store()
    }

    pub fn find(&self, print: &str) -> Option<&Server> {
        self.list.iter().find(|s| s.print == print)
    }

    fn store(&self) -> io::Result<()> {
        let clean = |t: &str| t.chars().filter(|c| !c.is_control()).collect::<String>();
        let line = |s: &Server| [&s.address, &s.print, &s.name, &s.account, &s.role].map(|t| clean(t)).join("\t") + "\n";
        let new = self.file.with_extension("new");
        fs::write(&new, self.list.iter().map(line).collect::<String>())?;
        fs::rename(new, &self.file)
    }
}

/// A text as JSON
pub fn quoted(text: &str) -> String {
    let mut out = String::from("\"");
    for c in text.chars() {
        match c {
            '"' | '\\' => out.extend(['\\', c]),
            c if c.is_control() => out += &format!("\\u{:04x}", c as u32),
            c => out.push(c),
        }
    }
    out + "\""
}

/// What `guest.py` reads: one line
pub fn request(invite: &str, account: Option<(&str, &str, &str)>) -> String {
    let account = account.map(|(todo, name, password)| {
        format!(", \"account\": {{\"do\": {}, \"name\": {}, \"password\": {}}}", quoted(todo), quoted(name), quoted(password))
    });
    format!("{{\"invite\": {}{}}}\n", quoted(invite), account.unwrap_or_default())
}

/// What came of it
#[derive(Clone, Debug, PartialEq)]
pub enum Answer {
    /// The name of the server, the recovery code of a new account, and what the host wants to tell him
    /// `role`: player, moderator or admin. `wait`: his place in the line if the server is full, else 0
    In { server: String, role: String, recovery: String, news: Vec<String>, wait: u32 },
    /// Why, for this program, and the text for the player
    No { why: String, text: String },
}

/// A line of `guest.py`
pub fn hear(line: &str) -> Option<Answer> {
    let json = Json::parse(line)?;
    let text = |j: &Json, key: &str| match j.get(key) {
        Some(Json::Text(t)) => t.clone(),
        _ => String::new(),
    };
    if json.get("error").is_some() {
        return Some(Answer::No { why: text(&json, "why"), text: text(&json, "error") });
    }
    json.get("ready")?;
    let welcome = json.get("welcome").unwrap_or(&Json::Plain(0.0));
    let news = match welcome.get("news") {
        Some(Json::List(list)) => list.iter().filter_map(|j| if let Json::Text(t) = j { Some(t.clone()) } else { None }).collect(),
        _ => Vec::new(),
    };
    Some(Answer::In { server: text(welcome, "server"), role: text(welcome, "role"), recovery: text(welcome, "recovery"), news, wait: number(welcome) })
}

fn number(json: &Json) -> u32 {
    match json.get("wait") {
        Some(Json::Plain(n)) => *n as u32,
        _ => 0,
    }
}

/// The role that the server has told him when he came in
pub fn role_in(said: &str) -> Option<String> {
    said.lines().filter_map(hear).find_map(|a| match a {
        Answer::In { role, .. } if !role.is_empty() => Some(role),
        _ => None,
    })
}

/// His place in the line of a full server, if `guest.py` has said nothing else since
pub fn place_in_line(said: &str) -> Option<u32> {
    let last = said.lines().rfind(|l| l.starts_with('{') && Json::parse(l).is_some())?;
    Some(number(&Json::parse(last)?)).filter(|n| *n > 0)
}

/// Knows how to start `guest.py`
#[derive(Clone)]
pub struct Way {
    command: Vec<OsString>,
}

impl Way {
    pub fn new(python: &Path, root: &Path, runtime: &Path) -> Way {
        let words: [&dyn AsRef<std::ffi::OsStr>; 5] =
            [&python, &"-I", &root.join(r"server\guest.py"), &"--log", &runtime.join("guest.log")];
        Way { command: words.iter().map(|w| w.as_ref().into()).collect() }
    }

    #[cfg(test)]
    /// Answers with these words, whatever it is asked
    pub fn saying(dir: &Path, words: &str) -> Way {
        let file = dir.join("says.txt");
        fs::write(&file, words).unwrap();
        Way { command: ["cmd", "/c", &format!("type {}&rem", file.display())].iter().map(OsString::from).collect() }
    }

    /// Signs up or logs in, while the window goes on
    pub fn enter(&self, request: String) -> io::Result<Knock> {
        let job = Job::new()?;
        let mut child = Command::new(&self.command[0])
            .args(&self.command[1..])
            .args(["--only-enter", "--join", "-"])
            .creation_flags(CREATE_NO_WINDOW)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .spawn()?;
        if let Err(e) = job.add(&child) {
            let _ = child.kill();
            return Err(e);
        }
        let answer = Arc::new(Mutex::new(None));
        let (heard, output, mut input) = (answer.clone(), child.stdout.take().expect("piped"), child.stdin.take().expect("piped"));
        thread::spawn(move || {
            let _ = input.write_all(request.as_bytes());
            drop((input, request));
            let last = BufReader::new(output).lines().map_while(Result::ok).filter_map(|l| hear(&l)).last();
            let _ = child.wait();
            let stopped = || Answer::No { why: "stopped".into(), text: String::new() };
            *heard.lock().unwrap() = Some(last.unwrap_or_else(stopped));
        });
        Ok(Knock { answer, _job: job })
    }
}

/// While he waits for the answer
pub struct Knock {
    answer: Arc<Mutex<Option<Answer>>>,
    _job: Job,
}

impl Knock {
    pub fn answer(&self) -> Option<Answer> {
        self.answer.lock().unwrap().clone()
    }
}

/// Looks now and then whether the servers answer
#[derive(Clone, Default)]
pub struct Watch {
    found: Arc<Mutex<HashMap<String, bool>>>,
}

impl Watch {
    pub fn look(&self, addresses: Vec<String>) {
        for address in addresses {
            let found = self.found.clone();
            thread::spawn(move || {
                let places = address.to_socket_addrs().map(Vec::from_iter).unwrap_or_default();
                let there = places.iter().take(2).any(|p| TcpStream::connect_timeout(p, Duration::from_secs(3)).is_ok());
                found.lock().unwrap().insert(address, there);
            });
        }
    }

    /// None: not known yet
    pub fn there(&self, address: &str) -> Option<bool> {
        self.found.lock().unwrap().get(address).copied()
    }
}

/// The address of this computer in its own network: that from which it would go out. Nothing is sent for that.
pub fn own_address() -> Option<String> {
    let socket = UdpSocket::bind("0.0.0.0:0").ok()?;
    socket.connect("192.0.2.1:9").ok()?; // an address for documentation, which nobody has
    let address = socket.local_addr().ok()?.ip();
    (!address.is_loopback() && !address.is_unspecified()).then(|| address.to_string())
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::Instant;

    const PRINT: &str = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";

    #[test]
    fn invites() {
        let print = PRINT.to_string();
        assert_eq!(read_invite(&format!(" Friend.example:47123/AB12-{PRINT}\n")), Some(("friend.example:47123".into(), print.clone())));
        assert_eq!(read_invite(&format!("10.0.0.7/AB12-{PRINT}")), Some(("10.0.0.7:47100".into(), print)));
        for wrong in ["", "http://10.0.0.7/AB12-ABCDEFGHIJKLMNOPQRSTUVWXYZ", ":1/AB12-ABCDEFGHIJKLMNOPQRSTUVWXYZ", "10.0.0.7:47100", "10.0.0.7/AB-CD", "hello"] {
            assert_eq!(read_invite(wrong), None);
        }
    }

    #[test]
    fn the_password_is_quoted_and_only_in_the_request() {
        let r = request("a/B-C", Some(("sign up", "Me", "a\"b\\c\n")));
        assert_eq!(r, "{\"invite\": \"a/B-C\", \"account\": {\"do\": \"sign up\", \"name\": \"Me\", \"password\": \"a\\\"b\\\\c\\u000a\"}}\n");
        assert_eq!(request("a/B-C", None), "{\"invite\": \"a/B-C\"}\n");
    }

    #[test]
    fn answers() {
        let yes = hear(r#"{"ready": true, "welcome": {"recovery": "ABC", "news": ["one"], "server": "Home", "role": "admin"}}"#);
        assert_eq!(yes, Some(Answer::In { server: "Home".into(), role: "admin".into(), recovery: "ABC".into(), news: vec!["one".into()], wait: 0 }));
        assert!(matches!(hear(r#"{"ready": true, "welcome": {"wait": 3}}"#), Some(Answer::In { wait: 3, .. })));
        let no = hear(r#"{"error": "Wrong.", "why": "wrong"}"#);
        assert_eq!(no, Some(Answer::No { why: "wrong".into(), text: "Wrong.".into() }));
        assert_eq!(hear("Traceback"), None);
        let said = "{\"wait\": 2, \"welcome\": {}}\nTraceback\n{\"ready\": true, \"welcome\": {\"role\": \"admin\"}}\n{\"error\": \"x\", \"why\": \"end\"}";
        assert_eq!(role_in(said), Some("admin".into()));
    }

    #[test]
    fn the_line_of_a_full_server() {
        let wait = "{\"wait\": 2, \"welcome\": {}}\n";
        assert_eq!(place_in_line(wait), Some(2));
        assert_eq!(place_in_line(&format!("{wait}{}", wait.replace('2', "1"))), Some(1));
        assert_eq!(place_in_line(&format!("{wait}{{\"wa")), Some(2)); // half a line
        assert_eq!(place_in_line(&format!("{wait}{{\"ready\": true}}\n")), None);
        assert_eq!(place_in_line(&format!("{wait}{{\"error\": \"x\"}}\n")), None);
        assert_eq!(place_in_line(""), None);
    }

    #[test]
    fn the_same_server_is_there_once() {
        let dir = std::env::temp_dir().join(format!("lightkeeper-online-{}", std::process::id()));
        fs::create_dir_all(&dir).unwrap();
        let mut s = Servers::load(&dir);
        let server = |address: &str| Server { address: address.into(), print: PRINT.into(), name: "Ho\tme".into(), account: "Me".into(), role: "player".into() };
        s.add(server("a:1")).unwrap();
        s.add(server("b:2")).unwrap();
        let again = Servers::load(&dir);
        assert_eq!(again.list.len(), 1);
        assert_eq!((again.list[0].address.as_str(), again.list[0].name.as_str()), ("b:2", "Home"));
        s.forget(PRINT).unwrap();
        assert!(Servers::load(&dir).list.is_empty());
        fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn it_hears_the_answer_or_that_there_is_none() {
        let wait = |k: Knock| {
            let start = Instant::now();
            while k.answer().is_none() && start.elapsed() < Duration::from_secs(10) {
                thread::sleep(Duration::from_millis(20));
            }
            k.answer().unwrap()
        };
        let dir = std::env::temp_dir().join(format!("lightkeeper-answer-{}", std::process::id()));
        fs::create_dir_all(&dir).unwrap();
        let no = wait(Way::saying(&dir, "{\"error\": \"Full.\", \"why\": \"full\"}\n").enter("x\n".into()).unwrap());
        assert_eq!(no, Answer::No { why: "full".into(), text: "Full.".into() });
        let Answer::No { why, .. } = wait(Way::saying(&dir, "nothing").enter("x\n".into()).unwrap()) else { panic!() };
        assert_eq!(why, "stopped");
        fs::remove_dir_all(dir).unwrap();
    }
}
