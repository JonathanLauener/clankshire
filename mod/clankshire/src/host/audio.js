// host/audio.js - sounds and music (package E4, Spec 04 §17; procedure of plan/facts/S2.md Nr. 15, 16 and "Musik").
//
// Sounds: play(key, file, opts) plays one short file of the theme (absolute path) with the app's playSound, or with
//   paplay at a volume below 100 % (playSound has no volume; S2 Nr. 15: playSound itself plays through paplay).
//   Nothing plays when the app's switch is off (settings().sounds.enabled === false: playSound does not check it
//   itself), the own switch is off (opts.on === false), the volume is 0, the same key played less than SAME_KEY_MS
//   ago, or MAX_AT_ONCE sounds are still playing (a sound counts as playing HOLD_MS after its start, a paplay until it
//   ends). Under HERDR_APP_NO_SOUND (tools/dev.sh, tests) every sound goes to playSound, which the app keeps silent,
//   and the dump says so (muted). Never called while rendering (systems call ctx.sfx from ticks, events and keys).
// Music: one detached mpv under a guard shell (MUSIC_SH, S2 Nr. 16): setsid, so it outlives exec's 30-s limit; the
//   guard ends mpv on TERM and when the app process is gone (at most 1 s after a crash). The guard's pid is in
//   <appHome>/data/clankshire/music.pid; the guard's command line holds the IPC socket <appHome>/data/clankshire/music.sock.
//   KILL_OLD_SH ends the guard of that file only if its command line holds our socket path (never another process
//   that got the pid), then removes the file: at init (a guard of an older copy after a hot reload, which runs no
//   close(); one left from a crash) and before every start. Volume and pause go through mpv's IPC socket (IPC_PY,
//   python3 standard library). Under HERDR_APP_NO_SOUND mpv plays to --ao=null (silent, but running, so the tests
//   see the process, the volume and the pause). Music operations run one after the other (a promise chain).
//
//   createAudio(deps?) -> audio     deps replace the app functions for tests: { playSound, exec, appHome, appSettings,
//                                   now }
//     init()                        reads HERDR_APP_NO_SOUND, ends a guard left from an older copy -> Promise
//     play(key, file, opts)         opts { on, volume (0-100), why, skip (a reason decided by the caller) }
//                                   -> { ok, skip, via }
//     abs(rel)                      absolute path of a path relative to the app's folder
//     musicStart(files, volume, paused)  files: absolute paths; replaces a playing list -> Promise
//     musicStop(why) / musicVolume(v) / musicPause(bool) -> Promise
//     probe()                       asks mpv for volume, pause and path (debug, tests) -> Promise
//     close()                       the mod's close(): ends the guard at once (exec still goes out in close)
//     settled()                     -> Promise of the music chain (tests, debug)
//     dump()                        { muted, played, skipped, playing, last, music }
// Pure helpers: admit(state, key, now), paVolume(v), musicLevel(volume, themeVolume).
import { playSound, exec, appHome, settings as appSettings } from "herdr";

export const SAME_KEY_MS = 150;      // the same key at most this often
export const MAX_AT_ONCE = 4;        // at most this many sounds at once
export const HOLD_MS = 1500;         // a sound started by playSound counts as playing this long (sounds < 1.5 s)
export const KEEP = 40;              // entries of the sound log in the dump
export const MUSIC_DIR = "data/clankshire";

