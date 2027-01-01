//! The player's own server, a part of the page "Online": open and close it, invite friends, and look after who plays there.
use super::*;
use crate::host::{players, wish, wish_for, Hosting, Player, Question, State};
use crate::json::Json;
use crate::online::{read_invite, Server, Watch};
use crate::settings::HOST_MOST;

/// How often the list of players is asked for, in seconds
const EVERY: f32 = 3.0;
/// How long the second click of a ban is waited for, in seconds
const SURE: f32 = 5.0;
const LONGEST: [usize; 2] = [40, 200];

#[derive(Default)]
pub struct HostView {
    pub shown: bool,
    /// Not the own server: that of somebody else, where he is an admin or a moderator
    remote: Option<Server>,
    /// The field that is written in: the name, or the address for friends
    at: Option<usize>,
    players: Vec<Player>,
    /// Who and why, then what he has written last
    reports: Vec<(String, Vec<String>)>,
    /// Who is to be banned if there is a second click, and when the first one was
    sure: Option<(String, f32)>,
    asked: f32,
    list: Option<Question>,
    told: Option<Question>,
    /// What the player wants now: an invite, to put out ...
    act: Option<Question>,
    reach: Option<Watch>,
    said: String,
}

impl HostView {
    #[cfg(test)]
    pub fn said(&self) -> &str {
        &self.said
    }

    pub fn leave_fields(&mut self) {
        self.at = None;
    }
}

