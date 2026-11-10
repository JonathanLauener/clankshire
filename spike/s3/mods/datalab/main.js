// datalab: spike S3 data probe. Writes terminals()/spaces()/focused() as JSON under
// <appHome>/data/datalab/ on command, traces every change it sees while rendering, and
// runs requests (exec, run, tab.new) that the shell drops into req-<cmd>.json.
//   herdr-app do datalab.dump    -> data/datalab/latest.json
//   herdr-app do datalab.exec    -> reads req-exec.json {cmd, args, opts}, writes res-exec.json
//   herdr-app do datalab.run     -> reads req-run.json {name, args}, writes res-run.json
//   herdr-app do datalab.hc      -> reads req-hc.json {args}, writes res-hc.json
//   herdr-app do datalab.spawn   -> reads req-spawn.json {tab_new, labels}, writes res-spawn.json
// Automatic: trace.jsonl (one line per observed change), auto/<n>-<addr>-<status>.json snapshots.

import { View, div } from "gpui-kit";
import { h_flex } from "gpui-base";
import { terminals, spaces, focused, exec, hc, run, appHome, readTextFile, writeTextFile, nextCommand } from "herdr";

const dir = () => `${appHome()}/data/datalab`;

async function put(path, text) {
  const old = await readTextFile(path).catch(() => null);
  await writeTextFile(path, text, old);
}

async function append(path, line) {
  await exec("sh", ["-c", 'printf "%s\\n" "$1" >> "$2"', "sh", line, path]);
}

function snapshot() {
  return { captured_ms: Date.now(), terminals: terminals(), spaces: spaces(), focused: focused() };
}

// What counts as a change worth a trace line: status, report, records, labels, title.
function signature(t) {
  const recs = t.records ? Object.keys(t.records).sort().map((k) => `${k}:${t.records[k]?.state}`).join(",") : "";
  return JSON.stringify([t.state, t.status, t.report?.state, t.report?.kind, t.report?.msg, t.report?.progress, recs, t.labels, t.title, t.turn]);
}

function statusSig(t) {
  const recs = t.records ? Object.keys(t.records).sort().map((k) => `${k}:${t.records[k]?.state}`).join(",") : "";
  return JSON.stringify([t.state, t.status, t.report?.state, t.report?.kind, t.report?.msg, recs]);
}

export default class Datalab extends View {
  init(_props, cx) {
    this.seen = {};
    this.statusSeen = {};
    this.pending = [];
    this.autoPending = [];
    this.n = 0;
    this.last = "ready";
    this.ready = false;
    cx.spawn(async (cx) => {
      await exec("mkdir", ["-p", `${dir()}/auto`]);
      this.ready = true;
      cx.notify();
    });
    cx.timer.every(100, (cx) => { this.scan("timer"); this.flush(cx); });
    cx.spawn(async (cx) => {
      for (;;) {
        const c = await nextCommand();
        this.last = `cmd ${c}`;
        try { await this.command(c); } catch (e) { this.last = `cmd ${c} failed: ${e}`; await append(`${dir()}/errors.log`, `${Date.now()} ${c} ${e}`); }
        cx.notify();
      }
    });
  }

  async command(c) {
    const d = dir();
    if (c === "dump") {
      await put(`${d}/latest.json`, JSON.stringify({ ...snapshot(), debug: { pending: this.pending.length, auto: this.autoPending.length, n: this.n, flushes: this.flushes ?? 0, flushError: this.flushError ?? null, renders: this.renders ?? 0 } }, null, 1));
      return;
    }
    const reqText = await readTextFile(`${d}/req-${c}.json`).catch(() => null);
    const req = reqText ? JSON.parse(reqText) : {};
    const t0 = Date.now();
    let out;
    if (c === "exec") {
      const r = await exec(req.cmd, req.args ?? [], req.opts ?? {});
      out = { req, ms: Date.now() - t0, result: r };
    } else if (c === "hc") {
      const r = await hc(req.args ?? []);
      out = { req, ms: Date.now() - t0, result: r };
    } else if (c === "run") {
      const r = run(req.name, req.args ?? {});
      out = { req, ms: Date.now() - t0, result: r === undefined ? "undefined" : r };
    } else if (c === "spawn") {
      const r = await exec(req.cmd ?? "herdr-app", ["do", "tab.new", JSON.stringify(req.tab_new ?? {})], req.opts ?? {});
      const t1 = Date.now();
      let made = null;
      try { made = JSON.parse(r.stdout); } catch {}
      let label = null;
      if (made?.terminal && req.labels?.length) label = await hc(["label", made.terminal, ...req.labels]);
      out = { req, ms_tab_new: t1 - t0, ms_label: Date.now() - t1, result: r, made, label };
    } else {
      out = { error: `unknown command ${c}` };
    }
    await put(`${d}/res-${c}.json`, JSON.stringify(out, null, 1));
  }

  async flush(cx) {
    if (!this.ready || this.flushing) return;
    this.flushing = true;
    this.flushes = (this.flushes ?? 0) + 1;
    try { await this.flushInner(); } catch (e) { this.flushError = String(e); } finally { this.flushing = false; }
  }

  async flushInner() {
    if (this.pending.length) {
      const lines = this.pending.splice(0);
      await append(`${dir()}/trace.jsonl`, lines.map((l) => JSON.stringify(l)).join("\n"));
    }
    while (this.autoPending.length) {
      const a = this.autoPending.shift();
      await put(`${dir()}/auto/${String(a.n).padStart(4, "0")}-${a.addr}-${a.status}.json`, JSON.stringify(a.snap, null, 1));
    }
  }

  // Change detection runs from a 100 ms timer (and from render) because GPUI does not render a
  // window on a hidden workspace; `via` tells which path saw the change first.
  scan(via) {
    const now = Date.now();
    const ts = terminals();
    let snap = null;
    for (const t of ts) {
      const sig = signature(t);
      if (this.seen[t.address] !== sig) {
        this.seen[t.address] = sig;
        this.pending.push({ ts: now, via, address: t.address, state: t.state, status: t.status, report: t.report, records: t.records, labels: t.labels, title: t.title, turn: t.turn, status_ms: t.status_ms });
      }
      const ss = statusSig(t);
      if (this.statusSeen[t.address] !== ss) {
        this.statusSeen[t.address] = ss;
        snap = snap ?? snapshot();
        this.autoPending.push({ n: this.n++, addr: t.address.replace(/\//g, "_"), status: t.status ?? t.state ?? "none", snap });
      }
    }
    return ts;
  }

  render() {
    this.renders = (this.renders ?? 0) + 1;
    // Read these so the view re-renders on their changes too.
    spaces();
    focused();
    const ts = this.scan("render");
    if (this.renderLog) this.renderLog.push(Date.now());
    return h_flex()
      .id("datalab")
      .size_full()
      .px(8)
      .gap(12)
      .items_center()
      .text_size(11)
      .bg("#202020")
      .text_color("#c0c0c0")
      .child(div().child(`datalab: ${ts.length} terminals`))
      .child(div().flex_1().truncate().child(this.last));
  }
}
