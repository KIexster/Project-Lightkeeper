//! The few Windows calls that the standard library lacks.
use std::ffi::c_void;
use std::io;
use std::os::windows::fs::OpenOptionsExt;
use std::os::windows::io::AsRawHandle;
use std::path::Path;
use std::process::Child;

pub type Handle = *mut c_void;

/// SYSTEMTIME: year, month, day of the week, day, hour, minute, second, milliseconds
type SystemTime = [u16; 8];

#[repr(C)]
#[derive(Default)]
struct BasicLimits {
    process_time: i64,
    job_time: i64,
    flags: u32,
    min_working_set: usize,
    max_working_set: usize,
    active_processes: u32,
    affinity: usize,
    priority_class: u32,
    scheduling_class: u32,
}

/// JOBOBJECT_EXTENDED_LIMIT_INFORMATION
#[repr(C)]
#[derive(Default)]
struct ExtendedLimits {
    basic: BasicLimits,
    io_counters: [u64; 6],
    process_memory: usize,
    job_memory: usize,
    peak_process_memory: usize,
    peak_job_memory: usize,
}

const EXTENDED_LIMITS: i32 = 9;
const KILL_ON_JOB_CLOSE: u32 = 0x2000;
const ERROR_ALREADY_EXISTS: u32 = 183;

#[link(name = "kernel32")]
extern "system" {
    fn CreateJobObjectW(security: *const c_void, name: *const u16) -> Handle;
    fn SetInformationJobObject(job: Handle, class: i32, info: *const c_void, size: u32) -> i32;
    fn AssignProcessToJobObject(job: Handle, process: Handle) -> i32;
    fn TerminateJobObject(job: Handle, code: u32) -> i32;
    fn CreateMutexW(security: *const c_void, owner: i32, name: *const u16) -> Handle;
    fn GetLastError() -> u32;
    fn LoadLibraryW(name: *const u16) -> Handle;
    fn GetProcAddress(library: Handle, name: *const u8) -> Handle;
    fn AttachConsole(process: u32) -> i32;
    fn GetUserDefaultUILanguage() -> u16;
    fn DeviceIoControl(
        file: Handle,
        code: u32,
        data: *const c_void,
        size: u32,
        out: *mut c_void,
        out_size: u32,
        returned: *mut u32,
        overlapped: *mut c_void,
    ) -> i32;
    fn GlobalAlloc(flags: u32, size: usize) -> Handle;
    fn GlobalLock(memory: Handle) -> *const u16;
    fn GlobalUnlock(memory: Handle) -> i32;
    fn GlobalSize(memory: Handle) -> usize;
    fn GetLocalTime(time: *mut SystemTime);
    fn FileTimeToSystemTime(file_time: *const u64, time: *mut SystemTime) -> i32;
    fn SystemTimeToTzSpecificLocalTime(zone: *const c_void, universal: *const SystemTime, local: *mut SystemTime) -> i32;
}
#[link(name = "user32")]
extern "system" {
    fn OpenClipboard(window: Handle) -> i32;
    fn CloseClipboard() -> i32;
    fn GetClipboardData(format: u32) -> Handle;
    fn EmptyClipboard() -> i32;
    fn SetClipboardData(format: u32, memory: Handle) -> Handle;
    fn SendMessageW(window: Handle, message: u32, w: usize, l: isize) -> isize;
    fn MessageBoxW(window: Handle, text: *const u16, title: *const u16, kind: u32) -> i32;
}

/// The text that was copied last, or nothing
pub fn clipboard() -> String {
    // SAFETY: the memory is only read while it is locked, and not beyond its size.
    unsafe {
        if OpenClipboard(std::ptr::null_mut()) == 0 {
            return String::new();
        }
        let memory = GetClipboardData(13); // CF_UNICODETEXT
        let text = if memory.is_null() { std::ptr::null() } else { GlobalLock(memory) };
        let mut out = String::new();
        if !text.is_null() {
            let all = std::slice::from_raw_parts(text, (GlobalSize(memory) / 2).min(4096));
            out = String::from_utf16_lossy(all.split(|c| *c == 0).next().unwrap_or(&[]));
            GlobalUnlock(memory);
        }
        CloseClipboard();
        out
    }
}