impl Ui<'_> {
    pub fn host_state(&self) -> Option<State> {
        self.checks.hosting.as_ref()?.now.borrow().as_ref().map(|h| h.state())
    }

    /// The server that the page is about: the own one, or that of somebody else
    fn tended(&self) -> Option<&Rc<Hosting>> {
        if self.host.remote.is_some() { self.checks.remote.as_ref() } else { self.checks.hosting.as_ref() }
    }

    fn tended_state(&self) -> Option<State> {
        self.tended()?.now.borrow().as_ref().map(|h| h.state())
    }

    fn ask_host(&self, wish: String) -> Option<Question> {
        Some(self.tended()?.now.borrow().as_ref()?.ask(wish))
    }

    /// Goes to a server of somebody else to look after its players
    pub fn tend(&mut self, server: Server) {
        let Some(remote) = self.checks.remote.clone() else { return };
        if (self.in_use)() {
            self.closed_game();
            return;
        }
        let there = Settings { server: server.print.clone(), ..self.settings.clone() };
        self.host = HostView { shown: true, remote: Some(server), ..HostView::default() };
        self.scroll = 0.0;
        if let Err(e) = remote.open(&there) {
            self.host.said = e;
        }
    }

    /// One account is in one place: whoever leaves the page leaves the server too, or the game could not go there
    pub fn end_tending(&mut self) {
        if self.host.remote.is_some() {
            self.host = HostView::default();
            if let Some(remote) = &self.checks.remote {
                remote.close();
            }
        }
    }

    fn tend_page(&mut self, c: &mut Canvas, server: Server) {
        self.hear_host();
        let mut y = self.begin(c, &server.name);
        let detail = match self.tended_state() {
            Some(State::Open) => self.tr("You look after the players here. What you do is written down for the host.", "Aquí cuidas de los jugadores. Lo que haces queda apuntado."),
            Some(State::Starting) => self.tr("Connecting…", "Conectando…"),
            _ => self.tr("The server does not answer, or you are not logged in any more.", "El servidor no responde, o ya no has entrado."),
        };
        let fine = matches!(self.tended_state(), Some(State::Open | State::Starting));
        let heading = if server.role == "admin" { self.tr("Admin", "Administración") } else { self.tr("Moderator", "Moderación") };
        self.row(c, &mut y, fine, false, heading, detail, 20.0);
        for line in wrap(c, &self.host.said.clone(), 800.0) {
            c.text(Font::Body, 15.0, LIST.x, y - 4.0, TEXT, &line);
            y += 23.0;
        }
        y += 8.0;
        let ask = self.people(c, &mut y, Some(server.role == "admin"));
        y += 8.0;
        let back = self.corner_button(c, "host back", LIST.x + 90.0, y, self.tr("BACK", "VOLVER"), true).0;
        self.end(c, y + 40.0);
        self.wants(ask);
        if back {
            self.end_tending();
        }
    }

    fn wants(&mut self, ask: Option<String>) {
        if let Some(wish) = ask.filter(|_| self.host.act.is_none()) {
            self.host.said.clear();
            self.host.act = self.ask_host(wish);
        }
    }

    /// The players and the reports. `admin`: None for the host himself
    fn people(&mut self, c: &mut Canvas, y: &mut f32, admin: Option<bool>) -> Option<String> {
        let mut ask = None;
        self.section(c, y, self.tr("PLAYERS", "JUGADORES"));
        if self.host.players.is_empty() {
            c.text(Font::Body, 15.0, LIST.x, *y - 4.0, MUTED, self.tr("Nobody yet.", "Nadie todavía."));
            *y += 26.0;
        }
        for p in self.host.players.clone() {
            ask = self.player_row(c, y, &p, admin).or(ask);
        }
        if !self.host.reports.is_empty() {
            *y += 8.0;
            self.section(c, y, self.tr("REPORTS", "DENUNCIAS"));
            for report in self.host.reports.clone() {
                c.text_in(Font::Body, 15.0, rect(LIST.x, *y - 4.0, LIST.w - 20.0, 24.0), TEXT, &report.0);
                *y += 24.0;
                for said in &report.1 {
                    c.text_in(Font::Body, 14.0, rect(LIST.x + 18.0, *y - 4.0, LIST.w - 38.0, 22.0), MUTED, said);
                    *y += 21.0;
                }
                *y += 6.0;
            }
        }
        ask
    }

    /// Does the address for friends make sense? Empty: only the own network
    fn place_is_fine(&self) -> bool {
        let place = self.settings.host_place.trim();
        place.is_empty() || read_invite(&format!("{place}/A-{}", "A".repeat(26))).is_some()
    }

    pub fn write_host(&mut self, letter: char) {
        let Some(n) = self.host.at.filter(|_| self.host_state().is_none()) else { return };
        let field = if n == 0 { &mut self.settings.host_name } else { &mut self.settings.host_place };
        let letters = match letter {
            '\u{8}' => {
                field.pop();
                return;
            }
            '\u{16}' => crate::win::clipboard().trim().to_string(),
            l => l.to_string(),
        };
        for l in letters.chars().filter(|l| !l.is_control()) {
            if field.chars().count() < LONGEST[n] {
                field.push(l);
            }
        }
    }

    fn hear_host(&mut self) {
        if let Some(answer) = self.host.list.as_ref().and_then(Question::answer) {
            self.host.list = None;
            if let Some(answer) = answer {
                self.host.players = players(&answer);
            }
        }
        if let Some(answer) = self.host.told.as_ref().and_then(Question::answer) {
            self.host.told = None;
            if let Some(Json::List(list)) = answer.as_ref().and_then(|a| a.get("reports")) {
                let text = |j: &Json, key: &str| if let Some(Json::Text(t)) = j.get(key) { t.clone() } else { String::new() };
                let account = self.tr("account", "cuenta");
                let one = |r: &Json| {
                    let said = match r.get("lines") {
                        Some(Json::List(lines)) => lines.iter().filter_map(|l| if let Json::Text(t) = l { Some(format!("“{t}”")) } else { None }).collect(),
                        _ => Vec::new(),
                    };
                    // The list above has the names of the accounts, and he was reported as a character
                    (format!("{} ({account} {})  ←  {}: {}", text(r, "who"), text(r, "account"), text(r, "by"), text(r, "why")), said)
                };
                self.host.reports = list.iter().rev().take(20).map(one).collect();
            }
        }
        if let Some(answer) = self.host.act.as_ref().and_then(Question::answer) {
            self.host.act = None;
            self.host.asked = 0.0;
            self.host.said = match answer.as_ref().map(|a| (a.get("invite text"), a.get("error"))) {
                Some((Some(Json::Text(invite)), _)) => {
                    if crate::win::set_clipboard(invite) {
                        self.tr(
                            "The invite is copied. Send it to one friend, and to nobody else.",
                            "La invitación está copiada. Envíala a una sola persona y a nadie más.",
                        )
                        .into()
                    } else {
                        invite.clone()
                    }
                }
                Some((_, Some(Json::Text(problem)))) => problem.clone(),
                Some(_) => self.tr("Done.", "Hecho.").into(),
                None => self.tr("Your server does not answer.", "Tu servidor no responde.").into(),
            };
        }
        if self.tended_state() == Some(State::Open) && self.time - self.host.asked > EVERY && self.host.list.is_none() {
            self.host.asked = self.time;
            self.host.list = self.ask_host("{\"do\": \"list\"}".into());
            self.host.told = self.ask_host("{\"do\": \"reports\"}".into());
        }
    }

    /// The row on the page Online
    pub fn host_row(&mut self, c: &mut Canvas, y: &mut f32) {
        let heading = self.tr("Your own server", "Tu propio servidor");
        let detail = match self.host_state() {
            None => self.tr("Closed. Open it to let friends play with you.", "Cerrado. Ábrelo para jugar con amigos."),
            Some(State::Starting) => self.tr("Starting…", "Arrancando…"),
            Some(State::Open) => self.tr("Open. It stays open while this program runs.", "Abierto mientras este programa esté abierto."),
            Some(State::Broken) => self.tr("It has stopped several times and is off now.", "Se ha parado varias veces y ahora está apagado."),
        };
        let top = self.row(c, y, self.host_state() != Some(State::Broken), false, heading, detail, 200.0);
        let can = self.checks.hosting.is_some() && self.has_game();
        if self.corner_button(c, "host:", LIST.right() - 12.0, top, self.tr("LOOK AFTER IT", "GESTIONAR"), can).0 {
            self.host = HostView { shown: true, ..HostView::default() };
            self.scroll = 0.0;
        }
    }

    pub fn host_page(&mut self, c: &mut Canvas) {
        if let Some(server) = self.host.remote.clone() {
            return self.tend_page(c, server);
        }
        self.hear_host();
        let state = self.host_state();
        let mut y = self.begin(c, self.tr("Your server", "Tu servidor"));
        let right = LIST.right() - 12.0;

        // Open or close
        let fine = self.place_is_fine();
        let problem = self.blocked().filter(|_| state.is_none());
        let (heading, detail) = match state {
            None if problem.is_some() => (self.tr("Closed", "Cerrado"), problem.unwrap()),
            None if !self.prepared => {
                (self.tr("Closed", "Cerrado"), self.tr("Press Play once first: it is not prepared yet.", "Pulsa antes Jugar una vez: aún falta prepararlo."))
            }
            None if !fine => (self.tr("Closed", "Cerrado"), self.tr("The address below is not one.", "La dirección de abajo no es válida.")),
            None => (self.tr("Closed", "Cerrado"), self.tr("Nobody can come in.", "Nadie puede entrar.")),
            Some(State::Starting) => (self.tr("Starting…", "Arrancando…"), self.tr("Windows may ask you once whether to allow it.", "Puede que Windows te pida permiso una vez.")),
            Some(State::Open) => (
                self.tr("Open", "Abierto"),
                self.tr("Friends with an invite can come in. Play goes to this server too.", "Entra quien tenga invitación. Jugar también te lleva aquí."),
            ),
            Some(State::Broken) => (
                self.tr("It keeps stopping", "Se para una y otra vez"),
                self.tr("Close it and send us runtime\\server.out.txt.", "Ciérralo y envíanos runtime\\server.out.txt."),
            ),
        };
        let good = state != Some(State::Broken) && problem.is_none() && fine;
        let top = self.row(c, &mut y, good, state == Some(State::Open), heading, detail, 200.0);
        let (open, close) = if state.is_none() {
            let can = problem.is_none() && fine && self.prepared;
            (self.corner_button(c, "host open", right, top, self.tr("OPEN", "ABRIR"), can).0, false)
        } else {
            (false, self.corner_button(c, "host close", right, top, self.tr("CLOSE", "CERRAR"), true).0)
        };

        // What it is called and where it is
        y += 8.0;
        let labels = [
            (self.tr("ITS NAME", "SU NOMBRE"), self.tr("Lightkeeper", "Lightkeeper")),
            (
                self.tr("ADDRESS FOR FRIENDS IN OTHER HOMES", "DIRECCIÓN PARA AMIGOS DE FUERA"),
                self.tr("Empty: only computers in your own network", "Vacía: solo equipos de tu propia red"),
            ),
        ];
        for (n, (label, hint)) in labels.into_iter().enumerate() {
            self.section(c, &mut y, label);
            let r = rect(LIST.x, y - 4.0, 560.0, 36.0);
            let text = if n == 0 { self.settings.host_name.clone() } else { self.settings.host_place.clone() };
            if self.field(c, &format!("host field:{n}"), r, &text, hint, self.host.at == Some(n), state.is_none()) {
                self.host.at = Some(n);
            }
            if n == 1 && !text.is_empty() && state == Some(State::Open) {
                if self.corner_button(c, "host reach", right, y - 2.0, self.tr("CAN FRIENDS REACH ME?", "¿PUEDEN LLEGAR?"), true).0 {
                    let watch = Watch::default();
                    watch.look(vec![self.reach_address()]);
                    self.host.reach = Some(watch);
                }
            }
            y += 46.0;
        }
        self.section(c, &mut y, self.tr("PLAYERS AT MOST", "JUGADORES COMO MÁXIMO"));
        let most = self.settings.host_most;
        let step = self.chooser(c, "host most", LIST.x + 230.0, y - 4.0, &most.to_string(), state.is_none());
        let at = HOST_MOST.iter().position(|n| *n == most).unwrap_or(4) as i32 + step;
        self.settings.host_most = HOST_MOST[at.clamp(0, HOST_MOST.len() as i32 - 1) as usize];
        if most > 40 {
            c.text(Font::Body, 15.0, LIST.x + 250.0, y + 3.0, TEXT, self.tr("With more than 40 it can get slow.", "Con más de 40 puede ir lento."));
        }
        y += 46.0;
        if let Some(there) = self.host.reach.as_ref().and_then(|w| w.there(&self.reach_address())) {
            self.host.reach = None;
            self.host.said = if there {
                self.tr("Yes, your server answers at this address.", "Sí, tu servidor responde en esa dirección.").into()
            } else {
                self.tr(
                    "No answer from there. Some routers never answer to their own home: ask a friend whether your server shows as online.",
                    "Nadie responde allí. Algunos routers no responden a su propia casa: pregunta a un amigo si ve tu servidor en línea.",
                )
                .into()
            };
        }
        for line in wrap(c, &self.host.said.clone(), 800.0) {
            c.text(Font::Body, 15.0, LIST.x, y - 4.0, TEXT, &line);
            y += 23.0;
        }
        let mut ask = None;
        if state == Some(State::Open) {
            let heading = self.tr("Invite a friend", "Invita a alguien");
            let detail = self.tr("Each invite lets one person make an account.", "Con cada invitación, una persona puede crear una cuenta.");
            let top = self.row(c, &mut y, true, false, heading, detail, 200.0);
            if self.corner_button(c, "host invite", right, top, self.tr("COPY AN INVITE", "COPIAR INVITACIÓN"), true).0 {
                ask = Some("{\"do\": \"invite\"}".to_string());
            }
            y += 8.0;
            ask = self.people(c, &mut y, None).or(ask);
        }
        y += 8.0;
        let back = self.corner_button(c, "host back", LIST.x + 90.0, y, self.tr("BACK", "VOLVER"), true).0;
        self.end(c, y + 40.0);

        self.wants(ask);
        let hosting = self.checks.hosting.clone();
        if let Some(hosting) = hosting.filter(|_| open || close) {
            self.host = HostView { shown: true, ..HostView::default() };
            if close {
                hosting.close();
            } else if !(self.in_use)() {
                // He plays there himself
                self.settings.server.clear();
                if let Err(e) = hosting.open(&self.settings) {
                    self.host.said = e;
                }
            } else {
                self.closed_game();
            }
        }
        self.host.shown &= !back;
    }

    fn reach_address(&self) -> String {
        read_invite(&format!("{}/A-{}", self.settings.host_place.trim(), "A".repeat(26))).map(|i| i.0).unwrap_or_default()
    }

    /// What the host wants to do with him
    fn player_row(&mut self, c: &mut Canvas, y: &mut f32, p: &Player, admin: Option<bool>) -> Option<String> {
        let role = match p.role.as_str() {
            "admin" => self.tr("admin", "administra"),
            "moderator" => self.tr("moderator", "modera"),
            _ => self.tr("player", "juega"),
        };
        let mut detail = format!("{role}  ·  {}", if p.online { self.tr("online", "en línea") } else { self.tr("offline", "desconectado") });
        for (is, text) in [(p.banned, self.tr("banned", "expulsado")), (p.muted, self.tr("muted", "silenciado"))] {
            if is {
                detail += &format!("  ·  {text}");
            }
        }
        let top = self.row(c, y, p.online, false, &p.name, &detail, 560.0);
        // Nobody can do anything to his own rank or above; the server says so too
        let below = match admin {
            None => true,
            Some(true) => p.role != "admin",
            Some(false) => p.role == "player",
        };
        let next = match p.role.as_str() {
            "player" => ("moderator", self.tr("MAKE MODERATOR", "QUE MODERE")),
            "moderator" => ("admin", self.tr("MAKE ADMIN", "QUE ADMINISTRE")),
            _ => ("player", self.tr("TAKE THE ROLE", "QUITAR EL ROL")),
        };
        let sure = self.host.sure.as_ref().is_some_and(|(id, at)| *id == p.id && self.time - at < SURE);
        let ban = if sure && !p.banned { ("ban", self.tr("SURE?", "¿SEGURO?")) } else if p.banned { ("unban", self.tr("UNBAN", "READMITIR")) } else { ("ban", self.tr("BAN", "EXPULSAR")) };
        let mute = if p.muted { ("unmute", self.tr("UNMUTE", "DAR VOZ")) } else { ("mute", self.tr("MUTE", "SILENCIAR")) };
        let buttons = [
            // A moderator may ban for a day, and cannot take a ban back
            (ban.0, ban.1, if admin == Some(false) { wish_for(ban.0, &p.id, 24) } else { wish(ban.0, &p.id, &[]) }, below && (admin != Some(false) || !p.banned)),
            ("kick", self.tr("PUT OUT", "ECHAR"), wish("kick", &p.id, &[]), p.online && below),
            (mute.0, mute.1, wish(mute.0, &p.id, &[]), below),
            ("role", next.1, wish("role", &p.id, &[("role", next.0)]), true),
        ];
        let count = if admin.is_none() { 4 } else { 3 }; // only the host gives roles
        let (mut x, mut ask) = (LIST.right() - 12.0, None);
        for (id, label, wish, can) in buttons.into_iter().take(count) {
            let (pressed, left) = self.corner_button(c, &format!("{id}:{}", p.id), x, top, label, can);
            if pressed && id == "ban" && !sure {
                self.host.sure = Some((p.id.clone(), self.time));
            } else if pressed {
                self.host.sure = None;
                ask = Some(wish);
            }
            x = left - 8.0;
        }
        ask
    }
}
