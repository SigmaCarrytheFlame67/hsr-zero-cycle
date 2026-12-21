//! Actor registry. A callback knows its slot, and the party has no fixed roles.
//! Handlers borrow kit state only across local arithmetic. Before invoking a
//! service (SP, Energy, hit, heal, etc.) release that borrow so reentrant
//! effects observe the same branch, including changes made earlier in the hook.
use super::*;
mod acheron;
mod archer;
mod ashveil;
mod cerydra;
mod dhil;
mod gilgamesh;
mod huohuo;
mod pela;
mod permansor;
mod rin;
mod ruan_mei;
mod saber;
mod seele;
mod sparkle;
mod tingyun;
mod tribbie;
mod welt;

use acheron::Acheron;
use archer::Archer;
use ashveil::Ashveil;
use cerydra::Cerydra;
use dhil::Dhil;
use gilgamesh::Gilgamesh;
use huohuo::Huohuo;
use pela::Pela;
use permansor::Permansor;
use rin::Rin;
use ruan_mei::RuanMei;
use saber::Saber;
use seele::Seele;
use sparkle::Sparkle;
use tingyun::Tingyun;
use tribbie::Tribbie;
use welt::Welt;

/// Implement one plain Rust type per character. State is owned by the slot.
/// emit is synchronous and nested. Follow-ups use the priority queue.
trait Kit: Default {
    fn setup(_s: &mut State, _slot: usize) {}
    fn entry(_s: &mut State, _slot: usize) {}
    fn after_entry(_s: &mut State, _slot: usize) {}
    fn actions(s: &State, i: usize, out: &mut Vec<Act>) {
        s.options(i, "basic", out);
        if s.sp > 0 {
            s.options(i, "skill", out);
        }
    }
    fn act(s: &mut State, i: usize, act: Act);
    fn ult_targets(_s: &State, i: usize) -> Vec<i32> {
        vec![i as i32]
    }
    fn ult(s: &mut State, i: usize, arg: i32);
    fn summon_turn(_s: &mut State, _i: usize, _key: &str) {
        unreachable!("only actors with a summon can schedule it")
    }
    fn accepts_energy() -> bool {
        true
    }
    fn refill(s: &mut State, i: usize) {
        s.energy(i, 0., (s.u(i).energy_cap - s.energy[i]).max(0.));
    }
    fn resolve(_s: &mut State, _i: usize, _key: &str, _arg: i32) {
        unreachable!("unscheduled ability")
    }
    fn observe(_s: &mut State, _slot: usize, _event: &mut Event<'_>) {}
    fn tick(_s: &mut State, _slot: usize, _recipient: usize) {}
    fn stats(_s: &State, _slot: usize, _q: Query, _mods: &mut Mods) {}
    fn enemy_speed(_s: &State, _slot: usize, _target: usize) -> f64 {
        0.
    }
    fn counters(s: &State, i: usize) -> Value;
    fn score(_s: &State, _slot: usize) -> f64 {
        0.
    }
    fn focus(_s: &State, _slot: usize) -> u8 {
        0
    }
    fn label(act: Act) -> &'static str {
        match act.0 {
            "basic" => "Basic",
            "skill" => "Skill",
            "ult" => "Ultimate",
            other => other,
        }
    }
}

