//! The saves: files that the server writes (DRGATE_DB). The main one is runtime\gate_db.json, the others are
//! runtime\saves\NAME.json. Backups are runtime\saves\backups\NAME\TIME.json, with MAIN as the name of the main one.
//! Nothing here removes a save: one that is deleted or replaced goes to the backups.
//! If others play on this server, a backup has its key next to it, TIME.key (server/keep.py): without that one, the accounts in the save are worth nothing.
//! The friends, groups and whispers are a file of their own, TIME.social.
use crate::json::Json;
use crate::win;
use std::fs::{self, OpenOptions};
use std::io::{self, Write};
use std::os::windows::fs::MetadataExt;
use std::path::{Path, PathBuf};

const MAIN: &str = "gate_db";
const EMPTY: &str = "{\"avatars\": {}}";

#[derive(Debug, PartialEq)]
pub enum State {
    /// No character yet: the game begins with making one
    Empty,
    Characters(Vec<String>),
    /// Not a save, or a broken one
    Unreadable,
}

pub struct Save {
    /// Empty for the main one
    pub name: String,
    pub state: State,
    /// Local time of the last change, if there is a file
    pub time: Option<String>,
}

pub struct Backup {
    pub save: String,
    pub time: String,
    pub state: State,
    path: PathBuf,
}

pub struct Saves {
    runtime: PathBuf,
}

fn read(path: &Path) -> State {
    let text = match fs::read_to_string(path) {
        Ok(text) => text,
        Err(e) if e.kind() == io::ErrorKind::NotFound => return State::Empty,
        Err(_) => return State::Unreadable,
    };
    match Json::parse(&text).as_ref().and_then(|j| j.get("avatars")) {
        Some(Json::Object(list)) if list.is_empty() => State::Empty,
        Some(Json::Object(list)) => State::Characters(
            list.iter()
                .map(|(_, a)| match a.get("name") {
                    Some(Json::Text(name)) if !name.is_empty() => name.clone(),
                    _ => "?".into(),
                })
                .collect(),
        ),
        _ => State::Unreadable,
    }
}

fn json_files(dir: &Path) -> Vec<(String, PathBuf)> {
    let entries = fs::read_dir(dir).into_iter().flatten().flatten().map(|e| e.path());
    entries
        .filter(|p| p.is_file() && p.extension().is_some_and(|e| e.eq_ignore_ascii_case("json")))
        .filter_map(|p| Some((p.file_stem()?.to_str()?.to_string(), p)))
        .collect()
}

/// A name that Windows takes as a file name and that is not used for something else
pub fn valid_name(name: &str) -> bool {
    let device = name.split('.').next().unwrap_or("").trim_end().to_uppercase();
    let numbered =
        |d: &str| device.strip_prefix(d).is_some_and(|n| n.chars().count() == 1 && !n.starts_with(|c: char| c.is_alphabetic()));
    !name.is_empty()
        && name.chars().count() <= 40
        && name.trim() == name
        && !name.ends_with('.')
        && !name.contains(|c: char| c.is_control() || "<>:\"/\\|?*".contains(c))
        && !["CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"].contains(&device.as_str())
        && !numbered("COM")
        && !numbered("LPT")
        && !name.eq_ignore_ascii_case(MAIN)
}

impl Saves {
    pub fn folder(&self) -> &Path {
        &self.runtime
    }

    pub fn new(runtime: &Path) -> Saves {
        Saves { runtime: runtime.into() }
    }

    pub fn path(&self, name: &str) -> PathBuf {
        if name.is_empty() {
            return self.runtime.join(format!("{MAIN}.json"));
        }
        self.runtime.join("saves").join(format!("{name}.json"))
    }

    pub fn exists(&self, name: &str) -> bool {
        name.is_empty() || (valid_name(name) && self.path(name).is_file())
    }

    /// The main one is always there, also without a file.
    pub fn list(&self) -> Vec<Save> {
        let mut others: Vec<String> =
            json_files(&self.runtime.join("saves")).into_iter().map(|(name, _)| name).filter(|n| valid_name(n)).collect();
        others.sort_by_key(|n| n.to_lowercase());
        std::iter::once(String::new())
            .chain(others)
            .map(|name| {
                let path = self.path(&name);
                let time = fs::metadata(&path).ok().map(|m| win::local_time(m.last_write_time()));
                Save { state: read(&path), name, time }
            })
            .collect()
    }

