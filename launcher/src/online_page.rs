//! The page "Online": where the player plays, alone or on a server, and the one form for signing up and logging in.
use super::*;
use crate::online::{read_invite, request, Answer, Knock, Server};

/// How often the page looks whether the servers answer, in seconds
const LOOK: f32 = 20.0;
const LONGEST: [usize; 3] = [320, 40, 128];

/// Signing up or logging in
pub struct Form {
    sign_up: bool,
    /// The invite, the name and the password
    fields: [String; 3],
    /// The field that is written in
    at: Option<usize>,
    /// While the server is asked
    knock: Option<Knock>,
    error: String,
    /// One of the list, which wants a password again: its invite is known
    server: Option<Server>,
}

impl Drop for Form {
    fn drop(&mut self) {
        // SAFETY: zeros are valid text. So that the password does not stay in the memory of this program
        unsafe { self.fields[2].as_bytes_mut() }.fill(0);
    }
}

impl Form {
    pub fn new(sign_up: bool, server: Option<Server>) -> Form {
        let name = server.as_ref().map(|s| s.account.clone()).unwrap_or_default();
        let at = if server.is_some() { 2 } else { 0 };
        // With room from the start: a text that grows leaves copies of itself behind
        let copied = if cfg!(test) || server.is_some() { String::new() } else { crate::win::clipboard().trim().to_string() };
        let invite = if read_invite(&copied).is_some() { copied } else { String::new() }; // he comes from the message with it
        let at = if invite.is_empty() { at } else { 1 };
        let fields = [invite, name, String::with_capacity(4 * LONGEST[2])];
        Form { sign_up, fields, at: Some(at), knock: None, error: String::new(), server }
    }

    pub fn write(&mut self, letter: char) {
        let Some(n) = self.at.filter(|_| self.knock.is_none()) else { return };
        match letter {
            '\u{8}' => {
                self.fields[n].pop();
            }
            '\u{16}' => {
                let text = crate::win::clipboard();
                text.trim().chars().for_each(|l| self.add(n, l));
            }
            l => self.add(n, l),
        }
    }

    fn add(&mut self, n: usize, letter: char) {
        if !letter.is_control() && self.fields[n].chars().count() < LONGEST[n] {
            self.fields[n].push(letter);
        }
    }

    pub fn leave_fields(&mut self) {
        self.at = None;
    }

    fn invite(&self) -> String {
        self.server.as_ref().map_or_else(|| self.fields[0].trim().to_string(), Server::invite)
    }
}