// Ends the guard named in the pid file ($1), only if its command line holds our IPC socket path ($2); removes the
// file. Prints the pid it ended (S2 KILL_OLD_SH).
export const KILL_OLD_SH = 'p=$(cat "$1" 2>/dev/null) && [ -n "$p" ] && tr "\\0" " " < /proc/$p/cmdline 2>/dev/null | grep -qF "$2" && kill "$p" && echo "$p"; rm -f "$1"';
// $1 socket, $2 volume 0-100, $3 pause yes|no, $4 pid file, $5… files. Prints the guard's pid (S2 MUSIC_SH, with a
// play list instead of one file and --ao=null under HERDR_APP_NO_SOUND). The guard looks at mpv after START_CHECK
// (0.3 s) and then every second; the script itself waits 0.5 s: a guard gone by then (mpv missing, every file missing or
// unplayable, mpv exits at once; or another copy ended it) gives exit code 3 and no pid, and the pid file is removed
// if it still names that guard.
export const MUSIC_SH = `app=$PPID; sock=$1; vol=$2; pause=$3; pidf=$4; shift 4; rm -f "$sock"
ao=; [ -n "$HERDR_APP_NO_SOUND" ] && ao=--ao=null
setsid sh -c '
  sock=$1; vol=$2; pause=$3; app=$4; ao=$5; shift 5
  mpv --no-video --no-terminal --loop-playlist=inf --volume="$vol" --pause="$pause" $ao --input-ipc-server="$sock" -- "$@" >/dev/null 2>&1 </dev/null &
  m=$!
  trap "kill $m 2>/dev/null; exit 0" TERM INT HUP
  sleep 0.3 & wait $!
  while kill -0 "$app" 2>/dev/null && kill -0 "$m" 2>/dev/null; do sleep 1 & wait $!; done
  kill "$m" 2>/dev/null
' sh "$sock" "$vol" "$pause" "$app" "$ao" "$@" >/dev/null 2>&1 </dev/null &
g=$!; printf "%s" "$g" > "$pidf"
sleep 0.5
if ! kill -0 "$g" 2>/dev/null; then
  [ "$(cat "$pidf" 2>/dev/null)" = "$g" ] && rm -f "$pidf"
  echo "mpv not running (mpv missing, or every file missing or unplayable)" >&2; exit 3
fi
echo "$g"`;
// One JSON command to mpv's socket ($1), the answer line printed; the socket may need a moment after the start.
export const IPC_PY = [
  "import socket,sys,time,json",
  "for i in range(40):",
  "  try:",
  "    s=socket.socket(socket.AF_UNIX); s.settimeout(1); s.connect(sys.argv[1]); break",
  "  except OSError:",
  "    time.sleep(0.05)",
  "else:",
  "  print(json.dumps({'error':'no socket'})); sys.exit(1)",
  "s.sendall(sys.argv[2].encode()+b'\\n')",
  "b=b''",
  "while True:",
  "  c=s.recv(4096)",
  "  if not c: break",
  "  b+=c",
  "  for l in b.split(b'\\n'):",
  "    if b'\"error\"' in l: print(l.decode()); sys.exit(0)",
].join("\n");

const num = (v, d) => (v !== null && v !== "" && v !== undefined && Number.isFinite(Number(v)) ? Number(v) : d);
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

/** Whether a sound of `key` may start at `now`: null, or the reason it may not ("again", "busy"). state: { recent:
 *  Map key -> start, active: [{ until }] } (pruned here). */
export function admit(state, key, now) {
  state.active = state.active.filter((a) => a.until > now);
  const last = state.recent.get(key);
  if (last != null && now - last < SAME_KEY_MS) return "again";
  if (state.active.length >= MAX_AT_ONCE) return "busy";
  return null;
}

/** paplay's --volume (0..65536) for a volume in percent. */
export function paVolume(v) {
  return Math.round(clamp(num(v, 100), 0, 100) / 100 * 65536);
}

/** mpv's volume (0-100) from the music volume setting (percent) and the theme's music.volume (0..1, default 1). */
export function musicLevel(volume, themeVolume) {
  return Math.round(clamp(num(volume, 60), 0, 100) * clamp(num(themeVolume, 1), 0, 1));
}