    /// The newest first
    pub fn backups(&self) -> Vec<Backup> {
        let folders = fs::read_dir(self.runtime.join("saves").join("backups")).into_iter().flatten().flatten();
        let mut list = Vec::new();
        for folder in folders {
            let Ok(folder_name) = folder.file_name().into_string() else { continue };
            let save = if folder_name == MAIN { String::new() } else { folder_name };
            if save.is_empty() || valid_name(&save) {
                let files = json_files(&folder.path()).into_iter();
                list.extend(files.map(|(time, path)| Backup { save: save.clone(), time, state: read(&path), path }));
            }
        }
        list.sort_by(|a, b| b.time.cmp(&a.time));
        list
    }

    pub fn create(&self, name: &str) -> io::Result<()> {
        let path = self.path(name);
        fs::create_dir_all(self.runtime.join("saves"))?;
        OpenOptions::new().write(true).create_new(true).open(path)?.write_all(EMPTY.as_bytes())
    }

    /// A file name for a backup that is not taken
    fn backup_path(&self, name: &str) -> io::Result<PathBuf> {
        let dir = self.runtime.join("saves").join("backups").join(if name.is_empty() { MAIN } else { name });
        fs::create_dir_all(&dir)?;
        let now = win::now().replace(':', ".");
        let mut path = dir.join(format!("{now}.json"));
        for n in 2.. {
            if !path.exists() {
                break;
            }
            path = dir.join(format!("{now} ({n}).json"));
        }
        Ok(path)
    }

    pub fn back_up(&self, name: &str) -> io::Result<()> {
        let to = self.backup_path(name)?;
        self.keep_key(name, &to)?;
        let part = to.with_extension("tmp"); // half a copy is not a backup
        fs::copy(self.path(name), &part)?;
        fs::rename(part, to)
    }

    /// The save goes to the backups.
    pub fn delete(&self, name: &str) -> io::Result<()> {
        let to = self.backup_path(name)?;
        self.keep_key(name, &to)?;
        fs::rename(self.path(name), to)?;
        match fs::remove_file(self.social(name)) {
            Err(e) if e.kind() != io::ErrorKind::NotFound => Err(e),
            _ => Ok(()), // a new save with this name does not get these friends
        }
    }

    /// Friends, groups and whispers of a save (server/friends.py)
    fn social(&self, name: &str) -> PathBuf {
        let path = self.path(name);
        path.with_file_name("social").join(path.file_name().unwrap())
    }

    fn door(&self, file: &str) -> PathBuf {
        self.runtime.join("server_pki").join(file)
    }

    /// The friends and the key of this server go next to a backup of its save.
    fn keep_key(&self, name: &str, backup: &Path) -> io::Result<()> {
        if self.social(name).exists() {
            fs::copy(self.social(name), backup.with_extension("social"))?;
        }
        if self.door("door.key").exists() {
            fs::copy(self.door("door.key"), backup.with_extension("key"))?;
        }
        Ok(())
    }

    /// The server gets the key of this backup, if it has one of its own. The certificate is made anew from it (server/door.py).
    fn bring_key(&self, backup: &Path) -> io::Result<()> {
        let key = backup.with_extension("key");
        if !key.exists() || fs::read(&key)? == fs::read(self.door("door.key")).unwrap_or_default() {
            return Ok(());
        }
        fs::create_dir_all(self.runtime.join("server_pki"))?;
        let part = self.door("door.key.tmp");
        fs::copy(&key, &part)?;
        if self.door("door.crt").exists() {
            fs::remove_file(self.door("door.crt"))?;
        }
        fs::rename(part, self.door("door.key"))
    }

    /// The friends of this backup. An older one has none with it: then those of now stay.
    fn bring_social(&self, name: &str, backup: &Path) -> io::Result<()> {
        let (from, to) = (backup.with_extension("social"), self.social(name));
        if !from.exists() {
            return Ok(());
        }
        fs::create_dir_all(to.parent().unwrap())?;
        let part = to.with_extension("restore.tmp");
        fs::copy(&from, &part)?;
        fs::rename(part, to)
    }