impl Ui<'_> {
    /// The server that he plays on; None when he plays alone
    pub fn chosen_server(&self) -> Option<&Server> {
        self.servers.find(&self.settings.server)
    }

    fn look_at_servers(&mut self) {
        if self.looked.is_none_or(|t| self.time - t > LOOK) {
            self.looked = Some(self.time);
            self.watch.look(self.servers.list.iter().map(|s| s.address.clone()).collect());
        }
    }

    pub fn online_page(&mut self, c: &mut Canvas) {
        self.hear_answer();
        self.look_at_servers();
        if let Some(form) = self.form.take() {
            return self.form_page(c, form);
        }
        let mut y = self.begin(c, self.tr("Online", "En línea"));
        let right = LIST.right() - 12.0;
        let (chosen, choose) = (self.tr("CHOSEN", "ELEGIDO"), self.tr("CHOOSE", "ELEGIR"));
        self.section(c, &mut y, self.tr("WHERE YOU PLAY", "DÓNDE JUEGAS"));
        let alone = self.chosen_server().is_none();
        let heading = self.tr("Solo", "En solitario");
        let detail = if self.host_state().is_some() {
            self.tr("Your own server is open: Play goes there, and friends see you.", "Tu servidor está abierto: Jugar te lleva allí, con los demás.")
        } else {
            self.tr("On this PC, with your own saves. It needs no internet.", "En este PC, con tus partidas. No necesita internet.")
        };
        let top = self.row(c, &mut y, true, alone, heading, detail, 160.0);
        if self.corner_button(c, "solo:", right, top, if alone { chosen } else { choose }, !alone).0 {
            self.settings.server.clear();
        }
        let (mut again, mut forget, mut tend) = (None, None, None);
        for s in self.servers.list.clone() {
            let there = self.watch.there(&s.address);
            let state = match there {
                None => self.tr("looking…", "buscando…"),
                Some(true) => self.tr("online", "en línea"),
                Some(false) => self.tr("offline", "desconectado"),
            };
            let detail = format!("{state}  ·  {} {}", self.tr("you are", "eres"), s.account);
            let here = self.settings.server == s.print;
            let top = self.row(c, &mut y, there != Some(false), here, &s.name, &detail, 540.0);
            let (pressed, x) =
                self.corner_button(c, &format!("forget:{}", s.print), right, top, self.tr("REMOVE", "QUITAR"), true);
            if pressed {
                forget = Some(s.print.clone());
            }
            let (pressed, x) =
                self.corner_button(c, &format!("again:{}", s.print), x - 10.0, top, self.tr("LOG IN", "ENTRAR"), true);
            if pressed {
                again = Some(s.clone());
            }
            let label = if here { chosen } else { choose };
            let (pressed, left) = self.corner_button(c, &format!("server:{}", s.print), x - 10.0, top, label, !here);
            if pressed {
                self.settings.server = s.print.clone();
            }
            let has_role = matches!(s.role.as_str(), "moderator" | "admin");
            if has_role && self.corner_button(c, &format!("tend:{}", s.print), left - 10.0, top, self.tr("MODERATE", "MODERAR"), true).0 {
                tend = Some(s);
            }
        }
        y += 10.0;
        self.section(c, &mut y, self.tr("ANOTHER SERVER", "OTRO SERVIDOR"));
        let heading = self.tr("Join a server", "Unirse a un servidor");
        let detail = self.tr("You need an invite from whoever runs it.", "Necesitas una invitación de quien lo lleva.");
        let top = self.row(c, &mut y, true, false, heading, detail, 300.0);
        let can = self.checks.way.is_some();
        let (log_in, x) = self.corner_button(c, "log in:", right, top, self.tr("LOG IN", "ENTRAR"), can);
        let (sign_up, _) = self.corner_button(c, "sign up:", x - 10.0, top, self.tr("SIGN UP", "CREAR CUENTA"), can);
        y += 10.0;
        self.section(c, &mut y, self.tr("WITH FRIENDS", "CON AMIGOS"));
        self.host_row(c, &mut y);
        self.end(c, y);

        if let Some(server) = tend {
            self.tend(server);
        } else if let Some(server) = again.filter(|_| can) {
            self.form = Some(Form::new(false, Some(server)));
        } else if log_in || sign_up {
            self.form = Some(Form::new(sign_up, None));
        } else if let Some(print) = forget {
            if self.settings.server == print {
                self.settings.server.clear();
            }
            let result = self.servers.forget(&print);
            self.report(result);
        }
    }

    #[allow(clippy::too_many_arguments)]
    /// A field for a text. True: he wants to write in it
    pub fn field(&mut self, c: &mut Canvas, id: &str, r: Rect, text: &str, hint: &str, writes: bool, can: bool) -> bool {
        let (pressed, hot) = self.press(id, r, can);
        let chosen = pressed || (self.down && hot) || self.focus.as_deref() == Some(id);
        let writes = (writes || chosen) && can;
        c.round(r, 6.0, if hot || writes { HOVER } else { CONTROL });
        if writes {
            c.frame(r, 6.0, BLUE);
        }
        if text.is_empty() {
            c.text(Font::Body, 15.0, r.x + 12.0, r.y + 7.0, alpha(MUTED, 0.8), hint);
        }
        // The end of a long text stays in sight
        let mut shown = text;
        while c.width(Font::Body, 15.0, shown) > r.w - 26.0 {
            shown = &shown[shown.chars().next().map_or(0, char::len_utf8)..];
        }
        c.text(Font::Body, 15.0, r.x + 12.0, r.y + 7.0, if can { TEXT } else { MUTED }, shown);
        if writes && self.time.fract() < 0.55 {
            let x = r.x + 13.0 + c.width(Font::Body, 15.0, shown);
            c.fill(rect(x, r.y + 9.0, 1.2, 18.0), TEXT);
        }
        chosen
    }

    fn form_page(&mut self, c: &mut Canvas, mut form: Form) {
        let title = if form.sign_up { self.tr("Sign up", "Crear cuenta") } else { self.tr("Log in", "Entrar") };
        let mut y = self.begin(c, title);
        let labels = [
            (self.tr("INVITE", "INVITACIÓN"), self.tr("Paste it here with Ctrl+V", "Pégala aquí con Ctrl+V")),
            (self.tr("NAME", "NOMBRE"), ""),
            (self.tr("PASSWORD", "CONTRASEÑA"), ""),
        ];
        let waiting = form.knock.is_some();
        for (n, (label, hint)) in labels.into_iter().enumerate() {
            if n == 0 && form.server.is_some() {
                continue;
            }
            self.section(c, &mut y, label);
            let field = rect(LIST.x, y - 4.0, 560.0, 36.0);
            let hidden = "•".repeat(form.fields[2].chars().count());
            let text = if n == 2 { &hidden } else { &form.fields[n] };
            if self.field(c, &format!("field:{n}"), field, text, hint, form.at == Some(n), !waiting) {
                form.at = Some(n);
            }
            y += 48.0;
        }
        let text = if waiting {
            self.tr("Asking the server…", "Preguntando al servidor…").to_string()
        } else if !form.error.is_empty() {
            form.error.clone()
        } else if form.sign_up {
            self.tr(
                "Use a password that you have nowhere else. The server never gets to see it.",
                "Usa una contraseña que no tengas en ningún otro sitio. El servidor nunca llega a verla.",
            )
            .into()
        } else {
            self.tr("After this, Play takes you there by itself.", "Después, Jugar te lleva allí directamente.").into()
        };
        for line in wrap(c, &text, 640.0) {
            c.text(Font::Body, 15.0, LIST.x, y, if form.error.is_empty() || waiting { MUTED } else { TEXT }, &line);
            y += 23.0;
        }
        y += 12.0;
        let full = (form.server.is_some() || !form.fields[0].is_empty()) && !form.fields[1].is_empty() && !form.fields[2].is_empty();
        let label = if form.sign_up { self.tr("SIGN UP", "CREAR CUENTA") } else { self.tr("LOG IN", "ENTRAR") };
        let (mut go, x) = self.corner_button(c, "form go", LIST.x + 560.0, y, label, full && !waiting);
        let (back, _) = self.corner_button(c, "form back", x - 10.0, y, self.tr("BACK", "VOLVER"), true);
        // Enter in a field goes on too
        go |= self.enter && !self.covered && full && !waiting;
        if go {
            self.enter = false;
        }
        self.end(c, y + 40.0);
        if back {
            return; // what was asked ends with the form
        }
        if go {
            self.knock(&mut form);
        }
        self.form = Some(form);
    }

    fn knock(&mut self, form: &mut Form) {
        let invite = form.invite();
        if read_invite(&invite).is_none() {
            form.error = self
                .tr("This is not a whole invite. Copy all of it and paste it again.", "Esta invitación no está entera. Cópiala toda y pégala otra vez.")
                .into();
            return;
        }
        let Some(way) = &self.checks.way else { return };
        let todo = if form.sign_up { "sign up" } else { "log in" };
        form.error.clear();
        match way.enter(request(&invite, Some((todo, form.fields[1].trim(), &form.fields[2])))) {
            Ok(knock) => form.knock = Some(knock),
            Err(e) => form.error = format!("{} {e}", self.tr("It could not be done.", "No se ha podido hacer.")),
        }
    }

    fn hear_answer(&mut self) {
        let Some(answer) = self.form.as_ref().and_then(|f| f.knock.as_ref()).and_then(Knock::answer) else { return };
        let Some(mut form) = self.form.take() else { return };
        form.knock = None;
        match answer {
            Answer::No { text, .. } => {
                let nothing = self.tr("It did not work. Try again in a moment.", "No ha funcionado. Prueba otra vez en un momento.");
                form.error = if text.is_empty() { nothing.into() } else { text };
                self.form = Some(form);
            }
            Answer::In { server, role, recovery, news, wait } => {
                let Some((address, print)) = read_invite(&form.invite()) else { return };
                let name = if server.is_empty() { address.clone() } else { server };
                let account = form.fields[1].trim().to_string();
                self.settings.server = print.clone();
                let result = self.servers.add(Server { address, print, name, account, role });
                self.looked = None;
                if !self.report(result) {
                    return;
                }
                let mut text = news.join(" ");
                let code = recovery.clone();
                if !recovery.is_empty() {
                    let keep = self.tr(
                        "Keep this code. It is the only way back in if you forget your password:",
                        "Guarda este código. Es la única forma de volver a entrar si olvidas la contraseña:",
                    );
                    text = format!("{keep} {recovery}  {text}");
                }
                if wait > 0 {
                    let line = self.tr(
                        "The server is full right now. Press Play and you wait in the line; you come in by yourself.",
                        "El servidor está lleno ahora mismo. Pulsa Jugar para esperar en la cola; entrarás automáticamente.",
                    );
                    text = format!("{text} {line}");
                }
                if text.is_empty() {
                    self.page = Page::Play;
                } else if !code.is_empty() {
                    self.dialog = Some(Dialog::Code { text: text.trim().into(), code, copied: false });
                } else {
                    self.dialog = Some(Dialog::Note(text.trim().into()));
                }
            }
        }
    }
}