export function createAudio(deps) {
  const H = Object.assign({ playSound, exec, appHome, appSettings, now: () => Date.now() }, deps || {});
  const dir = () => `${H.appHome()}/${MUSIC_DIR}`;
  const SOCK = () => `${dir()}/music.sock`;
  const PIDF = () => `${dir()}/music.pid`;
  const sh = (script, args) => H.exec("sh", ["-c", script, "sh", ...args]);

  const A = {
    muted: null,                  // HERDR_APP_NO_SOUND set (null until read: counts as muted)
    lim: { recent: new Map(), active: [] },
    played: 0,
    skipped: 0,
    last: [],
    closed: false,
    chain: Promise.resolve(),
    music: { state: "off", pid: null, files: [], volume: null, paused: false, starts: 0, stops: 0, killed_old: [],
      ops: 0, ipc: null, error: null, probe: null, why: null },

    init() {
      const env = H.exec("sh", ["-c", 'printf "%s" "${HERDR_APP_NO_SOUND:-}"'])
        .then((r) => { A.muted = !!(r && r.code === 0 && String(r.stdout || "").trim()); })
        .catch(() => { A.muted = true; });
      const old = A.queue("init", () => A.killOld("init"));
      return Promise.all([env, old]);
    },

    log(e) {
      A.last.push(e);
      if (A.last.length > KEEP) A.last.splice(0, A.last.length - KEEP);
    },

    /** One sound. file: absolute path or null (the theme has no such key). */
    play(key, file, opts) {
      const o = opts || {};
      const now = H.now();
      const vol = clamp(num(o.volume, 100), 0, 100);
      const e = { t: now, key, why: o.why || null, played: false, skip: null, via: null, vol };
      let app = true;
      try {
        app = !(H.appSettings()?.sounds?.enabled === false);
      } catch {}
      if (A.closed) e.skip = "closed";
      else if (o.skip) e.skip = o.skip;
      else if (!file) e.skip = "missing";
      else if (!app) e.skip = "app_off";
      else if (o.on === false) e.skip = "off";
      else if (vol <= 0) e.skip = "volume0";
      else e.skip = admit(A.lim, key, now);
      if (e.skip) {
        A.skipped++;
        A.log(e);
        return { ok: false, skip: e.skip, via: null };
      }
      const slot = { key, until: now + HOLD_MS };
      A.lim.active.push(slot);
      A.lim.recent.set(key, now);
      if (vol >= 100 || A.muted !== false) {
        e.via = "playSound";
        try {
          H.playSound(file);
        } catch (err) {
          e.error = String(err && err.message ? err.message : err);
        }
      } else {
        e.via = "paplay";
        Promise.resolve(H.exec("paplay", [`--volume=${paVolume(vol)}`, file]))
          .then((r) => {
            slot.until = Math.min(slot.until, H.now());
            if (!r || r.code !== 0) throw new Error((r && r.stderr) || "paplay failed");
          })
          .catch((err) => {
            e.via = "playSound";            // paplay missing or failed: the app's player chain
            e.fallback = String(err && err.message ? err.message : err).slice(0, 120);
            try {
              H.playSound(file);
            } catch {}
          });
      }
      e.played = true;
      A.played++;
      A.log(e);
      return { ok: true, skip: null, via: e.via };
    },

    /** Absolute path of a file relative to the app's folder (assets.file: "data/clankshire/build/<rel>"). */
    abs(rel) {
      return rel ? `${H.appHome()}/${rel}` : null;
    },

    playing(now) {
      const t = now ?? H.now();
      return A.lim.active.filter((a) => a.until > t).length;
    },

    // ---- music -------------------------------------------------------------------------------
    queue(what, fn) {
      A.chain = A.chain.then(() => (A.closed && what !== "close" ? null : fn())).catch((err) => {
        A.music.error = `${what}: ${err && err.message ? err.message : err}`;
      });
      return A.chain;
    },

    async killOld(why) {
      const r = await sh(KILL_OLD_SH, [PIDF(), SOCK()]).catch(() => null);
      const pid = r ? Number(String(r.stdout || "").trim()) : 0;
      if (pid) A.music.killed_old.push({ pid, why, t: H.now(), own: pid === A.music.pid });
      if (A.music.killed_old.length > 10) A.music.killed_old.shift();
      return pid || null;
    },

    musicStart(files, volume, paused) {
      const list = (files || []).filter((f) => typeof f === "string" && f);
      const vol = Math.round(clamp(num(volume, 60), 0, 100));
      return A.queue("start", async () => {
        if (!list.length) return A.stopNow("empty");
        await H.exec("mkdir", ["-p", dir()]).catch(() => null);
        await A.killOld("start");                  // the playing list of this copy, or a guard of an older copy
        A.music.ops++;
        const r = await sh(MUSIC_SH, [SOCK(), String(vol), paused ? "yes" : "no", PIDF(), ...list]);
        const pid = Number(String(r && r.stdout || "").trim());
        if (r && r.code === 3) {                    // the guard is gone already: say so instead of "playing"
          Object.assign(A.music, { state: "off", pid: null, files: list, volume: vol, paused: false, why: "start_failed",
            error: String(r.stderr || "").trim().slice(0, 160) || "mpv not running" });
          return;
        }
        if (!r || r.code !== 0 || !pid) throw new Error(`guard did not start: ${r ? (r.stderr || r.code) : "no exec"}`);
        if (A.closed) {                             // close() ran while the guard was starting: end it here
          await A.killOld("closed");
          Object.assign(A.music, { state: "off", pid: null, files: [], paused: false, why: "closed" });
          return;
        }
        Object.assign(A.music, { state: paused ? "paused" : "playing", pid, files: list, volume: vol, paused: !!paused,
          error: null, why: "start" });
        A.music.starts++;
      });
    },

    async stopNow(why) {
      if (A.music.pid == null && A.music.state === "off") return;
      await A.killOld(why);
      Object.assign(A.music, { state: "off", pid: null, files: [], paused: false, why });
      A.music.stops++;
    },

    musicStop(why) {
      return A.queue("stop", () => A.stopNow(why || "stop"));
    },

    async ipc(cmd) {
      const t0 = H.now();
      const r = await H.exec("python3", ["-c", IPC_PY, SOCK(), JSON.stringify({ command: cmd })]);
      let ans = null;
      try {
        ans = JSON.parse(String(r.stdout || "").trim());
      } catch {}
      A.music.ipc = { cmd: cmd[0] + (cmd[1] ? " " + cmd[1] : ""), ok: !!(ans && ans.error === "success"), ms: H.now() - t0 };
      if (!A.music.ipc.ok) throw new Error(`mpv ${cmd.join(" ")}: ${(ans && ans.error) || r.stderr || r.code}`);
      return ans;
    },

    musicVolume(v) {
      const vol = Math.round(clamp(num(v, 60), 0, 100));
      return A.queue("volume", async () => {
        if (A.music.pid == null) {
          A.music.volume = vol;
          return;
        }
        await A.ipc(["set_property", "volume", vol]);
        A.music.volume = vol;
        A.music.ops++;
      });
    },

    musicPause(on) {
      const p = !!on;
      return A.queue("pause", async () => {
        if (A.music.pid == null) return;
        await A.ipc(["set_property", "pause", p]);
        A.music.paused = p;
        A.music.state = p ? "paused" : "playing";
        A.music.ops++;
      });
    },

    probe() {
      return A.queue("probe", async () => {
        if (A.music.pid == null) {
          A.music.probe = null;
          return;
        }
        const out = { t: H.now() };
        for (const k of ["volume", "pause", "path"]) {
          const ans = await A.ipc(["get_property", k]).catch(() => null);
          out[k] = ans ? ans.data : null;
        }
        A.music.probe = out;
      });
    },

    settled() {
      return A.chain;
    },

    /** The mod's close() (layout switch, window closed): the guard ends now; exec still goes out in close (S2). A
     *  start already under way checks A.closed after its guard is up and ends it; one more kill follows the chain. */
    close() {
      A.closed = true;
      const pid = A.music.pid;
      A.music.state = "off";
      A.music.pid = null;
      A.queue("close", () => A.killOld("close"));
      return sh(KILL_OLD_SH, [PIDF(), SOCK()]).then(() => pid).catch(() => pid);
    },

    dump() {
      const m = A.music;
      return {
        muted: A.muted, played: A.played, skipped: A.skipped, playing: A.playing(), closed: A.closed,
        last: A.last.slice(-20),
        music: { state: m.state, pid: m.pid, files: m.files.slice(), volume: m.volume, paused: m.paused, starts: m.starts,
          stops: m.stops, killed_old: m.killed_old.slice(), ops: m.ops, ipc: m.ipc, error: m.error, probe: m.probe,
          why: m.why, socket: SOCK(), pidfile: PIDF() },
      };
    },
  };
  return A;
}