    /// The save that is there now goes to the backups. The backup stays.
    pub fn restore(&self, backup: &Backup) -> io::Result<()> {
        if read(&backup.path) == State::Unreadable {
            return Err(io::ErrorKind::InvalidData.into());
        }
        let path = self.path(&backup.save);
        let part = path.with_extension("restore.tmp");
        fs::copy(&backup.path, &part)?;
        if path.exists() {
            let old = self.backup_path(&backup.save)?;
            self.keep_key(&backup.save, &old)?;
            fs::rename(&path, &old)?;
            return fs::rename(&part, &path).and_then(|_| self.bring_rest(backup)).inspect_err(|_| {
                let _ = fs::rename(&old, &path);
                let _ = self.bring_social(&backup.save, &old);
            });
        }
        fs::rename(part, path)?;
        self.bring_rest(backup)
    }

    /// The key last: with one that does not belong to the save, every password in it is void.
    fn bring_rest(&self, backup: &Backup) -> io::Result<()> {
        self.bring_social(&backup.save, &backup.path)?;
        self.bring_key(&backup.path)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn folder(test: &str) -> Saves {
        let dir = std::env::temp_dir().join(format!("lightkeeper-saves-{}-{test}", std::process::id()));
        let _ = fs::remove_dir_all(&dir); // of an older run with the same number
        fs::create_dir_all(&dir).unwrap();
        Saves::new(&dir)
    }

    fn write(saves: &Saves, name: &str, character: &str) {
        fs::write(saves.path(name), format!("{{\"avatars\": {{\"1\": {{\"name\": \"{character}\"}}}}}}")).unwrap();
    }

    fn character(name: &str) -> State {
        State::Characters(vec![name.into()])
    }

    #[test]
    fn a_new_save_is_empty_and_does_not_replace_another() {
        let s = folder("new");
        assert_eq!(s.list().len(), 1);
        assert!(s.list()[0].time.is_none());
        s.create("Año 2").unwrap();
        assert_eq!(read(&s.path("Año 2")), State::Empty);
        write(&s, "Año 2", "A");
        assert!(s.create("año 2").is_err());
        assert_eq!(s.list()[1].state, character("A"));
        assert!(s.exists("Año 2") && s.exists("") && !s.exists("other") && !s.exists(r"..\gate_db"));
    }

    #[test]
    fn a_deleted_save_comes_back() {
        for name in ["", "second"] {
            let s = folder(&format!("delete{name}"));
            s.create("other").unwrap();
            write(&s, name, "A");
            s.delete(name).unwrap();
            assert!(!s.path(name).exists());
            let b = s.backups();
            assert_eq!((b.len(), b[0].save.as_str(), &b[0].state), (1, name, &character("A")));
            s.restore(&b[0]).unwrap();
            assert_eq!(read(&s.path(name)), character("A"));
            assert_eq!(s.backups().len(), 1);
            assert!(s.delete("missing").is_err());
        }
    }

    #[test]
    fn restoring_keeps_what_was_there() {
        let s = folder("restore");
        write(&s, "", "old");
        s.back_up("").unwrap();
        s.back_up("").unwrap(); // in the same second: another name
        write(&s, "", "new");
        let b = s.backups();
        assert_eq!(b.len(), 2);
        s.restore(&b[1]).unwrap();
        assert_eq!(read(&s.path("")), character("old"));
        assert_eq!(s.backups().iter().filter(|b| b.state == character("new")).count(), 1);
    }

    #[test]
    fn a_backup_brings_the_key_of_the_server_back() {
        let s = folder("key");
        write(&s, "", "old");
        fs::create_dir_all(s.runtime.join("server_pki")).unwrap();
        fs::write(s.door("door.key"), "first").unwrap();
        fs::write(s.door("door.crt"), "of the first").unwrap();
        s.back_up("").unwrap();
        s.restore(&s.backups()[0]).unwrap(); // the same key: nothing to do
        assert_eq!(fs::read_to_string(s.door("door.crt")).unwrap(), "of the first");
        write(&s, "", "new");
        fs::write(s.door("door.key"), "second").unwrap();
        let list = s.backups();
        let first = list.iter().rfind(|b| b.state == character("old")).unwrap();
        s.restore(first).unwrap();
        assert_eq!(fs::read_to_string(s.door("door.key")).unwrap(), "first");
        assert!(!s.door("door.crt").exists()); // the server makes one for this key
        let list = s.backups();
        let new = list.iter().find(|b| b.state == character("new")).unwrap(); // and the way back
        s.restore(new).unwrap();
        assert_eq!(fs::read_to_string(s.door("door.key")).unwrap(), "second");
        fs::remove_file(list.iter().rfind(|b| b.state == character("old")).unwrap().path.with_extension("key")).unwrap();
    }

    #[test]
    fn a_backup_brings_the_friends_back() {
        for name in ["", "second"] {
            let s = folder(&format!("friends{name}"));
            s.create("other").unwrap();
            let now = || fs::read_to_string(s.social(name)).unwrap();
            write(&s, name, "older"); // one from before friends were in the backups
            s.back_up(name).unwrap();
            fs::create_dir_all(s.social(name).parent().unwrap()).unwrap();
            fs::write(s.social(name), "then").unwrap();
            write(&s, name, "A");
            s.back_up(name).unwrap();
            fs::write(s.social(name), "now").unwrap();
            write(&s, name, "B");
            let find = |c: &str| s.backups().into_iter().find(|b| b.state == character(c)).unwrap();
            s.restore(&find("older")).unwrap();
            assert_eq!(now(), "now");
            s.restore(&find("A")).unwrap();
            assert_eq!(now(), "then");
            s.restore(&find("B")).unwrap(); // and the way back
            assert_eq!(now(), "now");
            s.delete(name).unwrap();
            assert!(!s.social(name).exists());
            s.restore(&find("A")).unwrap();
            assert_eq!(now(), "then");
        }
    }

    #[test]
    fn a_restore_that_fails_leaves_the_key_of_the_save() {
        let s = folder("half");
        let there = || (read(&s.path("")), fs::read_to_string(s.door("door.key")).unwrap());
        for dir in ["server_pki", "social"] {
            fs::create_dir_all(s.runtime.join(dir)).unwrap();
        }
        write(&s, "", "old");
        fs::write(s.door("door.key"), "first").unwrap();
        fs::write(s.social(""), "then").unwrap();
        s.back_up("").unwrap();
        write(&s, "", "new");
        fs::write(s.door("door.key"), "second").unwrap();
        fs::write(s.social(""), "now").unwrap();
        let old = s.backups().pop().unwrap();
        fs::create_dir_all(s.door("door.key.tmp")).unwrap(); // the key cannot be written
        assert!(s.restore(&old).is_err());
        assert_eq!(there(), (character("new"), "second".into()));
        assert_eq!(fs::read_to_string(s.social("")).unwrap(), "now");
        fs::remove_dir(s.door("door.key.tmp")).unwrap();
        fs::create_dir_all(s.social("").with_extension("restore.tmp")).unwrap(); // the friends cannot
        assert!(s.restore(&old).is_err());
        assert_eq!(there(), (character("new"), "second".into()));
    }

    #[test]
    fn a_broken_backup_changes_nothing() {
        let s = folder("broken");
        write(&s, "", "good");
        s.back_up("").unwrap();
        let b = s.backups();
        fs::write(&b[0].path, "{\"avatars\": {\"1\"").unwrap();
        assert!(s.restore(&b[0]).is_err());
        assert_eq!(read(&s.path("")), character("good"));
        assert_eq!(s.backups().len(), 1);
    }

    #[test]
    fn names() {
        for good in ["a", "Año 2", "Ana - prueba", "v1.2", "COMMON", "común"] {
            assert!(valid_name(good), "{good}");
        }
        for bad in [
            "",
            " a",
            "a ",
            "a.",
            "..",
            r"a\b",
            "a/b",
            "a:b",
            "nul",
            "NUL.x",
            "com1",
            "LPT9.a",
            "Gate_DB",
            "a\nb",
            &"x".repeat(41),
        ] {
            assert!(!valid_name(bad), "{bad}");
        }
    }
}