pub fn set_clipboard(text: &str) -> bool {
    let text = wide(text);
    // SAFETY: the memory has the size of the text, and belongs to Windows once it has taken it.
    unsafe {
        let memory = GlobalAlloc(2, text.len() * 2); // GMEM_MOVEABLE
        let place = if memory.is_null() { std::ptr::null() } else { GlobalLock(memory) } as *mut u16;
        if place.is_null() || OpenClipboard(std::ptr::null_mut()) == 0 {
            return false;
        }
        std::ptr::copy_nonoverlapping(text.as_ptr(), place, text.len());
        GlobalUnlock(memory);
        EmptyClipboard();
        let taken = !SetClipboardData(13, memory).is_null();
        CloseClipboard();
        taken
    }
}

pub fn wide(s: &str) -> Vec<u16> {
    s.encode_utf16().chain([0]).collect()
}

/// Windows ends every process in it when the launcher ends, however that happens: no server stays behind.
pub struct Job(Handle);

// SAFETY: a handle of the kernel, which any thread may use.
unsafe impl Send for Job {}

impl Job {
    pub fn new() -> io::Result<Job> {
        let limits =
            ExtendedLimits { basic: BasicLimits { flags: KILL_ON_JOB_CLOSE, ..Default::default() }, ..Default::default() };
        // SAFETY: the structure has the layout and the size that the class asks for, and outlives the call.
        unsafe {
            let job = CreateJobObjectW(std::ptr::null(), std::ptr::null());
            let size = std::mem::size_of::<ExtendedLimits>() as u32;
            if job.is_null() || SetInformationJobObject(job, EXTENDED_LIMITS, &limits as *const _ as *const c_void, size) == 0 {
                return Err(io::Error::last_os_error());
            }
            Ok(Job(job)) // never closed by us: that is the point
        }
    }

    pub fn add(&self, child: &Child) -> io::Result<()> {
        // SAFETY: both handles are open.
        match unsafe { AssignProcessToJobObject(self.0, child.as_raw_handle() as Handle) } {
            0 => Err(io::Error::last_os_error()),
            _ => Ok(()),
        }
    }

    /// Ends all processes in it now
    pub fn end(&self) {
        // SAFETY: the handle is open.
        unsafe { TerminateJobObject(self.0, 1) };
    }
}

/// False if another launcher has this name. The name is held until the process ends.
pub fn only_instance(name: &str) -> bool {
    // SAFETY: the name ends with a zero. The handle stays open on purpose.
    unsafe { !CreateMutexW(std::ptr::null(), 0, wide(name).as_ptr()).is_null() && GetLastError() != ERROR_ALREADY_EXISTS }
}

/// Started from a terminal: write there.
pub fn use_parent_console() {
    // SAFETY: no pointers. It fails without a terminal, which is fine.
    unsafe { AttachConsole(u32::MAX) };
}

pub fn error_box(text: &str) {
    // SAFETY: both strings end with a zero and outlive the call. 0x10 is the error icon.
    unsafe { MessageBoxW(std::ptr::null_mut(), wide(text).as_ptr(), wide("Project Lightkeeper").as_ptr(), 0x10) };
}

/// TASKDIALOGCONFIG
#[repr(C, packed)]
struct TaskDialog {
    size: u32,
    parent: Handle,
    instance: Handle,
    flags: u32,
    buttons: u32,
    title: *const u16,
    icon: *const u16,
    heading: *const u16,
    text: *const u16,
    own_buttons: (u32, Unaligned),
    default_button: i32,
    choices: (u32, Unaligned),
    default_choice: i32,
    more: [Unaligned; 6],
    callback: extern "system" fn(Handle, u32, usize, isize, isize) -> i32,
    data: isize,
    width: u32,
}

/// A pointer that is not used here, at any address
type Unaligned = [u32; 2];

type Text<'a> = &'a mut dyn FnMut() -> Option<String>;

struct Waiting<'a> {
    text: Text<'a>,
    shown: String,
    over: bool,
}

extern "system" fn look(window: Handle, message: u32, _: usize, _: isize, data: isize) -> i32 {
    if message == 4 {
        // SAFETY: the timer, five times a second, in the thread that waits in wait_box and has given this address. The text outlives the call.
        unsafe {
            let waiting = &mut *(data as *mut Waiting);
            match (waiting.text)() {
                _ if waiting.over => {}
                Some(text) if text == waiting.shown => {}
                Some(text) => {
                    SendMessageW(window, 0x400 + 108, 0, wide(&text).as_ptr() as isize); // TDM_SET_ELEMENT_TEXT
                    waiting.shown = text;
                }
                None => {
                    waiting.over = true;
                    SendMessageW(window, 0x400 + 102, 2, 0); // TDM_CLICK_BUTTON: closes it
                }
            }
        }
    }
    0
}