macro_rules! register {
    ($($name:ident=$id:literal),+ $(,)?)=>{
        #[derive(Debug,Clone,Copy,PartialEq,Eq)]
        pub(crate) enum Role{$($name),+}
        #[derive(Clone)]
        pub(crate) enum KitState{$($name($name)),+}
        impl Role{
            pub(crate) fn from_id(id:&str)->Option<Role>{
                match id{$($id=>Some(Self::$name),)+_=>None}
            }
            pub(crate) fn new_state(self)->KitState{
                match self{$(Self::$name=>KitState::$name($name::default())),+}
            }
            pub(crate) fn setup(self,s:&mut State,i:usize){match self{$(Self::$name=>$name::setup(s,i)),+}}
            pub(crate) fn entry(self,s:&mut State,i:usize){match self{$(Self::$name=>$name::entry(s,i)),+}}
            pub(crate) fn after_entry(self,s:&mut State,i:usize){match self{$(Self::$name=>$name::after_entry(s,i)),+}}
            pub(crate) fn actions(self,s:&State,i:usize,out:&mut Vec<Act>){match self{$(Self::$name=>$name::actions(s,i,out)),+}}
            pub(crate) fn act(self,s:&mut State,i:usize,act:Act){match self{$(Self::$name=>$name::act(s,i,act)),+}}
            pub(crate) fn summon_turn(self,s:&mut State,i:usize,key:&str){match self{$(Self::$name=>$name::summon_turn(s,i,key)),+}}
            pub(crate) fn accepts_energy(self)->bool{match self{$(Self::$name=>$name::accepts_energy()),+}}
            pub(crate) fn refill(self,s:&mut State,i:usize){match self{$(Self::$name=>$name::refill(s,i)),+}}
            pub(crate) fn ult_targets(self,s:&State,i:usize)->Vec<i32>{match self{$(Self::$name=>$name::ult_targets(s,i)),+}}
            pub(crate) fn ult(self,s:&mut State,i:usize,arg:i32){match self{$(Self::$name=>$name::ult(s,i,arg)),+}}
            pub(crate) fn resolve(self,s:&mut State,i:usize,key:&str,arg:i32){match self{$(Self::$name=>$name::resolve(s,i,key,arg)),+}}
            pub(crate) fn observe(self,s:&mut State,i:usize,ev:&mut Event<'_>){match self{$(Self::$name=>$name::observe(s,i,ev)),+}}
            pub(crate) fn tick(self,s:&mut State,i:usize,j:usize){match self{$(Self::$name=>$name::tick(s,i,j)),+}}
            pub(crate) fn stats(self,s:&State,i:usize,q:Query,m:&mut Mods){match self{$(Self::$name=>$name::stats(s,i,q,m)),+}}
            pub(crate) fn enemy_speed(self,s:&State,i:usize,t:usize)->f64{match self{$(Self::$name=>$name::enemy_speed(s,i,t)),+}}
            pub(crate) fn counters(self,s:&State,i:usize)->Value{match self{$(Self::$name=>$name::counters(s,i)),+}}
            pub(crate) fn score(self,s:&State,i:usize)->f64{match self{$(Self::$name=>$name::score(s,i)),+}}
            pub(crate) fn focus(self,s:&State,i:usize)->u8{match self{$(Self::$name=>$name::focus(s,i)),+}}
            pub(crate) fn label(self,a:Act)->&'static str{match self{$(Self::$name=>$name::label(a)),+}}
        }
        $(impl $name{
            fn get(s:&State,i:usize)->&Self{
                let KitState::$name(v)=&s.kits[i] else{unreachable!("kit type disagrees with roster")};v
            }
            fn get_mut(s:&mut State,i:usize)->&mut Self{
                let KitState::$name(v)=&mut s.kits[i] else{unreachable!("kit type disagrees with roster")};v
            }
        })+
    };
}
register!(
    Dhil = "1213",
    Sparkle = "1306",
    Pela = "1106",
    Huohuo = "1217",
    Archer = "1015",
    Rin = "1508",
    Tingyun = "1202",
    Tribbie = "1403",
    RuanMei = "1303",
    Welt = "1004",
    Saber = "1014",
    Gilgamesh = "1509",
    Cerydra = "1412",
    Seele = "1102",
    Acheron = "1308",
    Ashveil = "1504",
    Permansor = "1414"
);

/// The enum is the explicit set of event boundaries provided by this host.
/// A new kit may subscribe without changing a dispatch table or party order.
/// Unread fields are part of the interface for subsequent kits.
#[allow(dead_code)]
pub(crate) enum Event<'a> {
    TurnStart {
        actor: usize,
        extra: bool,
    },
    TurnEnd {
        actor: usize,
        extra: bool,
    },
    BeforeAction(Act),
    AfterAction(Act),
    BeforeUltimate(Act),
    BeforeSp {
        actor: usize,
        delta: &'a mut i32,
    },
    Sp {
        actor: usize,
        delta: i32,
        attempted: i32,
        virtual_sp: bool,
    },
    Energy {
        actor: usize,
        amount: f64,
        attempted: f64,
    },
    BeforeDamage {
        actor: usize,
        target: usize,
        damage: &'a mut f64,
    },
    Attacked {
        actor: usize,
        target: usize,
        damage: f64,
    },
    Hp {
        actor: usize,
        source: usize,
        delta: f64,
    },
    Heal {
        actor: usize,
        source: usize,
        amount: f64,
        actual: f64,
    },
    Fatal {
        actor: usize,
    },
    BeforeHit {
        actor: usize,
        target: usize,
        tag: &'static str,
        mods: &'a mut Mods,
    },
    Hit {
        actor: usize,
        target: usize,
        tag: &'static str,
        damage: f64,
        crit: bool,
        is_summon: bool,
    },
    SummonTurn(SummonId),
    Attack {
        actor: usize,
        targets: &'a [usize],
        tag: &'static str,
        spent: bool,
        is_summon: bool,
    },
    Kill {
        actor: usize,
        target: usize,
    },
    Break {
        actor: usize,
        target: usize,
    },
    Debuff {
        actor: usize,
        target: usize,
        key: Debuff,
    },
    EnemyTurn {
        target: usize,
    },
    BeforeRecovery {
        target: usize,
        delay: &'a mut f64,
    },
    Phase,
    Elapsed(f64),
    Punchline(i32),
}
impl State {
    pub(super) fn emit(&mut self, mut ev: Event<'_>) {
        if self.halted {
            return;
        }
        if self.depth >= 48 {
            self.halted = true;
            return;
        }
        self.depth += 1;
        if matches!(ev, Event::Phase) {
            self.mirage_seen = [0; 4];
        }
        if self.cfg.timed_gear {
            self.gear_event(&ev);
        }
        for i in SLOTS {
            let role = self.role(i);
            if let Event::TurnStart {
                actor,
                extra: false,
            } = ev
            {
                self.clocks[i] = actor;
            }
            role.observe(self, i, &mut ev);
            if let Event::TurnEnd {
                actor,
                extra: false,
            } = ev
            {
                self.clocks[i] = NO_ACTOR;
                role.tick(self, i, actor);
            }
        }
        self.depth -= 1;
    }
    pub(super) fn duration(&self, owner: usize, recipient: usize, turns: f64) -> u8 {
        turns as u8 + u8::from(self.clocks[owner] == recipient)
    }
    pub(super) fn options(&self, i: usize, kind: &'static str, out: &mut Vec<Act>) {
        out.extend(self.t_codes().into_iter().map(|t| Act::new(kind, i, t)));
    }
    pub(super) fn ally_skill(&self, i: usize, out: &mut Vec<Act>) {
        out.extend(
            SLOTS
                .filter(|&j| self.hp[j] > 0.)
                .map(|j| Act::new("skill", i, j as i32)),
        );
    }
    pub(super) fn rain_label(&self, aims: [Option<usize>; 3]) -> String {
        aims.into_iter()
            .flatten()
            .map(|t| self.label(code(t)))
            .collect::<Vec<_>>()
            .join(" → ")
    }
    pub(super) fn packed_label(&self, arg: i32) -> String {
        self.rain_label(Acheron::aims(arg))
    }
    pub(super) fn record_rain(&mut self, i: usize) {
        let aims = Acheron::rain(self, i);
        let label = self.rain_label(aims);
        if let Some(row) = self.events.as_mut().and_then(|v| v.last_mut()) {
            row["rainblades"] = json!(aims.into_iter().flatten().map(code).collect::<Vec<_>>());
            row["target"] = json!(label);
        }
    }
    pub(super) fn zone_tech(&self, i: usize) -> bool {
        self.cfg.tech[i] && self.cfg.dimension.is_none_or(|j| j == i)
    }
    pub(super) fn entry_attack(&self, i: usize) -> bool {
        self.cfg.starter == i && self.cfg.tech[i]
    }
}