/// A box with a text that changes, until there is none any more (true) or he has pressed Cancel (false)
pub fn wait_box(heading: &str, text: Text) -> bool {
    let Some(first) = text() else { return true };
    let (title, heading, content) = (wide("Project Lightkeeper"), wide(heading), wide(&first));
    let mut waiting = Waiting { text, shown: first, over: false };
    // SAFETY: the structure is the one of Windows, and everything in it outlives the call. The function is looked up here and not
    // linked: only programs with the manifest have it, and the tests have none.
    unsafe {
        let call = GetProcAddress(LoadLibraryW(wide("comctl32.dll").as_ptr()), c"TaskDialogIndirect".as_ptr().cast());
        if call.is_null() {
            while let Some(_text) = (waiting.text)() {
                std::thread::sleep(std::time::Duration::from_millis(200));
            }
            return true;
        }
        let call: extern "system" fn(*const TaskDialog, *mut i32, *mut i32, *mut i32) -> i32 = std::mem::transmute(call);
        let config = TaskDialog {
            size: size_of::<TaskDialog>() as u32,
            parent: std::ptr::null_mut(),
            instance: std::ptr::null_mut(),
            flags: 0x0800, // with a timer
            buttons: 8,    // Cancel
            title: title.as_ptr(),
            icon: 65533 as *const u16, // information
            heading: heading.as_ptr(),
            text: content.as_ptr(),
            own_buttons: (0, [0; 2]),
            default_button: 0,
            choices: (0, [0; 2]),
            default_choice: 0,
            more: [[0; 2]; 6],
            callback: look,
            data: &raw mut waiting as isize,
            width: 0,
        };
        let none = std::ptr::null_mut;
        call(&config, none(), none(), none());
    }
    waiting.over
}

/// Is Windows in Spanish?
pub fn system_is_spanish() -> bool {
    // SAFETY: no pointers
    unsafe { GetUserDefaultUILanguage() & 0x3FF == 0x0A }
}

/// Makes `link` a junction: a folder that leads to `target`, a full path on a disk of this computer. Needs no rights.
pub fn link_folder(link: &Path, target: &Path) -> io::Result<()> {
    let shown = wide(&target.to_string_lossy());
    let real = wide(&format!(r"\??\{}", target.display()));
    let (real_size, shown_size) = (real.len() as u16 * 2 - 2, shown.len() as u16 * 2 - 2);
    // REPARSE_DATA_BUFFER for a mount point: the kind, the size of the rest, and two texts, each with a zero at its end
    let mut data = 0xA000_0003u32.to_le_bytes().to_vec();
    for n in [8 + real_size + shown_size + 4, 0, 0, real_size, real_size + 2, shown_size].iter().chain(&real).chain(&shown) {
        data.extend(n.to_le_bytes());
    }
    std::fs::create_dir(link)?;
    let made = (|| {
        // The folder itself: FILE_FLAG_BACKUP_SEMANTICS and FILE_FLAG_OPEN_REPARSE_POINT
        let folder = std::fs::OpenOptions::new().write(true).custom_flags(0x0220_0000).open(link)?;
        let mut returned = 0;
        // SAFETY: the data has its size and outlives the call; the handle is open. The code is FSCTL_SET_REPARSE_POINT.
        let done = unsafe {
            let (file, data, size) = (folder.as_raw_handle() as Handle, data.as_ptr() as *const c_void, data.len() as u32);
            DeviceIoControl(file, 0x0009_00A4, data, size, std::ptr::null_mut(), 0, &mut returned, std::ptr::null_mut())
        };
        if done == 0 {
            return Err(io::Error::last_os_error());
        }
        Ok(())
    })();
    if made.is_err() {
        let _ = std::fs::remove_dir(link); // still empty
    }
    made
}

fn time_text(t: SystemTime) -> String {
    format!("{:04}-{:02}-{:02} {:02}:{:02}:{:02}", t[0], t[1], t[3], t[4], t[5], t[6])
}

/// The local time, in a form that sorts
pub fn now() -> String {
    let mut t = SystemTime::default();
    // SAFETY: it fills the structure.
    unsafe { GetLocalTime(&mut t) };
    time_text(t)
}

/// The same for the time of a file (100 ns since 1601)
pub fn local_time(file_time: u64) -> String {
    let (mut universal, mut local) = (SystemTime::default(), SystemTime::default());
    // SAFETY: FILETIME has the layout of a little-endian u64 and needs less alignment; both structures get filled.
    unsafe {
        FileTimeToSystemTime(&file_time, &mut universal);
        SystemTimeToTzSpecificLocalTime(std::ptr::null(), &universal, &mut local);
    }
    time_text(local)
}
